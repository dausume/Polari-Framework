"""
@module mech.custom.profile_feasibility

dma-6 (DATA_MODEL_ALIGNMENT_PLAN §1a "Tool access is per user" + "Default route policy", EMBEDDED_PLAN_SET_REVIEW_R1
R-9, R-10, R-17): feasibility for ONE PART under ONE ACCESS PROFILE, per scenario. It is a layer over
`mech-part-feasibility` (mech.custom.part_feasibility, unchanged): every capability the profile can reach is judged
by that analysis, and this layer only decides which capabilities each scenario admits, how many pieces each needs,
and which one the route policy picks.

SCENARIOS (cumulative, in this order; objects.access._shared.SCENARIOS):
  now                 owned tools in a ready state (operational / ready) + shared-access tools whose sign-off and
                      prerequisites are all held
  after-sign-offs     + shared-access tools needing a sign-off the profile lacks (each sign-off named)
  once-built          + owned tools not ready (unassembled kit, commissioning, down, unconfirmed state; named)
  after-buying        + purchasable tools (named)
  after-making-tools  + self-manufacturable tools (named)
`catalog` access joins no scenario; it is listed under tool_gap ("which tool would").

PIECES per capability:
  1                   the part fits the envelope (mech-part-feasibility's envelope check passes)
  stated              mech-part-feasibility's own piece count, when the capability states dimension:max_piece_length
  derived             otherwise: the maximum piece length is the LONGEST PIECE OF THIS PART'S CROSS-SECTION THAT
                      PASSES THE SAME ENVELOPE TEST, from build_x / build_y / build_z: the largest of
                        standing        build_z, when the cross-section fits the bed
                        lying, along X  build_x, when the other cross-section side <= build_y (and the third <= build_z)
                        lying, along Y  build_y, likewise
                        lying, diagonal part_feasibility.longest_on_diagonal(width, X, Y) (S sqrt 2 - w on a square bed)
                      and the count is ceil(length / max piece length), equal pieces, each re-checked against the
                      envelope. This is a derived value (from the cited or uncited envelope limits it reads), never a
                      seeded number; splitting itself (joints, splices) is sub-plan H.
  print-orientation slice (EMBEDDED_PLAN_SET_REVIEW_R1 §8): for a part with a print rule set (the lattice beam),
                      mech-part-feasibility judges every orientation for envelope AND print rules and CHOOSES one;
                      `1` then means the whole part fits a rule-passing orientation, `stated` uses
                      min(stated, the chosen orientation's maximum), and `derived` is the chosen orientation's
                      maximum piece length (standing: build_z; lying: the lying maximum above) instead of the best
                      over every orientation. For the seeded slotted lattices lying flat is refused, so the maximum
                      is build_z (standing, printed-Z). orientation_mode='envelope-only' keeps the v1 rule, labelled.
A capability whose material or wall check FAILS, or on which no orientation passes the print rules, is excluded
(named); one whose print rules cannot be judged in any orientation is `undetermined` (named, not a candidate); one
whose other checks cannot be evaluated (no material list, say) stays a candidate and carries its gaps and grade
(`invalid` when a needed limit is missing).

BEST per scenario: fewest pieces; then fewest unlock steps (a sign-off, a build); then the route policy of the
profile (makerspace-first: on equal pieces the owned machine; owned-first: an owned machine whenever one can make it);
then the larger bed area; then the name.

AnalysisCall entry point (seeded in mech_access_seed as `mech-part-feasibility-for-profile`):
  part_feasibility_for_profile(manager, variant, profile, material='', process='', wall_nozzle_multiple=2.0,
                               orientation_mode='combined')
Reads manager.objectTables only; writes nothing. With NO ManufacturingCapability rows loaded it refuses naming the
knob (R-17: mech seeds no machines, no profiles).
"""
import difflib
import json
import math

from mech.custom.part_feasibility import envelope_orientations, longest_on_diagonal, part_feasibility
from mech.objects.access._shared import READY_STATES, ROUTE_POLICIES, SCENARIOS

CAP, LIM, PROF, ACC = 'ManufacturingCapability', 'ManufacturingLimit', 'AccessProfile', 'ToolAccess'
_EPS = 1e-9


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _list(text):
    if isinstance(text, (list, tuple)):
        return [str(x) for x in text]
    try:
        v = json.loads(text or '[]')
    except (TypeError, ValueError):
        return [s.strip() for s in str(text).split(',') if s.strip()]
    return [str(x) for x in v] if isinstance(v, list) else []


