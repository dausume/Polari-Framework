"""
@module maker_projects.custom.project_assess

arc prj-1 (Dustin 2026-12-12): "someone is able to set a project they want to work towards making and we have a
'Project Management' page that first assesses the viability of it and what they need to do to make it viable ...
multiple people on the project, and different people may have access to different workspaces with different tools."

    assess(manager, project, week_of='', write='yes')
        For every need of the project (its MakerProjectNeed rows, plus one tool need per tool of each operation when
        the target is a routing), the routes that meet it, in Dustin's order:
          member-access              a member can already use a matching machine at a worksite (worksite-check:
                                     allowed / with conditions / unknown), with their usable hours a week there
                                     (worksite-access, capped by what they pledged) and the weeks the need takes
          get-certified              a member is blocked only by a sign-off or a membership they could get
          (1) recruit                someone NOT on the project can use a matching machine (named, with where)
          (2) kit-open  (3) assembled-open  (4) commercial-open-flashable (preferred among commercial)
          (5) commercial-closed-superset
                                     ToolAcquisitionOption rows for the need's reference tool or process, with the
                                     cited price and how they compare with the open reference
        The chosen route per need is the first route, in that order, that is not blocked. The project's verdict:
          viable-now          every need met by a member now (allowed or with conditions)
          viable-after-steps  every need has a route, some need steps (a sign-off, a recruit, a purchase)
          unknown             some need's best route cannot be judged (unknown verdicts, missing data)
          not-viable          some need has no route at all
        Costs add the chosen acquisitions' stated prices; an unstated price makes the total a lower bound. A stated
        budget is compared. Nothing is invented: every gap is listed.
    create / add_member / add_need: write the rows the page's forms need.
    options(manager, reference='', process='')  (read only): the acquisition options for a reference tool.
"""
import json
from datetime import datetime

from polariNoCode.analysis_calls import read_only

from maker_projects.objects.project._shared import ACQUISITION_ROUTES, COMMERCIAL_ROUTES, PROV, ROUTES, VERDICTS, loads

ORDER = {r: i for i, r in enumerate(ROUTES)}
OK_VERDICTS = ('allowed', 'allowed-with-conditions')


def _g(r, k, d=''):
    v = r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)
    return d if v is None else v


_SEEDS = {}


def _seed(cls):
    if not _SEEDS:
        from maker_projects import maker_projects_seed as S
        _SEEDS.update({'ToolAcquisitionOption': S.SEED_OPTIONS, 'MakerProject': S.SEED_PROJECTS,
                       'MakerProjectMember': S.SEED_MEMBERS, 'MakerProjectNeed': S.SEED_NEEDS})
    return _SEEDS.get(cls, [])


def _rows(manager, cls):
    """live rows; seed templates only offline or where the node holds no table for the class (an emptied live table
    stays empty - review 2026-12-15, as worksites' _rows)"""
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if tables is not None and cls in tables:
        return list((tables.get(cls) or {}).values())
    if cls in ('ToolAcquisitionOption', 'MakerProject', 'MakerProjectMember', 'MakerProjectNeed'):
        return _seed(cls)
    from worksites.custom.worksite_check import _rows as wrows
    return wrows(manager, cls)


def _project(manager, name):
    p = next((r for r in _rows(manager, 'MakerProject') if _g(r, 'name') == name), None)
    if p is None and name and not name.startswith('project:'):
        p = next((r for r in _rows(manager, 'MakerProject') if _g(r, 'name') == 'project:' + name), None)
    return p


def _members(manager, proj):
    ms = [m for m in _rows(manager, 'MakerProjectMember') if _g(m, 'project_ref') == _g(proj, 'name')]
    out = {_g(m, 'profile_ref'): m for m in ms if _g(m, 'role') != 'invited'}
    owner = _g(proj, 'owner_ref')
    if owner and owner not in out:
        out[owner] = {'profile_ref': owner, 'role': 'lead', 'hours_pledged': 0.0}
    return out


def _cap(manager, name):
    return next((c for c in _rows(manager, 'ManufacturingCapability') if _g(c, 'name') == name), None)


#: the limits that make a tool's envelope (a need or option is held to each one it states; more is better)
ENVELOPE_KEYS = ('build_x', 'build_y', 'build_z', 'platen_x', 'platen_y', 'pressure_MPa', 'max_temp_C')


