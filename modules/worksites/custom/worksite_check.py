"""
@module worksites.custom.worksite_check

arc wks-1: can this person do this work, on this machine, with this material, at this worksite?

    check(manager, worksite, profile='', machine='', material='', process='', work='')  (read only)
        every rule that applies, each passes / blocks / conditions / unknown, and the verdict, worst first:
        blocked > unknown > allowed-with-conditions > allowed
          machine      the machine is at the site, and ready (mech READINESS operational / ready)
          policy       each WorksitePolicy that applies (by machine class, machine, process, work): certification
                       required (held by the profile, with its prerequisites), material allow / block lists,
                       supervision / PPE (allowed with conditions)
          tool access  the profile's ToolAccess row for that machine (mech): its sign-off and prerequisites
          machine materials  the materials the machine itself lists (ManufacturingLimit group 'material')
        A site that records no material policy at all makes a material question unknown - never assumed open.
    summary(manager, worksite)  (read only): machines, conditions (stated or not), certifications, policies, gaps
    set_condition(manager, condition, value)  sets one WorksiteCondition by hand (stated = True)
    ambient(manager, worksite) -> (min, max, why) for thermal schematics: only stated conditions count
"""
from polariNoCode.analysis_calls import read_only

from worksites.objects.worksite._shared import OPEN, PROV, VERDICTS, loads

READY = ('operational', 'ready')


def _g(r, k, d=''):
    v = r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)
    return d if v is None else v


_SEEDS = {}


def _seed(cls):
    if not _SEEDS:
        from worksites import worksites_seed as S
        _SEEDS.update({'Worksite': S.SEED_WORKSITES, 'WorksiteCondition': S.SEED_CONDITIONS,
                       'WorksiteMachine': S.SEED_MACHINES, 'WorksiteCertification': S.SEED_CERTIFICATIONS,
                       'WorksitePolicy': S.SEED_POLICIES, 'WorksiteMembershipTier': S.SEED_TIERS,
                       'WorksiteMembership': S.SEED_MEMBERSHIPS, 'PersonAvailability': S.SEED_AVAILABILITY})
    return _SEEDS.get(cls, [])


def _rows(manager, cls):
    """the live rows of `cls`; the seed templates only with no manager (offline checks) or when this node holds no
    table for the class at all. An EMPTY live table stays empty: rows a person deleted never come back as templates
    and keep deciding verdicts (review 2026-12-15)"""
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if tables is None or cls not in tables:
        return _seed(cls)
    return list((tables.get(cls) or {}).values())