# ---- scenario admission (pure) ---------------------------------------------------------------------------------

def admission(access, held):
    """(first scenario that admits this access row or None, [the unlock steps it needs, in words])."""
    kind = _g(access, 'access_kind', '') or ''
    cap = _g(access, 'capability_ref', '')
    if kind == 'owned':
        state = _g(access, 'state', '') or 'unconfirmed'
        if state in READY_STATES:
            return 'now', []
        return 'once-built', ['%s: owned, state %s -> build / commission / confirm it first' % (cap, state)]
    if kind == 'shared-access':
        need = [s for s in _list(_g(access, 'prerequisite_signoffs_json', '[]')) + [_g(access, 'signoff_required', '')]
                if s]
        missing = [s for s in need if s not in held]
        if not missing:
            return 'now', []
        venue = _g(access, 'venue_ref', '') or 'its venue'
        return 'after-sign-offs', ['take sign-off %r at %s (for %s)' % (s, venue, cap) for s in missing]
    if kind == 'purchasable':
        return 'after-buying', ['buy %s%s' % (cap, (' (' + _g(access, 'notes', '') + ')') if _g(access, 'notes', '') else '')]
    if kind == 'self-manufacturable':
        return 'after-making-tools', ['make %s first (its own route)' % cap]
    return None, []


def scenario_index(name):
    return SCENARIOS.index(name)


# ---- pieces (pure, over part_feasibility's checks) -------------------------------------------------------------

def _fits(box, X, Y, Z, axis):
    return next((t for t in envelope_orientations(box, X, Y, Z, axis) if t['fits']), None)


def derived_max_piece(box, length_key, X, Y, Z):
    """Longest piece of this cross-section that passes the envelope test, and how. Pure; see the module doc."""
    a, b = (box[k] for k in ('x', 'y', 'z') if k != length_key)
    cands = []
    if _fits(dict(box, **{length_key: Z}), X, Y, Z, length_key):
        cands.append((Z, 'standing: build_z %g mm' % Z))
    for up, side in ((a, b), (b, a)):           # `up` vertical, `side` across the bed
        if up > Z + _EPS:
            continue
        if side <= Y + _EPS:
            cands.append((X, 'lying along X: build_x %g mm (cross-section %g across, %g up)' % (X, side, up)))
        if side <= X + _EPS:
            cands.append((Y, 'lying along Y: build_y %g mm (cross-section %g across, %g up)' % (Y, side, up)))
        if side <= min(X, Y) + _EPS:
            d = longest_on_diagonal(side, X, Y)
            how = ('%g sqrt 2 - %g = %.3f mm' % (X, side, d)) if abs(X - Y) < _EPS else \
                  'longest %g-wide piece on the %g x %g bed turned flat = %.3f mm' % (side, X, Y, d)
            cands.append((d, 'lying on the diagonal: ' + how))
    cands = [c for c in cands if _fits(dict(box, **{length_key: c[0] - 1e-6}), X, Y, Z, length_key)]
    return max(cands, key=lambda c: c[0]) if cands else (None, 'no orientation of the cross-section fits')