def _envelope(manager, machine):
    out = {}
    for l in _rows(manager, 'ManufacturingLimit'):
        if _g(l, 'capability_ref') == machine and _g(l, 'key') in ENVELOPE_KEYS:
            out[_g(l, 'key')] = float(_g(l, 'value') or 0.0)
    return out


def _matches(manager, need, machine, differs=None):
    """(match, why): does this machine meet the need - 'yes', 'unknown' (envelope not stated), or '' (no)"""
    cap_ref, proc = _g(need, 'capability_ref'), _g(need, 'process')
    if cap_ref and machine == cap_ref:
        return 'yes', 'the reference tool itself'
    cap = _cap(manager, machine)
    mproc = _g(cap, 'process') if cap is not None else ''
    want = proc or (_g(_cap(manager, cap_ref), 'process') if cap_ref and _cap(manager, cap_ref) is not None else '')
    if not want or mproc != want:
        return '', ''
    env = loads(_g(need, 'min_envelope_json'), {}) or {}
    if not env and cap_ref:
        env = _envelope(manager, cap_ref)                  # the reference tool's own envelope is the bar
        env_src = 'the reference %s envelope' % cap_ref
    else:
        env_src = 'the stated envelope'
    if not env:
        return 'yes', 'same process (%s); no envelope to compare' % want
    have = dict(_envelope(manager, machine), **(differs or {}))  # an offer's deviations from the design count
    missing = [k for k in env if k not in have]
    if missing:
        return 'unknown', '%s states no %s' % (machine, ', '.join(missing))
    short = ['%s %g < %g' % (k, have[k], env[k]) for k in env if have[k] + 1e-9 < env[k]]
    return ('', '') if short else ('yes', 'same process, envelope >= %s' % env_src)


def _sites_with(manager, need):
    """[(site row, machine row, match, why)] for every worksite machine that meets the need"""
    from worksites.custom.worksite_check import _rows as wrows
    sites = {_g(s, 'name'): s for s in wrows(manager, 'Worksite')}
    out = []
    for m in wrows(manager, 'WorksiteMachine'):
        ok, why = _matches(manager, need, _g(m, 'machine_ref'))
        if ok and _g(m, 'worksite_ref') in sites:
            out.append((sites[_g(m, 'worksite_ref')], m, ok, why))
    return out


def _person_route(manager, profile, site, machine, need, pledged, week_of):
    from worksites.custom.worksite_check import check
    from worksites.custom.worksite_time import access
    c = check(manager, worksite=_g(site, 'name'), profile=profile, machine=_g(machine, 'machine_ref'),
              material=_g(need, 'material'))
    blocks = [r for r in c.get('rules', []) if r['status'] == 'blocks']
    fixable = [r for r in blocks if r['rule'] in ('certification-required', 'tool-access', 'site-standing',
                                                   'membership-required')]
    route = {'profile': profile, 'worksite': _g(site, 'name'), 'machine': _g(machine, 'machine_ref'),
             'check_verdict': c.get('verdict'),
             'issues': [r['words'] for r in c.get('rules', []) if r['status'] != 'passes']}
    if c.get('verdict') == 'blocked':
        if blocks and len(fixable) == len(blocks):
            route.update(route='get-certified', status='steps', steps=[r['words'] for r in fixable])
        else:
            route.update(route='member-access', status='blocked')
        return route
    a = access(manager, profile=profile, worksite=_g(site, 'name'), week_of=week_of)
    hrs = a.get('hours_per_week') if a.get('ok') else None
    if hrs is not None and pledged:
        hrs = min(hrs, pledged)
    route.update(route='member-access', status='now' if c['verdict'] in OK_VERDICTS else 'unknown',
                 hours_per_week=hrs, hours_gaps=a.get('gaps', []) if a.get('ok') else [a.get('error')],
                 cost=a.get('cost'))
    need_h = float(_g(need, 'hours_needed') or 0.0)
    if need_h > 0:
        route['weeks'] = round(need_h / hrs, 2) if hrs else None
    return route


