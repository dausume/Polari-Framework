"""
@module mech_axis_specs.custom.axis_match

mas-match: each MechConceptElement of a concept against the open candidate rows, one MechCandidateMatch per pair.

Candidates are only open rows (D-mbl-6): MechBeltReference (belt strips and open tooth profiles, pulleys, idlers,
flanged-bearing idlers) and MechRailReference (profile rail carriages, LM bushings). A capacity check passes only on
our own math over open values; anything with no open capacity value is 'unknown' and gets a proof test, never a
catalogue number. Status order: fails < unknown < derived-ok < proven; a match takes the worst of its checks.

What is checked now (mas-1):
- idler bearings with an open C / C0: static margin C0 / R against the concept's safety factor, and basic life
  L10 = (C / R)^3 million revolutions against the revolutions the idler turns over the spec's life;
- pulleys: torque, speed and the load per tooth in mesh are derived (capacity unknown: tooth shear, the bore fixing);
- belts: the tight-side tension and the tooth load are derived (capacity unknown: no open tension-member data);
- guides: the block load and moments are derived (capacity unknown: no open load rating, and no ball size in the
  open rows to derive one from).
"""
import json
import math

from mech_axis_specs.custom.axis_derive import _all, _find, _g, _num, derive, persist, put
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.objects.axis._shared import PROV, STATUSES, WEEK_H, loads, slug, worst

BELT_FAMILIES = ('belt-strip', 'curvilinear-g', 'curvilinear-h', 'trapezoidal-metric')


def _live(manager, cls):
    return [r for r in _all(manager, cls) if _g(r, 'family') != 'removed']


def _d(row):
    return loads(_g(row, 'data_json'), {}) or {}


def _pitch_of(manager, belt_key):
    """pitch (mm) of a belt strip named in a NopSCADlib pulley row (its `belt` field, e.g. GT2x6)"""
    for r in _live(manager, 'MechBeltReference'):
        if _g(r, 'family') == 'belt-strip' and str(_g(r, 'ident')) == str(belt_key):
            return _num(_d(r).get('pitch_mm'))
    return None


def _proof(role, env, sf):
    hours = max(_num(env.get('life_h'), WEEK_H), WEEK_H)
    endurance = dict(duration_h=hours, continuous=True,
                     load='the spec at its worst corner: max mass, peak acceleration both ways, max process force',
                     strokes=env.get('strokes'), travel_km=env.get('travel_km'))
    if role == 'belt':
        return dict(static=dict(what='hold %g x the tight-side tension on a clamped length over the drive pulley '
                                     'for 10 min' % sf, load_N=round(sf * env['tight_side_N'], 3),
                                pass_=['no tooth jump', 'no tension-member break'], record=['elongation']),
                    endurance=dict(endurance, pass_=['no tooth skip (position checked every 1000 strokes)',
                                                     'no tooth or cord damage'],
                                   record=['pretension decay', 'stretch']))
    if role == 'drive-pulley':
        return dict(static=dict(what='apply %g x the peak torque through the bore fixing for 10 min' % sf,
                                pass_=['no slip on the shaft', 'no tooth damage']),
                    endurance=dict(endurance, pass_=['no slip', 'no tooth wear that skips the belt'],
                                   record=['grub screw torque after the run']))
    if role == 'idler':
        return dict(static=dict(what='hold %g x the hub load for 10 min' % sf,
                                load_N=round(sf * env['hub_load_N'], 3), pass_=['no permanent set, turns freely']),
                    endurance=dict(endurance, pass_=['turns freely, no roughness'],
                                   record=['bearing temperature', 'noise']))
    return dict(static=dict(what='hold %g x the block load and moments for 10 min' % sf,
                            load_N=round(sf * env['block_load_N'], 3), pass_=['no permanent set, runs smoothly']),
                endurance=dict(endurance, pass_=['no play growth', 'no rough spots'],
                               record=['friction force drift', 'play']))


def _belt(manager, env):
    out = []
    for r in _live(manager, 'MechBeltReference'):
        fam = _g(r, 'family')
        if fam not in BELT_FAMILIES:
            continue
        d = _d(r)
        geo = dict(profile=d.get('profile') or _g(r, 'ident'), pitch_mm=_num(d.get('pitch_mm')),
                   width_mm=_num(d.get('width_mm')), kind='belt strip' if fam == 'belt-strip'
                   else 'open tooth profile, width to be sized')
        from mech_axis_specs.custom.member_check import check_members
        mc = check_members(manager, [('belt', 'belt', str(_g(r, 'ident')), env['tight_side_N'])])[0]
        caps = [dict(check='tight-side tension', needed_N=env['tight_side_N'], capacity_N=mc['allowable_N'],
                     status=mc['status'], why=mc['why'] + ' (D-mas-20)'),
                dict(check='tooth shear', needed_N=env['peak_drive_force_N'], capacity_N=None, status='unknown',
                     why='load per tooth depends on the pulley (see the drive-pulley matches); no open tooth '
                         'shear strength')]
        out.append((r, geo, caps, ['minimum bend diameter of this belt not held from an open source']))
    return out