def _pieces_chosen(res, env):
    """pieces_from for a result whose print rules applied (combined mode): the chosen orientation decides."""
    checks = res.get('checks') or {}
    pr = checks.get('print_rules') or {}
    ch = res.get('chosen_orientation')
    if pr.get('status') == 'fail':
        return None, dict(how='no orientation passes the print rules: ' + pr.get('reason', ''), print_rules='fail')
    if ch is None:
        return None, dict(how='print rules undetermined: ' + pr.get('reason', ''), print_rules='not-evaluated')
    tail = dict(orientation=ch['orientation'], material_condition=ch['material_condition'])
    if ch['fits']:
        return 1, dict(tail, how='fits in one piece (%s, %s %s; print rules pass)' % (
            ch['orientation'], ch['build_orientation'], ch['how']))
    stated = checks.get('pieces') or {}
    if stated.get('status') == 'pass':
        return stated['count'], dict(tail, how='%s: %s; %s' % ('stated dimension:max_piece_length' if stated.get('basis')
                                                               == 'stated' else 'chosen orientation shorter than the '
                                                               'stated maximum', stated['rule'], stated.get('basis_words', '')),
                                     max_piece_length_mm=stated['max_piece_length_mm'],
                                     basis='stated' if stated.get('basis') == 'stated' else 'derived')
    if stated.get('status') == 'fail':
        return None, dict(how='a stated-length piece does not fit: ' + stated.get('rule', ''))
    box = dict(env['part_mm'])
    key = max(box, key=box.get)
    L, maxp = box[key], ch['max_piece_length_mm']
    if not maxp:
        return None, dict(how='the chosen orientation %s holds no piece: %s' % (ch['orientation'], ch['max_piece_how']))
    n = int(math.ceil(L / maxp - 1e-12))
    each = L / n
    X, Y, Z = env['envelope_mm']
    fit = next((t for t in envelope_orientations(dict(box, **{key: each}), X, Y, Z, key)
                if t['fits'] and t['orientation'] == ch['build_orientation']), None)
    if fit is None:
        return None, dict(how='derived pieces of %g mm do not fit %s (unexpected)' % (each, ch['orientation']))
    return n, dict(tail, how='derived max piece length %.3f mm (%s, %s: the chosen orientation, print rules pass); '
                             'ceil(%g / %.3f) = %d equal pieces of %.3f mm' % (
                                 maxp, ch['orientation'], ch['max_piece_how'], L, maxp, n, each),
                   max_piece_length_mm=round(maxp, 3), basis='derived', piece_mm=round(each, 3),
                   piece_fits=fit['orientation'] + ' ' + fit['how'])


def pieces_from(res):
    """(count or None, dict(how, ...)) from one mech-part-feasibility result."""
    checks = res.get('checks') or {}
    env = checks.get('envelope') or {}
    if env.get('status') in ('pass', 'fail') and (checks.get('print_rules') or {}).get('applies'):
        return _pieces_chosen(res, env)
    if env.get('status') == 'pass':
        return 1, dict(how='fits in one piece (%s)' % (env['fits']['orientation'] + ' ' + env['fits']['how']))
    if env.get('status') != 'fail':
        return None, dict(how='envelope not evaluated: %s' % env.get('reason', 'unknown'))
    stated = checks.get('pieces') or {}
    if stated.get('status') == 'pass':
        return stated['count'], dict(how='stated dimension:max_piece_length: ' + stated['rule'],
                                     max_piece_length_mm=stated['max_piece_length_mm'], basis='stated')
    if stated.get('status') == 'fail':
        return None, dict(how='a stated-length piece does not fit: ' + stated.get('rule', ''))
    X, Y, Z = env['envelope_mm']
    box = dict(env['part_mm'])
    key = max(box, key=box.get)
    L = box[key]
    maxp, how = derived_max_piece(box, key, X, Y, Z)
    if maxp is None:
        return None, dict(how='cross-section does not fit at any length: ' + how)
    n = int(math.ceil(L / maxp - 1e-12))
    each = L / n
    fit = _fits(dict(box, **{key: each}), X, Y, Z, key)
    if fit is None:
        return None, dict(how='derived pieces of %g mm do not fit (unexpected)' % each)
    return n, dict(how='derived max piece length %.3f mm (%s); ceil(%g / %.3f) = %d equal pieces of %.3f mm'
                   % (maxp, how, L, maxp, n, each), max_piece_length_mm=round(maxp, 3), basis='derived',
                   piece_mm=round(each, 3), piece_fits=fit['orientation'] + ' ' + fit['how'])


# ---- the analysis ----------------------------------------------------------------------------------------------

def _bed_area(res):
    e = (res.get('checks') or {}).get('envelope') or {}
    m = e.get('envelope_mm')
    return (m[0] * m[1]) if m else 0.0


