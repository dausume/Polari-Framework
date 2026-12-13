"""
@module mech_axis_specs.custom.member_check

mas-2b: tension members (belts, ropes, cords) of the lift routes.

No open source gives the tension members inside a timing belt (cord material, count, size) or a rope's strength, so
capacity comes only from our own tests (D-mas-20):
- allowable working tension = min(lowest of >= 3 break samples / BREAK_SF, the creep load if it was held >= 168 h
  with no break and the last day's elongation <= 10 % of the total);
- no measured test -> unknown, and a planned MechTensionTest row says what to test: break >= BREAK_SF x the
  highest working tension found so far, creep at 1.25 x it for 168 h.

Strand tension of a route member = (unit mass x (g sin(incline) + a)) / falls, the falls being the strands that share
the load (2 for a belt over a moving pulley, 4 for a 4-fall tackle). A counterweight cord carries the counterweight x
(g + a). Catch loads go to the lock, not the member (D-mas-13: the lock holds before the drive unloads).
"""
import json

from mech_axis_specs.custom.axis_derive import G, _all, _find, _g, _num, _rng, persist, put
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.objects.axis._shared import PROV, WEEK_H, loads, slug

BREAK_SF = 5.0
CREEP_FACTOR = 1.25
MIN_SAMPLES = 3


def strand_tensions(manager, spec, route, unit_mass_kg=None, counterweight_kg=None):
    """[(role, kind, ref, tension_N)] for one spec-like object and route; [] when the route names no member"""
    drv = loads(_g(route, 'drive_json'), {}) or {}
    tx = drv.get('transmission') or {}
    mem = tx.get('member') or {}
    if not mem:
        return []
    import math
    s_in = math.sin(math.radians(_num(_g(spec, 'incline_deg'), 90.0)))
    a = _num(_g(spec, 'accel_max_m_s2'), 0.0) or 0.0
    if unit_mass_kg is None:
        _lo, unit_mass_kg = _rng(_g(spec, 'mass_kg_json'), 'moving mass', [], zero_ok=False)
    falls = _num(mem.get('falls'), _num(tx.get('mechanical_advantage'), 1.0))
    out = [('lift', mem.get('kind', 'belt'), mem.get('ref', ''),
            eq('eq-mech-strand-tension', manager, m=unit_mass_kg, g=G * s_in, a=a, n=falls))]
    cw = tx.get('counterweight_member')
    if cw and counterweight_kg:
        out.append(('counterweight', cw.get('kind', 'rope'), cw.get('ref', ''),
                    eq('eq-mech-strand-tension', manager, m=counterweight_kg, g=G * s_in, a=a,
                       n=_num(cw.get('falls'), 1.0))))
    return out


def _test_of(manager, kind, ref):
    for t in _all(manager, 'MechTensionTest'):
        if _g(t, 'member_kind') == kind and _g(t, 'member_ref') == ref:
            return t
    return None


def capacity(manager, kind, ref):
    """(status, allowable_N or None, why) from our own test row (D-mas-20)"""
    t = _test_of(manager, kind, ref)
    if t is None or _g(t, 'status') != 'measured':
        return 'unknown', None, 'no measured test for %s %s (no open tension-member data): test it' % (kind, ref)
    samples = [float(x) for x in (loads(_g(t, 'samples_json'), []) or []) if _num(x)]
    if len(samples) < MIN_SAMPLES:
        return 'unknown', None, '%d break samples, %d needed' % (len(samples), MIN_SAMPLES)
    allow = min(samples) / BREAK_SF
    why = 'lowest break %.1f N / %g' % (min(samples), BREAK_SF)
    hours, cl = _num(_g(t, 'creep_hours'), -1.0), _num(_g(t, 'creep_load_N'), -1.0)
    passed = str(_g(t, 'creep_passed')).lower() in ('true', '1', 'yes', 'passed')
    curve = loads(_g(t, 'creep_elongation_json'), []) or []
    if hours >= WEEK_H and passed and cl > 0 and len(curve) >= 2:
        last = [e for h, e in curve if h >= hours - 24]
        tot = curve[-1][1]
        if tot > 0 and last and (last[-1] - last[0]) <= 0.1 * tot:
            if cl < allow:
                allow, why = cl, 'creep load %.1f N held %g h (below the break limit)' % (cl, hours)
            return 'proven', allow, why
        return 'unknown', None, 'creep still running away in the last day: not a week-proof load'
    return 'unknown', None, 'break measured (%s) but no passed 168 h creep test' % why