def _options(manager, need, currency='USD'):
    cap_ref = _g(need, 'capability_ref')
    out = []
    for o in _rows(manager, 'ToolAcquisitionOption'):
        if _g(o, 'route') not in ACQUISITION_ROUTES:
            continue
        if _g(o, 'route') in COMMERCIAL_ROUTES:
            # D-prj-6: a commercial product is only a checklist of the open references it meets
            meets = (loads(_g(o, 'meets_json'), {}) or {}).get(cap_ref)
            if meets in ('yes', 'unclear'):
                out.append({'route': _g(o, 'route'), 'option': _g(o, 'name'), 'product': _g(o, 'product'),
                            'maker': _g(o, 'maker'), 'url': _g(o, 'url'),
                            'price': float(_g(o, 'price') or 0.0) if _g(o, 'price_stated') else None,
                            'currency': _g(o, 'currency'), 'price_read_on': _g(o, 'price_read_on'),
                            'open_flashable': _g(o, 'open_flashable'), 'meets': meets, 'assembly_hours': None,
                            'status': 'steps' if meets == 'yes' else 'unknown',
                            'issues': [] if meets == 'yes' else ['not checked whether it meets the %s standard' % cap_ref]})
            continue
        # open routes: an offer of an open tool, held to the need exactly like a machine at a worksite
        tool = _g(o, 'tool_ref')
        differs = {k: float(v) for k, v in (loads(_g(o, 'specs_json'), {}) or {}).items() if isinstance(v, (int, float))}
        m, why = _matches(manager, need, tool, differs)
        if not m:
            continue
        cap = _cap(manager, tool)
        out.append({'route': _g(o, 'route'), 'option': _g(o, 'name'), 'tool': tool, 'product': _g(o, 'product'),
                    'maker': _g(o, 'maker'), 'url': _g(o, 'url'),
                    'price': float(_g(o, 'price') or 0.0) if _g(o, 'price_stated') else None,
                    'currency': _g(o, 'currency'), 'price_read_on': _g(o, 'price_read_on'),
                    'open_flashable': _g(o, 'open_flashable'), 'match': why,
                    'design_licence': _g(o, 'design_licence'), 'firmware': _g(o, 'firmware'),
                    'simulated': bool(cap is not None and _g(cap, 'tool_ref')),
                    'assembly_hours': float(_g(o, 'assembly_hours') or 0.0) if _g(o, 'assembly_hours_stated')
                    else None,
                    'status': 'steps' if m == 'yes' else 'unknown',
                    'issues': [] if m == 'yes' else [why]})
    # within a route: priced in the project's currency first (prices in other currencies are never converted)
    out.sort(key=lambda r: (ORDER[r['route']], r['price'] is None, r['currency'] != currency, r['price'] or 0.0))
    return out


def _routing_needs(manager, proj):
    if _g(proj, 'target_kind') != 'routing' or not _g(proj, 'target_ref'):
        return []
    out = []
    ops = [o for o in _rows(manager, 'RoutingOperation') if _g(o, 'routing_ref') == _g(proj, 'target_ref')]
    for o in sorted(ops, key=lambda o: float(_g(o, 'sequence') or 0)):
        for t in (loads(_g(o, 'tool_use_json'), {}) or {}).get('tool_refs') or []:
            out.append({'name': '%s|%s|%s' % (_g(proj, 'name'), _g(o, 'name'), t), 'kind': 'tool',
                        'capability_ref': t, 'process': '', 'min_envelope_json': '{}', 'material': '',
                        'hours_needed': 0.0, 'derived_from': 'RoutingOperation:%s' % _g(o, 'name')})
    return out