def _evaluate(manager, access, variant, material, wall_nozzle_multiple, orientation_mode='combined'):
    cap = _g(access, 'capability_ref', '')
    res = part_feasibility(manager, variant=variant, material=material, capability=cap,
                           wall_nozzle_multiple=wall_nozzle_multiple, orientation_mode=orientation_mode)
    out = dict(capability=cap, access=_g(access, 'name', ''), access_kind=_g(access, 'access_kind', ''),
               state=_g(access, 'state', ''), venue=_g(access, 'venue_ref', ''))
    if not res.get('ok'):
        out.update(status='gap', pieces=None, reason=res.get('error', 'refused'), grade='invalid')
        return out, res
    hard = [k for k in ('material', 'min_wall', 'print_rules') if (res['checks'].get(k) or {}).get('status') == 'fail']
    n, how = pieces_from(res)
    out.update(pieces=n, pieces_how=how['how'], grade=res['grade'], gaps=res['gaps'], uncited=res['uncited'],
               part_feasibility_verdict=res['verdict'], bed_area_mm2=_bed_area(res),
               orientation_mode=(res.get('mode') or {}).get('value', ''))
    if how.get('basis'):
        out['max_piece_length_basis'] = how['basis']
    if how.get('orientation'):
        out.update(orientation=how['orientation'], material_condition=how['material_condition'])
    notes = [x for x in res.get('not_evaluated') or [] if x.startswith('print rules')] + list(res.get('warnings') or [])
    if notes:
        out['print_rule_notes'] = notes
    if hard:
        out.update(status='excluded', reason='; '.join(r for r in res['refusals'] if 'envelope' not in r) or
                   ', '.join(hard))
    elif n is None and how.get('print_rules') == 'not-evaluated':
        out.update(status='undetermined', reason=how['how'])
    elif n is None:
        out.update(status='cannot-make', reason=how['how'])
    else:
        out['status'] = 'candidate'
        geometry = 'feasible' if n == 1 else 'feasible-in-%d-pieces' % n
        out['geometry'] = geometry
        out['verdict'] = 'undetermined' if res['gaps'] else geometry
    return out, res


def _rank(c, policy):
    owned = 0 if c['access_kind'] == 'owned' else 1
    base = (c['pieces'], len(c['needs']))
    tail = (-c.get('bed_area_mm2', 0.0), c['capability'])
    return ((owned,) + base + tail) if policy == 'owned-first' else (base + (owned,) + tail)


def _apply_site(c, sp, entry):
    """fold one venue's verdict (site_policy's dict) into a capability entry; returns the (possibly later) scenario"""
    sp = sp or {}
    if sp.get('site'):
        c['site'] = sp['site']
    if sp.get('conditions'):
        c['site_conditions'] = list(sp['conditions'])
    extra = [n for n in sp.get('extra_needs') or [] if n not in c['needs']]
    if extra:
        c['needs'] = c['needs'] + extra
        if entry == 'now':
            entry = 'after-sign-offs'
            c['scenario'] = entry
    if sp.get('gaps'):
        c['gaps'] = list(c.get('gaps') or []) + ['site: ' + g for g in sp['gaps']]
        if c.get('status') == 'candidate':
            c['verdict'] = 'undetermined'
    if sp.get('exclude_reason') and c.get('status') == 'candidate':
        c.update(status='excluded', reason='site policy: ' + sp['exclude_reason'])
    return entry