def _by(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _site(manager, worksite):
    w = _by(manager, 'Worksite', worksite)
    if w is None and worksite and not worksite.startswith('worksite:'):
        w = _by(manager, 'Worksite', 'worksite:' + worksite)
    return w


def _of(manager, cls, site):
    return [r for r in _rows(manager, cls) if _g(r, 'worksite_ref') == _g(site, 'name')]


def _rule(kind, status, words, **detail):
    return dict(rule=kind, status=status, words=words, **detail)


def _applies(policy, mclass, machine, process, work, ownership=''):
    a = loads(_g(policy, 'applies_to_json'), {}) or {}
    tests = (('machine_classes', mclass), ('machines', machine), ('processes', process), ('work', work),
             ('ownership', ownership))
    for key, val in tests:
        lst = a.get(key) or []
        if lst and val not in lst:
            return False
    return True


def _held(manager, profile):
    p = next((r for r in _rows(manager, 'AccessProfile') if _g(r, 'name') == profile), None) if profile else None
    return p, set(loads(_g(p, 'held_signoffs_json'), [])) if p is not None else set()


def _cert_chain(manager, cert, seen=None):
    """the certification and every prerequisite under it (WorksiteCertification rows), in order."""
    seen = seen if seen is not None else []
    if cert in seen:
        return seen
    c = next((r for r in _rows(manager, 'WorksiteCertification') if _g(r, 'name') == cert), None)
    for pre in loads(_g(c, 'prerequisites_json'), []) if c is not None else []:
        _cert_chain(manager, pre, seen)
    seen.append(cert)
    return seen


def _verdict(rules):
    order = {'blocks': 0, 'unknown': 1, 'conditions': 2, 'passes': 3}
    worst = min((order.get(r['status'], 1) for r in rules), default=1)
    return VERDICTS[worst]


def standing(manager, profile, site):
    """(role, tier row or None, why): a person's standing at a site - owner by Worksite.owner_ref, else their
    WorksiteMembership row; (None, None, why) when they have none"""
    if not profile:
        return None, None, 'no profile named'
    if _g(site, 'owner_ref') == profile:
        return 'owner', None, 'owns %s' % _g(site, 'name')
    m = next((r for r in _rows(manager, 'WorksiteMembership') if _g(r, 'profile_ref') == profile
              and _g(r, 'worksite_ref') == _g(site, 'name')), None)
    if m is None:
        return None, None, '%s holds no membership at %s' % (profile, _g(site, 'name'))
    tier = _by(manager, 'WorksiteMembershipTier', _g(m, 'tier_ref')) if _g(m, 'tier_ref') else None
    return _g(m, 'role') or 'member', tier, '%s at %s%s' % (_g(m, 'role') or 'member', _g(site, 'name'),
                                                          (' (%s)' % _g(tier, 'title')) if tier is not None else '')


def _standing_rules(manager, site, profile, profile_found, machine_row):
    """wks-3: may this person be at this site at all, and use this machine (ownership)"""
    rules = []
    if not profile or not profile_found:
        return rules
    own = _g(site, 'ownership')
    role, _tier, why = standing(manager, profile, site)
    if not own:
        rules.append(_rule('site-standing', 'unknown', '%s states no ownership, so who may use it is unknown'
                           % _g(site, 'name')))
    elif own not in OPEN and role is None:
        rules.append(_rule('site-standing', 'blocks', '%s is %s and %s' % (_g(site, 'name'), own, why),
                           need='membership at %s' % _g(site, 'name')))
    else:
        rules.append(_rule('site-standing', 'passes', why if role else '%s is %s' % (_g(site, 'name'), own),
                           role=role or 'public'))
    if machine_row is not None and _g(machine_row, 'ownership') in ('personal', 'household'):
        owner = _g(machine_row, 'owner_ref')
        shared = loads(_g(machine_row, 'shared_with_json'), [])
        if owner and owner != profile and profile not in shared:
            rules.append(_rule('machine-owner', 'blocks', "%s is %s's %s machine; it needs the owner's permission" % (
                _g(machine_row, 'machine_ref'), owner, _g(machine_row, 'ownership')),
                               need="%s's permission to use %s" % (owner, _g(machine_row, 'machine_ref'))))
        elif not owner:
            rules.append(_rule('machine-owner', 'unknown', '%s is %s but names no owner' % (
                _g(machine_row, 'machine_ref'), _g(machine_row, 'ownership'))))
    return rules


def _policy_rules(manager, site, profile, profile_found, held, mclass, machine, process, material, work,
                  ownership=''):
    """the rules a site's own policies give (certifications, membership, material lists, supervision / PPE)"""
    rules = []
    role = standing(manager, profile, site)[0] if profile and profile_found else None
    pols = [p for p in _of(manager, 'WorksitePolicy', site) if _applies(p, mclass, machine, process, work, ownership)]
    mat_pols = [p for p in pols if _g(p, 'kind').startswith('material-')]
    for p in pols:
        kind, src = _g(p, 'kind'), '%s (%s)' % (_g(p, 'basis'), _g(p, 'source'))
        if kind == 'certification-required':
            chain = _cert_chain(manager, _g(p, 'certification_ref'))
            if not profile or not profile_found:
                rules.append(_rule(kind, 'unknown', 'needs %s; %s' % (' then '.join(chain), 'no profile named'
                                                                       if not profile else 'profile not found'),
                                   policy=_g(p, 'name'), source=src))
            else:
                missing = [c for c in chain if c not in held]
                rules.append(_rule(kind, 'blocks' if missing else 'passes',
                                   ('missing %s' % ', '.join(missing)) if missing else 'holds %s' % ', '.join(chain),
                                   policy=_g(p, 'name'), source=src, missing=missing))
        elif kind == 'membership-required':
            roles = loads(_g(p, 'roles_json'), []) or ['member']
            if not profile or not profile_found:
                rules.append(_rule(kind, 'unknown', 'needs standing %s; %s' % (' / '.join(roles), 'no profile named'
                                                                              if not profile else 'profile not found'),
                                   policy=_g(p, 'name'), source=src))
            else:
                ok = role in roles or role == 'owner'
                rules.append(_rule(kind, 'passes' if ok else 'blocks', '%s: needs %s, has %s' % (
                    _g(p, 'requirement') or 'membership', ' / '.join(roles), role or 'none'), policy=_g(p, 'name'),
                                   source=src, need='' if ok else 'membership at %s' % _g(site, 'name')))
        elif kind in ('material-allowlist', 'material-blocklist'):
            mats = loads(_g(p, 'materials_json'), [])
            if not material:
                rules.append(_rule(kind, 'unknown', 'no material named; the site %s %s' % (
                    'allows only' if kind.endswith('allowlist') else 'forbids', ', '.join(mats)),
                                   policy=_g(p, 'name'), source=src))
            else:
                bad = (material not in mats) if kind.endswith('allowlist') else (material in mats)
                rules.append(_rule(kind, 'blocks' if bad else 'passes', '%s %s by the site (%s: %s)' % (
                    material, 'not allowed' if bad else 'allowed', kind, ', '.join(mats)), policy=_g(p, 'name'),
                                   source=src))
        elif kind == 'material-any':
            rules.append(_rule(kind, 'passes', 'the site states any material the machine takes', policy=_g(p, 'name'),
                               source=src))
        else:
            rules.append(_rule(kind, 'conditions', _g(p, 'requirement') or kind, policy=_g(p, 'name'), source=src))
    if material and not mat_pols:
        rules.append(_rule('material-policy', 'unknown', '%s records no material policy for this machine / process: '
                                                         'state one (an allow list, a block list, or any)'
                           % _g(site, 'name')))
    return rules


@read_only
def check(manager=None, worksite='', profile='', machine='', material='', process='', work='', **_):
    """Can this profile do this work, on this machine, with this material, at this worksite - and why not."""
    site = _site(manager, worksite or '')
    if site is None:
        return {'ok': False, 'error': 'no Worksite %r' % worksite}
    rules, mclass, wm = [], '', None
    if machine:
        wm = next((m for m in _of(manager, 'WorksiteMachine', site) if _g(m, 'machine_ref') == machine), None)
        if wm is None:
            rules.append(_rule('machine', 'blocks', '%s is not at %s' % (machine, _g(site, 'name'))))
        else:
            mclass = _g(wm, 'machine_class')
            rd = _g(wm, 'readiness') or 'unconfirmed'
            rules.append(_rule('machine', 'passes' if rd in READY else ('unknown' if rd == 'unconfirmed' else 'blocks'),
                               '%s is at the site, readiness %s' % (machine, rd), machine_class=mclass))
        cap = next((c for c in _rows(manager, 'ManufacturingCapability') if _g(c, 'name') == machine), None)
        if cap is not None and not process:
            process = _g(cap, 'process')
    prow, held = _held(manager, profile)
    if profile and prow is None:
        rules.append(_rule('profile', 'unknown', 'no AccessProfile %r' % profile))
    rules += _standing_rules(manager, site, profile, prow is not None, wm)
    rules += _policy_rules(manager, site, profile, prow is not None, held, mclass, machine, process, material, work,
                           _g(wm, 'ownership') if wm is not None else '')
    if machine and profile:
        ta = next((a for a in _rows(manager, 'ToolAccess') if _g(a, 'profile_ref') == profile
                   and _g(a, 'capability_ref') == machine), None)
        if ta is not None and _g(ta, 'signoff_required'):
            need = list(loads(_g(ta, 'prerequisite_signoffs_json'), [])) + [_g(ta, 'signoff_required')]
            missing = [c for c in need if c not in held]
            rules.append(_rule('tool-access', 'blocks' if missing else 'passes',
                               ('missing %s' % ', '.join(missing)) if missing else 'holds %s' % ', '.join(need),
                               access=_g(ta, 'name')))
    if machine and material:
        mats = [_g(l, 'text_value') for l in _rows(manager, 'ManufacturingLimit')
                if _g(l, 'capability_ref') == machine and _g(l, 'group') == 'material']
        if mats:
            rules.append(_rule('machine-materials', 'passes' if material in mats else 'blocks',
                               '%s %s the materials the machine lists (%s)' % (material, 'is in' if material in mats
                                                                                 else 'is not in', ', '.join(mats))))
        else:
            rules.append(_rule('machine-materials', 'unknown', 'the machine lists no materials'))
    if not rules:
        rules.append(_rule('nothing', 'unknown', 'name a machine, a material, a process or a kind of work'))
    return {'ok': True, 'worksite': _g(site, 'name'), 'profile': profile, 'machine': machine, 'machine_class': mclass,
            'process': process, 'material': material, 'work': work, 'verdict': _verdict(rules), 'rules': rules}


def conditions(manager, site):
    out = {}
    for c in _of(manager, 'WorksiteCondition', site):
        out[_g(c, 'quantity')] = (float(_g(c, 'value') or 0.0), bool(_g(c, 'stated')), _g(c, 'unit'))
    return out


def ambient(manager, worksite):
    """(min C, max C, why) from the site's STATED ambient conditions; None for an end nobody has stated."""
    site = _site(manager, worksite)
    if site is None:
        return None, None, 'no Worksite %r' % worksite
    c = conditions(manager, site)
    lo = c.get('ambient-min-C')
    hi = c.get('ambient-max-C')
    lo = lo[0] if lo and lo[1] else None
    hi = hi[0] if hi and hi[1] else None
    why = '' if lo is not None and hi is not None else '%s: ambient %s not stated (set it on /display/worksites)' % (
        _g(site, 'name'), ' and '.join(x for x, v in (('min', lo), ('max', hi)) if v is None))
    return lo, hi, why


@read_only
def summary(manager=None, worksite='', **_):
    """A worksite's machines, conditions (stated or not), certifications and policies, with what is not stated."""
    site = _site(manager, worksite or '')
    if site is None:
        return {'ok': False, 'error': 'no Worksite %r' % worksite}
    conds = conditions(manager, site)
    gaps = ['condition %s not stated' % q for q, (_v, st, _u) in conds.items() if not st]
    pols = _of(manager, 'WorksitePolicy', site)
    if not any(_g(p, 'kind').startswith('material-') for p in pols):
        gaps.append('no material policy recorded')
    return {'ok': True, 'worksite': _g(site, 'name'), 'kind': _g(site, 'kind'),
            'machines': [{k: _g(m, k) for k in ('machine_ref', 'machine_class', 'count', 'readiness')}
                         for m in _of(manager, 'WorksiteMachine', site)],
            'conditions': {q: {'value': v if st else None, 'unit': u, 'stated': st} for q, (v, st, u) in conds.items()},
            'certifications': [_g(c, 'name') for c in _of(manager, 'WorksiteCertification', site)],
            'policies': [{k: _g(p, k) for k in ('name', 'kind', 'applies_to_json', 'materials_json',
                                                 'certification_ref', 'basis')} for p in pols],
            'gaps': gaps}


def set_condition(manager=None, condition='', value='', stated_by='', **_):
    """Set one WorksiteCondition by hand: the page's edit box. value '' clears it back to not stated."""
    row = next((r for r in ((getattr(manager, 'objectTables', None) or {}).get('WorksiteCondition') or {}).values()
                if _g(r, 'name') == condition), None) if manager is not None else None
    if row is None:
        return {'ok': False, 'error': 'no WorksiteCondition %r in the live table' % condition}
    if value in ('', None):
        row.value, row.stated = 0.0, False
    else:
        try:
            v = float(value)
        except (TypeError, ValueError):
            return {'ok': False, 'error': 'value must be a number, got %r' % value}
        if v < 0 and not row.signed:
            return {'ok': False, 'error': '%s cannot be negative' % row.quantity}
        row.value, row.stated = v, True
    row.stated_by = stated_by or 'set on the page'
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason='worksite-condition')
    except Exception:                                      # noqa: BLE001
        pass
    return {'ok': True, 'condition': condition, 'value': row.value if row.stated else None, 'stated': row.stated,
            'provenance': PROV}