def _assess_need(manager, need, members, week_of, currency='USD'):
    res = {'need': _g(need, 'name'), 'kind': _g(need, 'kind'), 'capability': _g(need, 'capability_ref'),
           'process': _g(need, 'process'), 'material': _g(need, 'material'),
           'hours_needed': float(_g(need, 'hours_needed') or 0.0) or None, 'routes': [], 'gaps': []}
    if _g(need, 'kind') == 'material':
        res['gaps'].append('material sourcing is not assessed yet (prj-2: supplychain sources); the material is '
                           'checked against each tool route\'s site policy')
        res.update(status='unknown', chosen=None)
        return res
    if _g(need, 'kind') == 'hours' and not (_g(need, 'capability_ref') or _g(need, 'process')):
        res['gaps'].append('an hours need names no tool or process')
        res.update(status='unknown', chosen=None)
        return res
    places = _sites_with(manager, need)
    unknown_match = [w for s, m, ok, w in places if ok == 'unknown']
    if unknown_match:
        res['gaps'] += ['machine match unknown: ' + w for w in unknown_match]
    for profile, mem in sorted(members.items()):
        for site, machine, ok, why in places:
            r = _person_route(manager, profile, site, machine, need, float(_g(mem, 'hours_pledged') or 0.0), week_of)
            r['match'] = why
            if ok == 'unknown' and r['status'] == 'now':
                r['status'] = 'unknown'
            res['routes'].append(r)
    from worksites.custom.worksite_check import check
    others = sorted({_g(p, 'name') for p in _rows(manager, 'AccessProfile')} - set(members))
    for profile in others:
        for site, machine, ok, why in places:
            c = check(manager, worksite=_g(site, 'name'), profile=profile, machine=_g(machine, 'machine_ref'),
                      material=_g(need, 'material'))
            if c.get('verdict') in OK_VERDICTS:
                res['routes'].append({'route': 'recruit', 'status': 'steps', 'profile': profile,
                                      'worksite': _g(site, 'name'), 'machine': _g(machine, 'machine_ref'),
                                      'check_verdict': c['verdict'], 'match': why,
                                      'steps': ['recruit %s (can use %s at %s)' % (profile, _g(machine, 'machine_ref'),
                                                                                    _g(site, 'name'))]})
    res['routes'] += _options(manager, need, currency)
    if not any(r['route'] in ACQUISITION_ROUTES for r in res['routes']):
        res['gaps'].append('no ToolAcquisitionOption recorded for %s' % (_g(need, 'capability_ref') or
                                                                         _g(need, 'process') or 'this need'))
    rank = {'now': 0, 'steps': 1, 'unknown': 2}
    live = [r for r in res['routes'] if r.get('status') in rank]
    # people first (a member, a sign-off, a recruit), in route order even when unknown; then purchases, where a known
    # fit beats an unknown one before route order applies
    live.sort(key=lambda r: (r['route'] in ACQUISITION_ROUTES,
                             rank[r['status']] if r['route'] in ACQUISITION_ROUTES else 0,
                             ORDER[r['route']], rank[r['status']], -(r.get('hours_per_week') or 0),
                             r.get('price') is None, r.get('currency', currency) != currency, r.get('price') or 0.0))
    res['chosen'] = live[0] if live else None
    res['status'] = live[0]['status'] if live else 'none'
    return res


def _verdict(needs):
    st = {n['status'] for n in needs}
    if not needs:
        return 'unknown'
    if 'none' in st:
        return 'not-viable'
    if 'unknown' in st:
        return 'unknown'
    if 'steps' in st:
        return 'viable-after-steps'
    return 'viable-now'


def _step_words(n):
    c = n.get('chosen')
    if not c:
        return None
    what = n['capability'] or n['process'] or n['need']
    if c['route'] == 'member-access':
        w = '%s uses %s at %s' % (c['profile'], c['machine'], c['worksite'])
        if c.get('weeks'):
            w += ' (%s weeks at %s h / week)' % (c['weeks'], c['hours_per_week'])
        return w
    if c['route'] in ('get-certified', 'recruit'):
        return '%s: %s' % (what, '; '.join(c.get('steps') or []))
    price = ('%s %s (read %s)' % (c['price'], c['currency'], c['price_read_on'])) if c.get('price') is not None \
        else 'price not stated'
    if 'meets' in c:
        cmp = 'meets the open tool standard: %s' % c['meets']
    else:
        cmp = 'the open tool %s%s' % (c.get('tool'), '' if c.get('simulated') else ' (not yet simulated)')
    return '%s: %s - %s by %s, %s; open firmware: %s; %s' % (
        what, c['route'], c['product'], c['maker'], price, c['open_flashable'], cmp)


@read_only
def assess_read(manager=None, project='', week_of='', **_):
    return _assess(manager, project, week_of)