def part_feasibility_for_profile(manager, variant='', profile='', material='', process='', wall_nozzle_multiple=2.0,
                                 orientation_mode='combined', site_policy=None, **_):
    """mech-part-feasibility-for-profile: per scenario, the fewest pieces this profile can make the part in, and how.

    site_policy (optional, a callable; not an AnalysisCall input): a venue's own rules, applied per capability. Called
    as site_policy(manager, candidate, access, material, process, held, profile) and returning a dict with any of
    exclude_reason (the site forbids it: the capability is excluded, named), extra_needs (sign-offs the site requires
    beyond the ToolAccess row: they join `needs`, and a `now` entry moves to `after-sign-offs`), gaps (the site's
    rule cannot be judged: the candidate stays, undetermined), conditions (supervision, PPE), site (its name). The
    worksites module supplies it (worksite-part-feasibility); mech imports nothing from it."""
    variant, profile, material, process = (str(x or '').strip() for x in (variant, profile, material, process))
    caps = {_g(c, 'name'): c for c in _rows(manager, CAP)}
    if not caps:
        return dict(ok=False, status='refused', knob='ManufacturingCapability rows',
                    error='No ManufacturingCapability rows are loaded, so no tool can be judged. mech seeds none: '
                          'load a module that seeds capabilities (e.g. voron, shopprofiles) or add rows.')
    profiles = {_g(p, 'name'): p for p in _rows(manager, PROF)}
    if not profile or profile not in profiles:
        return dict(ok=False, status='refused' if not profile else 404, knob='profile',
                    error=('name an AccessProfile' if not profile else 'no AccessProfile named %r' % profile) +
                          ' (mech seeds none; a sample-profile module such as shopprofiles does)',
                    suggestion=dict(knob='profile', evidence=difflib.get_close_matches(profile, list(profiles), n=5,
                                                                                         cutoff=0.3)
                                    if profile else sorted(profiles)[:20]))
    prow = profiles[profile]
    held = _list(_g(prow, 'held_signoffs_json', '[]'))
    policy = _g(prow, 'route_policy', '') or 'makerspace-first'
    if policy not in ROUTE_POLICIES:
        return dict(ok=False, status='refused', knob='AccessProfile.route_policy',
                    error='route_policy %r is not one of %s' % (policy, ', '.join(ROUTE_POLICIES)))
    accesses = sorted((a for a in _rows(manager, ACC) if _g(a, 'profile_ref') == profile), key=lambda a: _g(a, 'name'))
    if not accesses:
        return dict(ok=False, status='refused', knob='ToolAccess rows',
                    error='AccessProfile %r has no ToolAccess rows: it can reach no tool' % profile)

    if not any(_g(v, 'name') == variant for v in _rows(manager, 'MechPartVariant')):
        names = [_g(v, 'name') for v in _rows(manager, 'MechPartVariant')]
        return dict(ok=False, status=404, knob='variant', error='no MechPartVariant named %r' % variant,
                    suggestion=dict(knob='variant', evidence=difflib.get_close_matches(variant, names, n=5, cutoff=0.3)))
    evaluated, gaps, tool_gap = [], [], []
    for a in accesses:
        cap = _g(a, 'capability_ref', '')
        if cap not in caps:
            gaps.append('ToolAccess %s names capability %r, which is not loaded' % (_g(a, 'name'), cap))
            continue
        if process and _g(caps[cap], 'process', '') != process:
            continue
        entry, needs = admission(a, held)
        c, res = _evaluate(manager, a, variant, material, wall_nozzle_multiple, orientation_mode or 'combined')
        if not res.get('ok') and res.get('knob') == 'orientation_mode':
            return dict(res, ok=False)
        c.update(scenario=entry, needs=needs)
        if site_policy is not None:
            entry = _apply_site(c, site_policy(manager, c, a, material, _g(caps[cap], 'process', ''), held, profile),
                                entry)
        if entry is None:
            tool_gap.append(c)
        else:
            evaluated.append(c)

    scenarios = []
    for s in SCENARIOS:
        admitted = [c for c in evaluated if scenario_index(c['scenario']) <= scenario_index(s)]
        cands = [c for c in admitted if c['status'] == 'candidate']
        best = min(cands, key=lambda c: _rank(c, policy)) if cands else None
        entry = dict(scenario=s, admitted=[c['capability'] for c in admitted],
                     newly_admitted=[c['capability'] for c in admitted if c['scenario'] == s],
                     excluded=[dict(capability=c['capability'], status=c['status'], reason=c.get('reason', ''))
                               for c in admitted if c['status'] != 'candidate'])
        if best is None:
            entry.update(answer='no tool in this scenario can make the part', best=None)
        else:
            entry['best'] = dict((k, best.get(k)) for k in (
                'capability', 'access_kind', 'state', 'venue', 'pieces', 'pieces_how', 'geometry', 'verdict', 'grade',
                'needs', 'gaps', 'uncited', 'max_piece_length_basis', 'orientation', 'material_condition', 'site',
                'site_conditions') if k in best or k not in ('site', 'site_conditions'))
            entry['answer'] = '%s on %s%s' % (best['geometry'], best['capability'],
                                              (' after: ' + '; '.join(best['needs'])) if best['needs'] else '')
        scenarios.append(entry)
    unlocks = sorted({n for c in evaluated for n in c['needs']})
    return dict(ok=True, variant=variant, profile=profile, material=material, route_policy=policy,
                held_signoffs=held, scenarios=scenarios, by_scenario={e['scenario']: e for e in scenarios},
                capabilities=evaluated, tool_gap=tool_gap, unlocks=unlocks, gaps=gaps,
                summary='; '.join('%s: %s' % (e['scenario'], e['answer']) for e in scenarios))