def _pulley(manager, env, families=('pulley',)):
    out = []
    for r in _live(manager, 'MechBeltReference'):
        if _g(r, 'family') not in families:
            continue
        d = _d(r)
        z = int(_num(d.get('teeth'), 0) or 0)
        p = _pitch_of(manager, d.get('belt'))
        geo = dict(teeth=z, belt=d.get('belt'), pitch_mm=p, bore_mm=_num(d.get('bore')), od_mm=_num(d.get('od')))
        caps, gaps = [], []
        if z >= 3 and p:
            pd = z * p / math.pi / 1000.0
            tim = z * env['wrap_deg'] / 360.0
            geo.update(pitch_diameter_mm=round(pd * 1000, 3), teeth_in_mesh=round(tim, 2))
            caps.append(dict(check='peak torque', needed_Nm=round(eq('eq-mech-pulley-torque', manager,
                                                                     F=env['peak_drive_force_N'], D=pd), 4),
                             capacity_Nm=None, status='unknown',
                             why='bore fixing (grub screw / key) hold torque not modelled yet'))
            caps.append(dict(check='load per tooth in mesh', needed_N=round(env['peak_drive_force_N'] / tim, 3),
                             capacity_N=None, status='unknown', why='no open tooth shear strength'))
            if env.get('speed_max_m_s'):
                geo['max_rpm'] = round(60 * eq('eq-mech-pulley-speed', manager, v=env['speed_max_m_s'], D=pd), 1)
        else:
            caps.append(dict(check='geometry', status='unknown', why='teeth or belt pitch not held'))
        caps.append(dict(check='hub load', needed_N=env['hub_load_N'], capacity_N=None, status='unknown',
                         why='shaft and bearing support are outside this element'))
        gaps.append('minimum pulley teeth not held from an open source')
        out.append((r, geo, caps, gaps))
    return out


def _idler(manager, env, sf):
    out = _pulley(manager, dict(env, peak_drive_force_N=0.0), families=('idler',))
    out = [(r, geo, [c for c in caps if c['check'] in ('hub load', 'geometry')] +
            [dict(check='idler bearing', status='unknown', why='the open row does not name its bearing')], gaps)
           for r, geo, caps, gaps in out]
    for r in _live(manager, 'MechBeltReference'):
        if _g(r, 'family') != 'flanged_bearing_idler':
            continue
        d = _d(r)
        D = _num(d.get('D_mm'))
        C, C0 = _num(d.get('C_kN')), _num(d.get('C0_kN'))
        geo = dict(bearing=d.get('bearing'), outer_d_mm=D, bore_mm=_num(d.get('d_mm')), width_mm=_num(d.get('B_mm')),
                   flange_d_mm=_num(d.get('flange_d_mm')), runs_on='the bearing outer ring (smooth idler)')
        R = env['hub_load_N']
        caps = []
        if C0 is None or C is None:
            caps.append(dict(check='bearing ratings', status='unknown', why='no open C / C0 for %s' % d.get('bearing')))
        else:
            margin = C0 * 1000 / R if R > 0 else None
            caps.append(dict(check='static: C0 / hub load >= %g' % sf, needed_N=R, capacity_N=C0 * 1000,
                             margin=None if margin is None else round(margin, 3),
                             status='derived-ok' if margin is None or margin >= sf else 'fails',
                             basis='C0 from the open row (%s)' % _g(r, 'source')))
            km = env.get('travel_km')
            if km is None or not D:
                caps.append(dict(check='basic life', status='unknown', why='strokes per minute not given'))
            else:
                revs = km * 1e6 / (math.pi * D) / 1e6           # million revolutions over the life
                l10 = eq('eq-mech-bearing-basic-life', manager, C=C * 1000, P=R) if R > 0 else float('inf')
                caps.append(dict(check='basic life L10 >= revolutions over the life', needed_Mrev=round(revs, 3),
                                 L10_Mrev=round(l10, 3) if math.isfinite(l10) else None,
                                 margin=round(l10 / revs, 3) if revs and math.isfinite(l10) else None,
                                 status='derived-ok' if l10 >= revs else 'fails',
                                 basis='eq-mech-bearing-basic-life (Wikipedia, CC BY-SA); one bearing carries the '
                                       'whole hub load'))
        out.append((r, geo, caps, ['minimum bend diameter of the belt around %s mm not held' % D]))
    return out