def _assess(manager, project, week_of):
    proj = _project(manager, project or '')
    if proj is None:
        return {'ok': False, 'error': 'no MakerProject %r' % project}
    members = _members(manager, proj)
    if not members:
        return {'ok': False, 'error': '%s has no lead and no members' % _g(proj, 'name')}
    needs = [n for n in _rows(manager, 'MakerProjectNeed') if _g(n, 'project_ref') == _g(proj, 'name')]
    needs += _routing_needs(manager, proj)
    gaps = []
    if not needs:
        gaps.append('the project names no needs (add tools / materials / hours, or target a routing)')
    try:
        out_needs = [_assess_need(manager, n, members, week_of, _g(proj, 'currency') or 'USD') for n in needs]
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    verdict = _verdict(out_needs) if needs else 'unknown'
    pcur = _g(proj, 'currency') or 'USD'
    by_cur, unpriced = {}, []
    for n in out_needs:
        c = n.get('chosen') or {}
        if c.get('route') in ACQUISITION_ROUTES:
            if c.get('price') is None:
                unpriced.append(c['product'])
            else:
                by_cur[c['currency']] = round(by_cur.get(c['currency'], 0.0) + c['price'], 2)
    total = by_cur.get(pcur, 0.0)
    other = sorted(k for k in by_cur if k != pcur)
    cost = {'acquisitions': total, 'currency': pcur, 'by_currency': by_cur, 'lower_bound': bool(unpriced or other),
            'unpriced': unpriced, 'other_currencies': other}
    if other:
        gaps.append('chosen purchases priced in %s are not converted to %s' % (', '.join(other), pcur))
    if _g(proj, 'budget_stated'):
        cost['budget'] = float(_g(proj, 'budget') or 0.0)
        cost['within_budget'] = False if total > cost['budget'] else (None if (unpriced or other) else True)
    for n in out_needs:
        gaps += ['%s: %s' % (n['need'], g) for g in n['gaps']]
    steps = [s for s in (_step_words(n) for n in out_needs) if s]
    return {'ok': True, 'project': _g(proj, 'name'), 'title': _g(proj, 'title'), 'members': sorted(members),
            'verdict': verdict, 'needs': out_needs, 'steps': steps, 'cost': cost, 'gaps': gaps,
            'verdict_order': list(VERDICTS)}


def assess(manager=None, project='', week_of='', write='yes', **_):
    """maker-project-assess: the project's viability, the routes per need, the chosen steps, cost and gaps."""
    res = _assess(manager, project, week_of)
    if not res.get('ok') or str(write).lower() in ('no', 'false', '0'):
        return res
    res['written'] = _write(manager, res)
    return res


def _write(manager, res):
    tables = getattr(manager, 'objectTables', None)
    if tables is None:
        return 'not written: no live manager'
    from maker_projects.objects.project.MakerProjectAssessment import MakerProjectAssessment
    name = '%s|assessment' % res['project']
    fields = dict(verdict=res['verdict'], needs_json=json.dumps(res['needs'], default=str),
                  steps_json=json.dumps(res['steps']), cost_json=json.dumps(res['cost']),
                  gaps_json=json.dumps(res['gaps']), assessed_at=datetime.now().isoformat(timespec='seconds'))
    row = next((r for r in (tables.get('MakerProjectAssessment') or {}).values() if _g(r, 'name') == name), None)
    if row is None:
        MakerProjectAssessment(manager=manager, name=name, project_ref=res['project'], is_prior=False,
                               provenance_id=PROV, **fields)
    else:
        for k, v in fields.items():
            setattr(row, k, v)
    unsaved = _persist(manager)
    return name + ('; ' + unsaved if unsaved else '')


def _persist(manager):
    """schedule the save; '' when scheduled, else why not - the caller says so instead of claiming it was written
    (review 2026-12-15)"""
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason='maker-project')
        return ''
    except Exception as exc:                               # noqa: BLE001
        print('[maker_projects] save not scheduled: %s' % exc, flush=True)
        return 'save not scheduled (%s): the row lives in memory until the next save' % exc


def _key(text):
    return ''.join(ch if ch.isalnum() else '-' for ch in str(text).lower()).strip('-')


def create(manager=None, title='', owner='', goal='', target_kind='free', target_ref='', budget='', currency='USD',
           deadline='', **_):
    """Start a project: its lead (an AccessProfile) is its first member."""
    from maker_projects.objects.project._shared import TARGET_KINDS
    if not title or not owner:
        return {'ok': False, 'error': 'a project needs a title and an owner (AccessProfile name)'}
    if not any(_g(p, 'name') == owner for p in _rows(manager, 'AccessProfile')):
        return {'ok': False, 'error': 'no AccessProfile %r' % owner}
    if target_kind not in TARGET_KINDS:
        return {'ok': False, 'error': 'target_kind must be one of %s' % ', '.join(TARGET_KINDS)}
    name = 'project:' + _key(title)
    if _project(manager, name) is not None:
        return {'ok': False, 'error': '%s already exists' % name}
    b = None
    if budget not in ('', None):
        try:
            b = float(budget)
        except (TypeError, ValueError):
            return {'ok': False, 'error': 'budget must be a number'}
    from maker_projects.objects.project.MakerProject import MakerProject
    from maker_projects.objects.project.MakerProjectMember import MakerProjectMember
    MakerProject(manager=manager, name=name, title=title, goal=goal, owner_ref=owner, target_kind=target_kind,
                 target_ref=target_ref, budget=b or 0.0, budget_stated=b is not None, currency=currency,
                 deadline=deadline, status='idea', provenance_id=PROV)
    MakerProjectMember(manager=manager, name='%s|%s' % (name, owner), project_ref=name, profile_ref=owner,
                       role='lead', provenance_id=PROV)
    unsaved = _persist(manager)
    return dict({'ok': True, 'project': name}, **({'unsaved': unsaved} if unsaved else {}))