def check_members(manager, tensions):
    """per member: needed, allowable, status ('proven' or 'fails' or 'unknown')"""
    out = []
    for role, kind, ref, t in tensions:
        st, allow, why = capacity(manager, kind, ref)
        if st == 'proven' and allow < t:
            st, why = 'fails', '%s: allowable %.1f N < working %.1f N' % (why, allow, t)
        out.append(dict(role=role, kind=kind, ref=ref, tension_N=round(t, 3),
                        allowable_N=None if allow is None else round(allow, 3), status=st, why=why))
    return out


def plan_test(manager, kind, ref, tension, use, written=None):
    """write or raise the planned test row's targets; measured rows keep their data, targets only ever grow"""
    t = _test_of(manager, kind, ref)
    tb, tc = round(BREAK_SF * tension, 1), round(CREEP_FACTOR * tension, 1)
    uses = sorted(set((loads(_g(t, 'uses_json'), []) or []) + [use])) if t is not None else [use]
    row = dict(name='mas-tension-%s-%s' % (kind, slug(ref)),
               display_name='%s %s: break and one-week creep' % (kind, ref), member_kind=kind, member_ref=ref,
               target_break_N=max(tb, _num(_g(t, 'target_break_N'), -1.0) if t is not None else -1.0),
               target_creep_N=max(tc, _num(_g(t, 'target_creep_N'), -1.0) if t is not None else -1.0),
               uses_json=json.dumps(uses),
               method_json=json.dumps(dict(
                   break_test='>= %d samples, %s, pulled to break between clamps or around pulleys of the working '
                              'diameter (the weaker of the two)' % (MIN_SAMPLES, kind),
                   creep_test='hold %g x the working tension for %g h at the working temperature; log elongation '
                              'at least daily' % (CREEP_FACTOR, WEEK_H),
                   pass_=['no break', 'last day elongation <= 10 % of the total'],
                   rule='D-mas-20: allowable = min(lowest break / %g, held creep load)' % BREAK_SF)),
               provenance_id='mas-2b')
    if t is None:
        row['status'] = 'planned'
    put(manager, 'MechTensionTest', row, written if written is not None else [])
    return row


def route_members(manager, sp, rt, u=1):
    """(member results, unit mass) for one spec object and route object at u units"""
    from mech_axis_specs.custom.drive_size import SHARE
    lo, hi = _rng(_g(sp, 'mass_kg_json'), 'moving mass', [], zero_ok=False)
    mu = hi * SHARE.get(u, 1.35) / u
    drv = loads(_g(rt, 'drive_json'), {}) or {}
    cw = (lo / u + mu) / 2.0 if drv.get('counterweight') else None
    return check_members(manager, strand_tensions(manager, sp, rt, mu, cw)), mu


def member_check(manager, spec='', route='', units='', **_):
    sp = _find(manager, 'MechMotionSpec', spec)
    rt = _find(manager, 'MechLiftRoute', route)
    if sp is None or rt is None:
        return dict(ok=False, status=404, knob='spec' if sp is None else 'route',
                    error='no MechMotionSpec %r / MechLiftRoute %r' % (spec, route))
    u = int(_num(units, 1) or 1)
    res, mu = route_members(manager, sp, rt, u)
    if not res:
        return dict(ok=True, spec=spec, route=route, members=[], status='derived-ok',
                    note='this route has no tension member (screw or lever)')
    written = []
    for r in res:
        if r['status'] != 'proven':
            plan_test(manager, r['kind'], r['ref'], r['tension_N'], '%s / %s x%d' % (spec, route, u), written)
    persist(manager, 'mas-member-check %s %s' % (spec, route))
    worst = 'fails' if any(r['status'] == 'fails' for r in res) else (
        'unknown' if any(r['status'] == 'unknown' for r in res) else 'proven')
    return dict(ok=True, spec=spec, route=route, units=u, unit_mass_kg=round(mu, 3), members=res, status=worst,
                tests_written=[w for w in written])