def _guide(manager, env):
    out = []
    kind = env.get('guide_kind')
    fam = 'carriage' if kind == 'mech-guide:profile-rail' else 'linear-bushing'
    for r in _live(manager, 'MechRailReference'):
        if _g(r, 'family') != fam:
            continue
        d = _d(r)
        geo = dict(ident=_g(r, 'ident'), rail=d.get('rail'), bore_mm=_num(d.get('bore_mm')),
                   length_mm=_num(d.get('L') or d.get('len_mm')))
        caps = [dict(check='block load', needed_N=env['block_load_N'], capacity_N=None, status='unknown',
                     why='no open load rating; ball size is not in the open rows either (mas-2: our own rating '
                         'from contact mechanics on our own geometry)')]
        if env.get('yaw_side_load_per_block_N'):
            caps.append(dict(check='side load per block (yaw couple)', needed_N=env['yaw_side_load_per_block_N'],
                             capacity_N=None, status='unknown', why='no open load rating'))
        if any(env.get(k) for k in ('pitch_moment_per_block_Nm', 'roll_moment_per_block_Nm',
                                    'yaw_moment_per_block_Nm')):
            caps.append(dict(check='moment per block', needed_Nm=dict(pitch=env.get('pitch_moment_per_block_Nm'),
                                                                     roll=env.get('roll_moment_per_block_Nm'),
                                                                     yaw=env.get('yaw_moment_per_block_Nm')),
                             status='unknown', why='no open moment rating'))
        out.append((r, geo, caps, []))
    return out


def match(manager, concept='', **_):
    con = _find(manager, 'MechAxisConcept', concept)
    if con is None:
        return dict(ok=False, status=404, knob='concept', error='no MechAxisConcept %r' % concept)
    d = derive(manager, concept=concept)
    if not d.get('ok'):
        return d
    sf = _num(_g(con, 'static_safety_factor'), 2.0) or 2.0
    written = list(d['written'])
    summary = {}
    for el in d['elements']:
        role, env = el['role'], el['envelope']
        if role == 'belt':
            cands = _belt(manager, env)
        elif role == 'drive-pulley':
            cands = _pulley(manager, env)
        elif role == 'idler':
            cands = _idler(manager, env, sf)
        else:
            cands = _guide(manager, env)
        rows = []
        for i, (r, geo, caps, gaps) in enumerate(cands):
            status = worst([c['status'] for c in caps])
            name = 'mas-m-%s-%s-%s' % (slug(concept), role, slug(_g(r, 'name')))
            cls = 'MechBeltReference' if role != 'guide' else 'MechRailReference'
            put(manager, 'MechCandidateMatch', dict(
                name=name, concept_ref=concept, element_ref=el['element'], role=role, candidate_class=cls,
                candidate_ref=_g(r, 'name'), status=status, geometry_json=json.dumps(geo, sort_keys=True),
                capacity_json=json.dumps(caps, sort_keys=True), gaps_json=json.dumps(gaps),
                proof_test_json=json.dumps(_proof(role, env, sf), sort_keys=True), order=i, provenance_id=PROV,
                notes=''), written)
            rows.append(dict(match=name, candidate=_g(r, 'name'), status=status))
        counts = {s: sum(1 for x in rows if x['status'] == s) for s in STATUSES}
        best = max((x['status'] for x in rows), key=STATUSES.index, default='unknown')
        summary[role] = dict(candidates=len(rows), counts=counts, best_status=best,
                             best=[x['candidate'] for x in rows if x['status'] == best][:5])
    overall = worst([s['best_status'] for s in summary.values()]) if summary else 'unknown'
    derived = dict(summary=summary, overall=overall, gaps=d['gaps'],
                   meaning='overall = the worst over the elements of each element\'s best candidate')
    if isinstance(con, dict):
        con.update(status='matched: %s' % overall, derived_json=json.dumps(derived, sort_keys=True))
    else:
        con.status = 'matched: %s' % overall
        con.derived_json = json.dumps(derived, sort_keys=True)
    persist(manager, 'mas-match %s' % concept)
    return dict(ok=True, concept=concept, overall=overall, summary=summary, gaps=d['gaps'],
                elements={e['role']: e['envelope'] for e in d['elements']}, written=len(written))