def add_member(manager=None, project='', profile='', role='member', hours_pledged='', **_):
    proj = _project(manager, project or '')
    if proj is None:
        return {'ok': False, 'error': 'no MakerProject %r' % project}
    if not any(_g(p, 'name') == profile for p in _rows(manager, 'AccessProfile')):
        return {'ok': False, 'error': 'no AccessProfile %r' % profile}
    try:
        h = float(hours_pledged) if hours_pledged not in ('', None) else 0.0
    except (TypeError, ValueError):
        return {'ok': False, 'error': 'hours_pledged must be a number'}
    from maker_projects.objects.project.MakerProjectMember import MakerProjectMember
    name = '%s|%s' % (_g(proj, 'name'), profile)
    if any(_g(m, 'name') == name for m in _rows(manager, 'MakerProjectMember')):
        return {'ok': False, 'error': '%s is already on %s' % (profile, _g(proj, 'name'))}
    MakerProjectMember(manager=manager, name=name, project_ref=_g(proj, 'name'), profile_ref=profile,
                       role=role or 'member', hours_pledged=h, provenance_id=PROV)
    unsaved = _persist(manager)
    return dict({'ok': True, 'member': name}, **({'unsaved': unsaved} if unsaved else {}))


def add_need(manager=None, project='', kind='tool', capability='', process='', material='', hours_needed='',
             min_envelope_json='', description='', **_):
    from maker_projects.objects.project._shared import NEED_KINDS
    proj = _project(manager, project or '')
    if proj is None:
        return {'ok': False, 'error': 'no MakerProject %r' % project}
    if kind not in NEED_KINDS:
        return {'ok': False, 'error': 'kind must be one of %s' % ', '.join(NEED_KINDS)}
    if kind in ('tool', 'hours') and not (capability or process):
        return {'ok': False, 'error': 'a %s need names a capability (reference tool) or a process' % kind}
    if kind == 'material' and not material:
        return {'ok': False, 'error': 'a material need names a material'}
    try:
        h = float(hours_needed) if hours_needed not in ('', None) else 0.0
    except (TypeError, ValueError):
        return {'ok': False, 'error': 'hours_needed must be a number'}
    env = loads(min_envelope_json, None) if min_envelope_json else {}
    if env is None or not isinstance(env, dict):
        return {'ok': False, 'error': 'min_envelope_json must be {"build_x": mm, ...}'}
    from maker_projects.objects.project.MakerProjectNeed import MakerProjectNeed
    key = _key(capability or process or material)
    name = '%s|%s-%s' % (_g(proj, 'name'), kind, key)
    if any(_g(n, 'name') == name for n in _rows(manager, 'MakerProjectNeed')):
        return {'ok': False, 'error': '%s already exists' % name}
    MakerProjectNeed(manager=manager, name=name, project_ref=_g(proj, 'name'), kind=kind, capability_ref=capability,
                     process=process, material=material, hours_needed=h, min_envelope_json=json.dumps(env),
                     description=description, provenance_id=PROV)
    unsaved = _persist(manager)
    return dict({'ok': True, 'need': name}, **({'unsaved': unsaved} if unsaved else {}))


@read_only
def options(manager=None, reference='', process='', **_):
    """The ways to acquire a tool like `reference` (a capability) or for `process`, in Dustin's route order."""
    need = {'capability_ref': reference, 'process': process, 'min_envelope_json': '{}'}
    rows = _options(manager, need)
    return {'ok': True, 'reference': reference, 'process': process, 'options': rows,
            'by_route': {r: [o['product'] for o in rows if o['route'] == r] for r in ACQUISITION_ROUTES}}