def _site_of(manager, access, capability):
    """(site, why): the worksite for one ToolAccess - by its venue, else the one site that records the machine"""
    venue = _g(access, 'venue_ref')
    if venue:
        site = next((w for w in _rows(manager, 'Worksite') if _g(w, 'venue_ref') == venue), None)
        if site is not None:
            return site, ''
    holders = {_g(m, 'worksite_ref') for m in _rows(manager, 'WorksiteMachine') if _g(m, 'machine_ref') == capability}
    if len(holders) == 1:
        return _site(manager, holders.pop()), ''
    if len(holders) > 1:
        return None, '%s is recorded at %d worksites (%s): name its venue on the ToolAccess row' % (
            capability, len(holders), ', '.join(sorted(holders)))
    return None, ''


def site_policy(manager, candidate, access, material, process, held, profile):
    """mech part_feasibility_for_profile's site_policy hook: one capability's venue rules as exclude / needs / gaps"""
    cap = candidate.get('capability', '')
    site, why = _site_of(manager, access, cap)
    if site is None:
        return {'gaps': [why]} if why else {}
    wm = next((m for m in _of(manager, 'WorksiteMachine', site) if _g(m, 'machine_ref') == cap), None)
    out = {'site': _g(site, 'name'), 'gaps': [], 'extra_needs': [], 'conditions': [], 'exclude_reason': ''}
    if wm is None:
        out['gaps'].append('%s is not recorded at %s, so its machine-class policies cannot be applied'
                           % (cap, _g(site, 'name')))
    mclass = _g(wm, 'machine_class') if wm is not None else ''
    already = set(loads(_g(access, 'prerequisite_signoffs_json'), [])) | {_g(access, 'signoff_required')}
    blocked = []
    rules = _standing_rules(manager, site, profile, True, wm) + _policy_rules(
        manager, site, profile, True, set(held), mclass, cap, process, material, '',
        _g(wm, 'ownership') if wm is not None else '')
    for r in rules:
        if r['status'] == 'blocks' and r.get('need'):
            if r['need'] not in out['extra_needs']:
                out['extra_needs'].append(r['need'])
        elif r['status'] == 'blocks' and r['rule'] == 'certification-required':
            out['extra_needs'] += ["sign-off '%s' (%s)" % (c, _g(site, 'name')) for c in r.get('missing') or []
                                   if c not in already]
        elif r['status'] == 'blocks':
            blocked.append(r['words'])
        elif r['status'] == 'unknown':
            out['gaps'].append(r['words'])
        elif r['status'] == 'conditions':
            out['conditions'].append(r['words'])
    out['exclude_reason'] = '; '.join(blocked)
    return out


@read_only
def part_feasibility(manager=None, variant='', profile='', material='', process='', wall_nozzle_multiple=2.0,
                     orientation_mode='combined', **_):
    """worksite-part-feasibility: mech-part-feasibility-for-profile with each venue's own policies applied."""
    from mech.custom.profile_feasibility import part_feasibility_for_profile
    try:
        wall = float(wall_nozzle_multiple) if wall_nozzle_multiple not in ('', None) else 2.0
    except (TypeError, ValueError):
        return {'ok': False, 'error': 'wall_nozzle_multiple must be a number'}
    res = part_feasibility_for_profile(manager, variant=variant, profile=profile, material=material, process=process,
                                       wall_nozzle_multiple=wall, orientation_mode=orientation_mode or 'combined',
                                       site_policy=site_policy)
    if res.get('ok'):
        res['site_policies'] = 'applied (arc wks-2)'
    return res
