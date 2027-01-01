"""
@module mech_pulleys.mech_pulleys_selftest

Arc mpl (mpl-1): arm rows and pose samples, the taut cord path against closed forms, and a cord drive laid out and
checked at every pose.
Run: PYTHONPATH=.:modules:polariApiServer python3 modules/mech_pulleys/mech_pulleys_selftest.py
"""
import importlib
import json
import math
import sys
import types

import numpy as np

CHECKS = []


def check(name, ok, extra=''):
    CHECKS.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + str(extra)) if extra and not ok else ''), flush=True)


from mech_pulleys.custom import arm_samples as A, cord_path as C, pulley_system as PS  # noqa: E402
from mech_pulleys import mech_pulleys_seed as S  # noqa: E402

near = lambda a, b, tol=1e-6: abs(a - b) <= tol  # noqa: E731

bad = []
for n, c, rows in S.MECH_PULLEYS_SEED_PAIRS:
    for r in rows:
        o = c(**{k: v for k, v in r.items() if not k.startswith('_')})
        bad += [(n, r['name'], k) for k in r if not k.startswith('_') and getattr(o, k) != r[k]]
check('every seed row constructs', not bad and {'MechArmDefinition', 'MechArmSampling', 'MechPulleyRouting',
                                               'AnalysisDefinition'} <= {n for n, _c, _r in S.MECH_PULLEYS_SEED_PAIRS}, bad)
man = json.load(open('modules/mech_pulleys/polari-app.json'))
reg = json.load(open('modules/polari-modules.json'))['modules']
check('manifest and module register list it', set(man['classes']) == {c.__name__ for c in importlib.import_module(
    'mech_pulleys.mech_pulleys_basis').MECH_PULLEYS_CLASSES} and reg['mech_pulleys']['path'] == 'modules/mech_pulleys')
check('the analysis callables resolve', all(callable(A.call(a[1])) for a in S._A))

# ---- arm samples
one = dict(name='t', joints_json=json.dumps([dict(name='j', parent='a', child='b', origin_m=[0, 0, 0], rpy_rad=[0, 0, 0],
                                                  axis=[0, 1, 0], lower_rad=-1.0, upper_rad=1.0, effort_nm=10,
                                                  velocity_rad_s=1)]),
           links_json=json.dumps([dict(name='a', mass_kg=0, com_m=[0, 0, 0]), dict(name='b', mass_kg=2.0, com_m=[0.3, 0, 0])]),
           tip_json=json.dumps({'link': 'b', 'at_m': [0.5, 0, 0]}), gravity_json=json.dumps({'down': [0, 0, -1], 'g': 9.80665}),
           payload_json='{}')
joints, links = A.chain(one)
t0 = A.gravity_torques(joints, links, [0.0], np.array([0, 0, -1.0]), 9.80665, 0.0, A._j(one['tip_json']))[0]
t1 = A.gravity_torques(joints, links, [0.5], np.array([0, 0, -1.0]), 9.80665, 1.0, A._j(one['tip_json']))[0]
check('one link: weight torque = m g x arm, and with a load at the tip, at an angle',
      near(abs(t0), 2 * 9.80665 * 0.3) and near(abs(t1), (2 * 0.3 + 1 * 0.5) * 9.80665 * math.cos(0.5)), (t0, t1))
r = A.arm_samples(None)
check('OpenArm: 512 inside poses + 128 corners, every joint inside its stated effort with no load',
      r['ok'] and r['n_poses'] == 640 and all(j['share_of_effort'] < 1 for j in r['joints']), r.get('refusal'))
check('the sampling is deterministic', [j['worst_abs_nm'] for j in A.arm_samples(None)['joints']]
      == [j['worst_abs_nm'] for j in r['joints']])
check('an unknown arm or sampling is refused', not A.arm_samples(None, arm='nope')['ok']
      and not A.arm_samples(None, sampling='nope')['ok'])

# ---- taut path against closed forms
rr = 0.02
P = [dict(c=[0, 0, 0], axis=[0, 0, 1], r=rr, sense=1, fixed=math.pi), dict(c=[0.2, 0, 0], axis=[0, 0, 1], r=rr, sense=1, fixed=0.0)]
s = C.solve(C.ready(P))
check('two equal pulleys, open side: the span is the centre distance', s['ok'] and near(s['spans_m'][0], 0.2))
s2 = C.solve(C.ready([P[0], dict(P[1], fixed=0.5)]))
check('turning the end pulley by an angle takes radius x angle of cord', near(s2['length_m'] - s['length_m'], rr * 0.5))
s6 = C.solve(C.ready([P[0], dict(P[1], sense=-1)]))
check('crossed pair: span = sqrt(d^2 - (2 r)^2)', s6['ok'] and near(s6['spans_m'][0], math.sqrt(0.2 ** 2 - (2 * rr) ** 2)))
s3 = C.solve(C.ready([P[0], dict(c=[0.1, -0.03, 0], axis=[0, 0, 1], r=0.01, sense=-1), P[1]]))
s4 = C.solve(C.ready([P[0], dict(c=[0.1, 0.2, 0], axis=[0, 0, 1], r=0.01, sense=-1), P[1]]))
check('an idler the straight cord misses is reported as left; one pressed in holds a wrap',
      s3['pulleys'][1]['left'] and not s4['pulleys'][1]['left'] and s4['pulleys'][1]['wrap_rad'] > 1)
s5 = C.solve(C.ready([P[0], dict(c=[0.1, 0.2, 0.01], axis=[0, 0, 1], r=0.01, sense=-1), P[1]]))
check('an idler out of plane gives a fleet angle', s5['pulleys'][1]['fleet_rad'] > 0.01 and s4['pulleys'][1]['fleet_rad'] < 1e-9)
g = C.solve(C.ready([dict(c=[0, 0, 0], axis=[0, 0, 1], r=0.0, fixed=0.0), dict(c=[0.1, 0, 0], axis=[0, 0, 1], r=0.03, sense=1, fixed=0.0)]))
check('an eyelet to a pulley: the tangent from a point, length sqrt(d^2 - r^2)', g['ok'] and near(g['spans_m'][0], math.sqrt(0.01 - 0.0009)))

# ---- a cord drive laid out and checked
few = json.dumps({'count': 24, 'corners': True})
arm = A.row(None, 'MechArmDefinition', 'mecharm-openarm-v2')
K = {k: v['default'] for k, v in A._j(S.SEED_ROUTINGS[0]['parameters_json']).items()}
lay, why = PS.route_full_turn(arm, 'joint4', K)
check('joint 4 is reached past a twist, a bend and a twist', why is None and [k['kind'] for k in lay['joints_passed']]
      == ['twist', 'bend', 'twist'] and len(lay['cords']) == 2)
Sm, _ = A.samples(None, 'mecharm-openarm-v2', knobs=A._j(few), payload_kg=1.0)


def system(lay_, joint, lim=None, ten=None):
    R = S.SEED_ROUTINGS[0]
    return dict(driven_joint=joint, cords_json=json.dumps(lay_['cords']), limits_json=lim or R['limits_json'],
                tensioner_json=ten or R['tensioner_json'])


c4 = PS.check(None, system(lay, 'joint4'), Sm)
check('the elbow drive is valid at every pose, its lever is the joint pulley radius',
      c4['ok'] and c4['status'] == 'valid' and near(c4['lever_mm']['min'], 25.0, 1e-3) and near(c4['lever_mm']['max'], 25.0, 1e-3), c4)
jr = next(j for j in Sm['joints'] if j['name'] == 'joint4')
j2 = next(j for j in Sm['joints'] if j['name'] == 'joint2')
check('the drum follows the driven joint (x 25 / 20) AND the bend the cords pass (x 15 / 20)',
      near(c4['drum']['turns'] * 2 * math.pi, ((jr['upper_rad'] - jr['lower_rad']) * 25
                                               + (j2['upper_rad'] - j2['lower_rad']) * 15) / 20, 2e-3), c4['drum'])
worst = max(abs(t[3]) for t in Sm['torques'])
check('the largest cord tension = pretension + worst weight torque / lever', near(c4['tension_n']['max'], 20 + worst / 0.025, 0.5),
      (c4['tension_n'], worst))
check('the bend it passes is loaded by tension difference x idler radius: 15 / 25 of the elbow torque',
      near(next(x['worst'] for x in c4['load_on_other_joints_nm'] if x['joint'] == 'joint2'), worst * 15 / 25, 0.02))
lay6, _ = PS.route_full_turn(arm, 'joint6', K)
c6 = PS.check(None, system(lay6, 'joint6'), Sm)
check('the wrist bend drive, past two bends and three twists, is valid at every pose', c6['status'] == 'valid', c6.get('not_valid_because'))
tight = PS.check(None, system(lay, 'joint4', ten=json.dumps({'travel_mm': 0.5, 'pretension_n': 20.0})), Sm)
check('a tensioner with too little travel makes poses not valid, with the reason counted',
      tight['status'] == 'not-valid' and 'slack beyond the tensioner travel' in tight['not_valid_because'])
lay0, _ = PS.route_full_turn(arm, 'joint4', dict(K, idler_turns=0))
c0 = PS.check(None, system(lay0, 'joint4'), Sm)
check('without the whole turn the cord leaves an idler at some poses: found, not hidden',
      c0['status'] == 'not-valid' and 'cord leaves an idler' in c0['not_valid_because'], c0.get('not_valid_because'))
check('the first joint, no joint and an unknown knob are refused, with the reason',
      not PS.pulley_route(None, driven_joint='joint1')['ok'] and not PS.pulley_route(None)['ok']
      and not PS.pulley_route(None, driven_joint='joint4', knobs='{"nope": 1}')['ok'])

# ---- twist joints, drives side by side, the size search
check('joints are sorted into twists and bends; joint 7, sitting on joint 6, is a bend',
      [x['kind'] for x in PS.joint_kinds(arm, K)] == ['twist', 'bend', 'twist', 'bend', 'twist', 'bend', 'bend'])
check('each rule refuses the other kind of driven joint, and the default rule follows the joint',
      PS.route_full_turn(arm, 'joint5', K)[0] is None and PS.routing(None, '', arm, 'joint5')[0]['name']
      == 'mpr-quarter-turn-twist' and PS.routing(None, '', arm, 'joint4')[0]['name'] == 'mpr-full-turn')
Rt = A.row(None, 'MechPulleyRouting', 'mpr-quarter-turn-twist')
Kt = {k: v['default'] for k, v in A._j(Rt['parameters_json']).items()}
for jt in ('joint3', 'joint5'):
    layt, whyt = PS.route_quarter_turn_twist(arm, jt, Kt)
    ct = PS.check(None, dict(driven_joint=jt, cords_json=json.dumps(layt['cords']), limits_json=Rt['limits_json'],
                             tensioner_json=Rt['tensioner_json']), Sm)
    red = [p for c in ct['cords'] for p in c['pulleys'] if p['kind'] == 'redirect']
    check('twist %s: valid at every pose, the redirect idlers hold a quarter turn, no fleet angle, lever = pulley radius' % jt,
          ct['status'] == 'valid' and all(near(p['wrap_min_deg'], 90, 0.2) and near(p['wrap_max_deg'], 90, 0.2)
                                          and p['fleet_max_deg'] < 0.01 for p in red)
          and near(ct['lever_mm']['min'], 25.0, 1e-3), (ct.get('not_valid_because'), red))
d = lay['cords'][0]['drum'], lay['cords'][1]['drum']
check('the two drums of a drive stand on one shaft, a cord spacing apart',
      d[0]['one_shaft'] and d[0]['axis'] == d[1]['axis'] and near(float(np.linalg.norm(
          np.cross(np.array(d[0]['center_m']) - np.array(d[1]['center_m']), np.array(d[0]['axis'])))), 0.0, 1e-9)
      and near(float(np.linalg.norm(np.array(d[0]['center_m']) - np.array(d[1]['center_m']))), 0.006, 1e-9))
same, _n = PS.fit([('elbow', lay['cords']), ('wrist', lay6['cords'])])
la, _ = PS.route_full_turn(arm, 'joint4', dict(K, lane_offset_mm=-7.0))
lb, _ = PS.route_full_turn(arm, 'joint6', dict(K, lane_offset_mm=7.0))
apart, n_pairs = PS.fit([('elbow', la['cords']), ('wrist', lb['cords'])])
check('two drives in the same lane clash on the axes they share; 14 mm apart they fit',
      same and any('joint2' in c['a'] and 'joint2' in c['b'] for c in same) and not apart and n_pairs > 10, apart[:3])
cb = PS.check(None, system(lb, 'joint6'), Sm)
Kn = dict(K, lane_offset_mm=5.5, guide_setback_mm=45.0, cord_offset_mm=2.5, pulley_width_mm=4.0)
ln, _ = PS.route_full_turn(arm, 'joint6', Kn)
le, _ = PS.route_full_turn(arm, 'joint4', dict(Kn, lane_offset_mm=-5.5))
cn = PS.check(None, system(ln, 'joint6'), Sm)
check('a lane costs slack: 7 mm off the twist axes the cords go slack together (found, not hidden); narrower '
      'pulleys in 5.5 mm lanes with eyelets 45 mm from the twists stay valid and still fit',
      cb['status'] == 'not-valid' and set(cb['not_valid_because']) == {'slack beyond the tensioner travel'}
      and cn['status'] == 'valid' and not PS.fit([('elbow', le['cords']), ('wrist', ln['cords'])])[0],
      (cb.get('not_valid_because'), cn.get('not_valid_because'), PS.fit([('elbow', le['cords']), ('wrist', ln['cords'])])[0][:2]))
Dm = dict(joints=[dict(name='x%d' % i, lower_rad=j['lower_rad'], upper_rad=j['upper_rad']) for i, j in enumerate(Sm['joints'])],
          poses=Sm['poses'], torques=[[2 * t for t in row_] for row_ in Sm['torques']], payload_kg=1.0, model={'kind': 'made-up'})
ld = A.sample_set_load(None, name='t', set_json=json.dumps(Dm))
check('a set made elsewhere loads by joint order, keeps its origin, and is compared with the static model at its '
      'own poses; another arm\'s limits are refused',
      ld['ok'] and ld['origin'] == 'made-up' and ld['against_static'][3]['sign'] == 'same'
      and near(ld['against_static'][3]['a_worst_nm'], 2 * ld['against_static'][3]['b_worst_nm'], 1e-6)
      and not A.sample_set_load(None, name='t', set_json=json.dumps(dict(Dm, joints=[dict(j, upper_rad=j['upper_rad'] + 0.1)
                                                                                  for j in Dm['joints']])))['ok'])
hand = A.arm_samples(None, arm='mecharm-openarm-v2-with-hand', payload_kg='1')
check('the arm row with the hand: 16.4 and 16.8 N m on the shoulder joints at 1 kg, as the MuJoCo v2 statics give',
      near(hand['joints'][0]['worst_abs_nm'], 16.36, 0.05) and near(hand['joints'][1]['worst_abs_nm'], 16.77, 0.05),
      [j['worst_abs_nm'] for j in hand['joints']])
sr = PS.pulley_search(None, driven_joint='joint4', candidates='{"joint_pulley_radius_mm": [25, 40], "idler_radius_mm": [12]}',
                      joint_peak_nm='27', sampling='mechsample-halton-corners', payload_kg='1',
                      drum_turns_max='1.0')
check('the search tries every combination, ranks the valid ones by load on the passed joints, and drops what turns '
      'the drum too far', sr['ok'] and sr['tried'] == 2 and sr['valid'] == 1 and sr['best']['knobs']['joint_pulley_radius_mm'] == 25
      and near(sr['best']['load_share_on_passed_joints'], 12 / 25, 1e-3)
      and near(sr['best']['tension_at_peak_n'], 20 + 27 / 0.025, 0.5) and sr['not_valid'][0]['inside_drum_turns'] is False, sr)

# ---- the drive bay
from mech_pulleys.custom import drive_bay as B  # noqa: E402
Cc = dict(cord_offset_mm=2.5, pulley_width_mm=4, guide_setback_mm=45, drum_setback_mm=60, drum_radius_mm=20, across_mm=117)
Ub = dict(joint1=dict(name='j1', length_mm=465.0, across_mm=117, mass_kg=10.0),
          joint2_half=dict(name='j2 half', length_mm=311.0, across_mm=117, mass_kg=6.0),
          cords=[dict(Cc, name='elbow', joint='joint4', lane_mm=-5.5, length_mm=255.0, mass_kg=5.0),
                 dict(Cc, name='wrist', joint='joint6', lane_mm=5.5, length_mm=248.0, mass_kg=5.0)])
bay = B.drive_bay(None, units=json.dumps(Ub))
by = {x['name']: x for x in bay['boxes']}
check('the bay: three units on the gantry, two riding; nothing meets; up is against gravity',
      bay['ok'] and bay['status'] == 'clear' and sum(x['rests_on'] == 'gantry' for x in bay['boxes']) == 3
      and bay['frame']['u'][2] > 0.99 and by['j1']['center_mm'][2] > 0, bay.get('clashes'))
check('the cord units lie across the arm on the drum line, one each side; the first joint\'s unit stands a unit\'s '
      'height above the axis', by['elbow']['center_mm'][0] < 0 < by['wrist']['center_mm'][0]
      and by['elbow']['center_mm'][1] == 105.0 and near(by['j1']['center_mm'][2], 127.0)
      and near(bay['final_pair_centres_mm'], 127.0))
ad = bay['added_to_joints']
check('two equal halves balance about the first joint: no weight torque, inertia = 2 m (L^2/12 + w^2/12 + c^2)',
      near(ad['weight_torque_worst_nm'], 0.0, 1e-9) and near(ad['inertia_kg_m2'], 2 * 6.0 * (
          (0.311 ** 2 + 0.117 ** 2) / 12 + (0.030 + 0.1555) ** 2), 1e-6), ad)
check('the riding units sweep a disc in front of the gantry: radius to their far corner',
      near(bay['swing']['radius_mm'], math.hypot(30 + 311, 58.5), 1e-6) and bay['swing']['along_axis_mm'][1] < 20
      and bay['gantry_envelope_mm']['ranges'][1][0] == 20.0)
one = B.bay_shoulder_direct(arm, dict(Ub, joint2_half=dict(Ub['joint2_half'])), {k: v['default'] for k, v in A._j(
    S.SEED_BAY_LAYOUTS[0]['parameters_json']).items()})[0]
one['boxes'] = [x for x in one['boxes'] if not x['name'].endswith('-b')]
lone = B.check(one, dict(box_clearance_mm=10.0))['added_to_joints']
check('one half alone is not balanced: its weight torque on the first joint is m g x its offset',
      near(lone['weight_torque_worst_nm'], 6.0 * 9.80665 * (0.030 + 0.1555), 1e-6))
close = B.drive_bay(None, units=json.dumps(Ub), knobs='{"joint1_front_gap_mm": -150}')
check('a unit pushed into the swept disc is found; an unknown knob and missing units are refused',
      close['status'] == 'clash' and any('swing' in c['b'] for c in close['clashes'])
      and not B.drive_bay(None, units=json.dumps(Ub), knobs='{"nope": 1}')['ok'] and not B.drive_bay(None)['ok']
      and not B.drive_bay(None, units=json.dumps(dict(joint1=Ub['joint1'])))['ok'])
two = B.drive_bay(None, units=json.dumps(dict(Ub, joint1=dict(Ub['joint2_half'], name='same box', count=2))))
tb = [x for x in two['boxes'] if x['drives'] == 'joint1']
check('two equal units on the first joint stand above and below the axis; the bay stays clear and grows upward only',
      two['status'] == 'clear' and len(tb) == 2 and near(tb[0]['center_mm'][2], -tb[1]['center_mm'][2])
      and near(two['gantry_envelope_mm']['up'], 2 * 127 + 117) and not B.drive_bay(None, units=json.dumps(
          dict(Ub, joint1=dict(Ub['joint1'], count=3))))['ok'], two.get('clashes'))
Pc = dict(Cc, length_mm=152.0, mass_kg=2.5, count=2, shaft_d_mm=10.0)
pair = B.drive_bay(None, units=json.dumps(dict(Ub, cords=[
    dict(Pc, name='elbow', joint='joint4', lane_mm=-5.5),
    dict(Pc, name='wrist', joint='joint6', lane_mm=5.5, drum_setback_mm=187, drum_radius_mm=32)])))
pb = {x['name']: x for x in pair.get('boxes', [])}
ps = (pair.get('cords_passing_shafts') or [{}])[0]
tight = B.drive_bay(None, units=json.dumps(dict(Ub, cords=[
    dict(Pc, name='elbow', joint='joint4', lane_mm=-5.5),
    dict(Pc, name='wrist', joint='joint6', lane_mm=5.5, drum_setback_mm=187)])))
check('a paired cord drive is two equal units either side of its drums, placed alike; a drive behind it passes its '
      'shaft at drum radius x the share of the way from the eyelet, and too near is found',
      pair['ok'] and pair['status'] == 'clear' and near(pb['elbow-a']['center_mm'][0], -pb['elbow-b']['center_mm'][0])
      and near(pb['elbow-b']['center_mm'][0], 5.5 + 2.5 + 2 + 10 + 76) and pb['wrist-a']['center_mm'][1] == 232.0
      and near(ps.get('cord_off_axis_mm'), 32 * 60 / 187, 1e-2) and near(ps.get('apart_mm'), 32 * 60 / 187 - 5, 1e-2)
      and tight['status'] == 'clash' and any('shaft' in c['what'] for c in tight['clashes'])
      and not B.drive_bay(None, units=json.dumps(dict(Ub, cords=[dict(Pc, name='e', joint='joint4', lane_mm=-5.5,
                                                                      shaft_d_mm=None)])))['ok'], pair.get('clashes'))
from mech_pulleys.custom import arm_arrangement as AR  # noqa: E402
_E = [dict(joint='joint4', mounting='on-joint', units=2, box='b2', motors=2, mass_kg=2.5, length_mm=150.0, across_mm=117,
           shaft_end_from_joint_mm=30.0),
      dict(joint='joint6', mounting='by-cord', units=1, box='b2', motors=2, mass_kg=2.5, length_mm=150.0, across_mm=117),
      dict(joint='joint1', mounting='on-base', units=2, box='b6', motors=6, mass_kg=7.5, length_mm=360.0, across_mm=117)]
ar = AR.arrangement_loads(None, joints=json.dumps(_E))
ld = {x['joint']: x for x in ar.get('loads', [])}
one_side = AR.arrangement_loads(None, joints=json.dumps([dict(_E[0], units=1)]))
l1 = {x['joint']: x for x in one_side['loads']}
check('an arrangement: only units in a joint ride on the arm; they load the joints before theirs and no other; '
      'motors and box designs are counted',
      ar['ok'] and near(ar['totals']['riding_mass_kg'], 5.0) and ar['totals']['motors'] == 2 * 2 + 2 + 12
      and ar['totals']['box_designs'] == ['b2', 'b6'] and near(ar['totals']['off_arm_mass_kg'], 2.5 + 15.0)
      and ld['joint2']['carried_nm'] > 1.0 and near(ld['joint4']['carried_nm'], 0.0, 1e-9)
      and near(ld['joint6']['carried_nm'], 0.0, 1e-9) and ld['joint2']['carries'] == ['joint4'], ar.get('refusal'))
check('two halves on a joint weigh on the joints before as one mass at the joint; one unit to a side hangs off the '
      'axis, and half the mass is half the load',
      near(l1['joint2']['carried_nm'] , ld['joint2']['carried_nm'] / 2, 0.15 * ld['joint2']['carried_nm'])
      and l1['joint3']['carried_nm'] > ld['joint3']['carried_nm'] + 0.5
      and not AR.arrangement_loads(None, joints=json.dumps([dict(_E[0], mounting='nope')]))['ok']
      and not AR.arrangement_loads(None, joints=json.dumps([dict(_E[0], shaft_end_from_joint_mm=None)]))['ok']
      and not AR.arrangement_loads(None)['ok'], (l1['joint2'], ld['joint2'], l1['joint3'], ld['joint3']))
check('every variation axis says what it drags along, and the mountings name which ride on the arm',
      all(A._j(r['drags_json']) and r['status'] in ('built', 'partly', 'proposed') for r in S.SEED_VARIATION_AXES)
      and sum(bool(v.get('rides_on_arm')) for v in A._j(S.SEED_VARIATION_AXES[0]['values_json'])) == 1)
from mech_pulleys.custom import arm_supply as SU  # noqa: E402
drv = AR.arrangement_loads(None, joints=json.dumps(_E), carried=json.dumps(
    dict(on_link='link7', loads=[dict(what='driver', mass_kg=0.31, on_link_m=[0.0, 0.0, -0.1])])))
dl = {x['joint']: x for x in drv.get('loads', [])}
check('an attachment\'s masses ride on the last link and load every joint before it; one with no mass is refused',
      drv['ok'] and near(drv['totals']['carried_mass_kg'], 0.31) and dl['joint2']['carried_nm'] > ld['joint2']['carried_nm']
      and dl['joint6']['carried_nm'] > 0.01 and not AR.arrangement_loads(None, joints=json.dumps(_E), carried=json.dumps(
          [dict(what='x', link='link7', at_m=[0, 0, 0])]))['ok'], drv.get('refusal'))
_Es = [dict(_E[0], rated_shaft_w=20.0, most_continuous_input_w=72.0), dict(_E[1], rated_shaft_w=10.0, most_continuous_input_w=50.0),
       dict(_E[2], rated_shaft_w=40.0, most_continuous_input_w=200.0)]
su = SU.arm_supply(None, joints=json.dumps(_Es), attachment='{"supply_v": 36.0, "continuous_w": 18.0, "peak_w": 72.0}')
lm = {x['to']: x for x in su.get('harness', [])}
none = SU.arm_supply(None, joints=json.dumps(_Es), attachment='{"signals": 2}')
check('the supply of an arm: units x each drive between least and most, plus the attachment; a supply pair to each '
      'unit riding on the arm and to the attachment, sized by current density or voltage drop',
      su['ok'] and near(su['arm_at_least_w'], 2 * 20 + 10 + 2 * 40 + 18) and near(su['arm_at_most_continuous_w'], 2 * 72 + 50 + 400 + 18)
      and su['complete'] and len(su['harness']) == 3 and near(lm['attachment']['amps'], 2.0)
      and near(lm['attachment']['area_mm2'], max(2.0 / 4.0, 1.7241e-8 * 2 * lm['attachment']['length_m'] * 2.0 / (0.02 * 36) * 1e6))
      and near(lm['unit of joint4']['amps'], 2.0), su.get('refusal'))
check('an attachment that states no power is not counted and the total says so; drives without figures stay unknown',
      none['ok'] and not none['complete'] and none['harness'][-1]['area_mm2'] is None and near(none['arm_at_least_w'], 130.0)
      and SU.arm_supply(None, joints=json.dumps(_E))['arm_at_least_w'] is None and not SU.arm_supply(None)['ok']
      and not SU.arm_supply(None, joints=json.dumps(_Es), knobs='{"nope": 1}')['ok'])
from mech_pulleys.custom import wire_feed as WF  # noqa: E402
wf = WF.wire_feed_route(None, past_joint='joint4', wire='mwk-copper-enamelled', wire_diameter_mm=0.64)
idl = [e for e in wf.get('elements', []) if e['kind'] == 'idler']
check('a wire fed from the gantry past the elbow stays on its idlers at every pose; the length in the arm changes '
      'by idler radius x the change of wrap, summed; the bends are judged against the wire\'s least radius',
      wf['ok'] and wf['status'] == 'valid' and len(idl) == 2 and wf['elements'][0]['kind'] == 'gantry guide'
      and near(wf['take_up_mm'], sum(15.0 * math.radians(e['wrap_max_deg'] - e['wrap_min_deg']) for e in idl), 0.2)
      and wf['bend']['judged'] is True and wf['bend']['ok'] is True and len(wf['stations']) == 6
      and wf['for_heads']['stripped'] is True and wf['for_heads']['needs_swivel'] is True and near(wf['for_heads']['diameter_m'], 0.00064)
      and near(wf['for_heads']['least_bend_radius_m'], 1.5 * 0.00064) and wf['for_heads']['ends_on_link'] == 'link4'
      and [s['station'] for s in sorted((s for s in wf['stations'] if s.get('in_series')), key=lambda s: s['in_series'])]
      == ['end guide', 'stripper', 'cutter'] and len(wf['sequence']) == 3, wf.get('refusal'))
_ln, _S = wf['line'], A.samples(None, 'mecharm-openarm-v2', '', None, knobs=dict(count=8))[0]
_lim = A._j(next(r for r in S.SEED_ROUTINGS if r['name'] == 'mpr-feed-through')['limits_json'])
check('a wire with a stated least bend radius is judged against the smallest idler; unknown wire, joint and knob '
      'are refused',
      WF.check(_ln, _S, _lim, dict(name='w', min_bend_radius_per_diameter=10.0), 1.0)['bend']['ok'] is True
      and WF.check(_ln, _S, _lim, dict(name='w', min_bend_radius_per_diameter=10.0), 2.0)['bend']['ok'] is False
      and not WF.wire_feed_route(None, wire='nope')['ok'] and not WF.wire_feed_route(None, past_joint='nope')['ok']
      and not WF.wire_feed_route(None, knobs='{"nope": 1}')['ok'])
check('every wire kind says what it carries, and none holds a figure without a source',
      all(A._j(w['carries_json']) and (w['resistivity_ohm_m'] is None or 'resistivity_density' in A._j(w['source_json']))
          and (w['min_bend_radius_per_diameter'] is None or 'statement' in A._j(w['source_json']).get('bend', {}))
          for w in S.SEED_WIRE_KINDS))
_wk = dict(name='w', min_bend_radius_per_diameter=10.0, friction_on_guide=0.2, max_twist_rad_per_m=50.0, density_kg_m3=8890.0)
_ck = WF.check(_ln, _S, _lim, _wk, 1.0, wf['joints_passed'])
check('the wire slides round the eyelets: pull grows by e^(friction x angle turned); the twist joints passed twist '
      'it by the sum of their angles; without the figures neither is judged',
      near(_ck['sliding']['pull_out_over_pull_in'], math.exp(0.2 * _ck['sliding']['turning_at_eyelets_max_rad']))
      and _ck['sliding']['turning_at_eyelets_max_rad'] > 0.1 and _ck['twist']['twist_over_poses_rad'] > 1.0
      and _ck['twist']['ok'] is True and wf['sliding']['pull_out_over_pull_in'] is None and wf['twist']['ok'] is None)
gy = WF.wire_feed_gantry(None, wire='mwk-copper-bare', wire_diameter_mm=1.0, take_up_mm=112.6)
gs = {s['station']: s for s in gy.get('stations', [])}
check('the gantry side: a spool holds layers x turns of wire and its copper mass; the dancer travels the change of '
      'length x margin / falls; the feed drive is not built and says so',
      gy['ok'] and gs['spool']['layers'] == 25 and gs['spool']['turns_per_layer'] == 40
      and near(gs['spool']['wire_length_m'], sum(math.pi * (30 + 2 * n + 1) * 40 for n in range(25)) / 1e3)
      and near(gs['spool']['wire_mass_kg'], 8890.0 * math.pi * 0.0005 ** 2 * gs['spool']['wire_length_m'])
      and near(gs['take-up']['travel_mm'], 112.6 * 1.2 / 2) and gs['feed drive']['ok'] is None
      and gs['spool']['core_bend']['judged'] is False and WF.wire_feed_gantry(
          None, wire='mwk-glass-fibre', wire_diameter_mm=2.0, take_up_mm=100)['stations'][0]['core_bend']['ok'] is False and not WF.wire_feed_gantry(None, wire='nope')['ok']
      and not WF.wire_feed_gantry(None, wire='mwk-copper-bare', wire_diameter_mm=1.0, knobs='{"mws-spool-flanged": {"nope": 1}}')['ok'],
      gy.get('refusal'))
class _Kept:                                                  # a kept row handing its figures back as text
    name, density_kg_m3, min_bend_radius_per_diameter, strip_json = 'kept', '8890.0', '1.5', '{}'
    resistivity_ohm_m = working_pull_n_per_mm2 = max_twist_rad_per_m = friction_on_guide = None


class _Mgr:
    objectTables = {'MechWireKind': {1: _Kept()}}


_kw = WF.wire_row(_Mgr(), 'kept')
check('figures of a kept wire row come back as numbers', _kw['density_kg_m3'] == 8890.0
      and _kw['min_bend_radius_per_diameter'] == 1.5 and _kw['friction_on_guide'] is None)
from mech_pulleys.custom import arm_task as AT  # noqa: E402
td = AT.arm_task_duty(None, payload_kg=1.0)
tj = {x['joint']: x for x in td.get('joints', [])}
t0 = {x['joint']: x for x in AT.arm_task_duty(None, payload_kg=0.0)['joints']}
tr = {x['joint']: x for x in AT.arm_task_duty(None, payload_kg=1.0, joints=json.dumps(_E))['joints']}
check('the duty of a task: rated = the most weight torque, peak = that + inertia x speed / reach time; a heavier '
      'load and units riding on the arm ask more; the duty is in the shape a unit solve takes',
      td['ok'] and near(tj['joint2']['duty'][1]['output_torque_nm'], tj['joint2']['hold_nm'])
      and tj['joint2']['duty'][0]['point'] == 'hold' and tj['joint2']['duty'][0]['output_speed_rad_s'] == 0.0
      and near(tj['joint2']['duty'][2]['output_torque_nm'],
               tj['joint2']['hold_nm'] + tj['joint2']['inertia_kg_m2'] * 1.3 / 1.5)
      and tj['joint2']['hold_nm'] > t0['joint2']['hold_nm'] and tj['joint2']['inertia_kg_m2'] > t0['joint2']['inertia_kg_m2']
      and tr['joint2']['hold_nm'] > tj['joint2']['hold_nm'] + 1.0 and near(tr['joint6']['hold_nm'], tj['joint6']['hold_nm'])
      and [p['point'] for p in json.loads(td['duty_for_solve']['joint4'])] == ['hold', 'rated', 'peak']
      and not AT.arm_task_duty(None, task='nope')['ok'] and not AT.arm_task_duty(None, knobs='{"nope": 1}')['ok'],
      td.get('refusal'))
_pt = AT.inertia_about(*A.chain(dict(arm, links_json=json.dumps([dict(name=A.chain(arm)[0][-1]['child'], mass_kg=2.0, com_m=[0.0, 0.0, 0.0])]))),
                       [0.0] * len(A.chain(arm)[0]))
check('the inertia a joint turns is mass x distance from its axis squared; a mass on the axis adds none',
      near(_pt[-1], 0.0, 1e-12) and _pt[0] >= 0.0)
_pair = [dict(joint='joint2', mounting='on-joint', units=2, box='h', motors=6, mass_kg=7.5, length_mm=360.0, across_mm=117,
              shaft_end_from_joint_mm=30.0)]
tp = {x['joint']: x for x in AT.arm_task_duty(None, payload_kg=1.0, joints=json.dumps(_pair))['joints']}
check('two halves either side of a joint add no weight torque to the joint before, but both add inertia to it',
      near(tp['joint1']['hold_nm'], tj['joint1']['hold_nm'], 1e-6)
      and near(tp['joint1']['inertia_kg_m2'] - tj['joint1']['inertia_kg_m2'], 2 * 7.5 * 0.21 ** 2, 0.02),
      (tp['joint1'], tj['joint1']))
from mech_pulleys.custom import arm_drive_plan as DP  # noqa: E402


def _fake_solve(manager, request='', motor_count=1, units_on_joint=1, duty='', gear_space='', reduction='', **kw):
    """a unit answer in the solve's shape: each motor holds 0.07 N m at rest, 0.14 turning, behind 100 : 1"""
    if gear_space == 'no-gears':
        return dict(ok=False, refusal='no gearbox')
    d_ = json.loads(duty)
    R_ = float(reduction) if reduction else 100.0
    n_ = int(motor_count)
    items = [dict(quantity='continuous motor torque at %s' % p_['point'], status='ok',
                  given=(0.07 if p_.get('output_speed_rad_s') == 0 else 0.14) * n_,
                  needed=p_['output_torque_nm'] / R_ / int(units_on_joint)) for p_ in d_]
    return dict(ok=True, gearbox=dict(ratio=R_, efficiency=1.0, inertia_at_input_kg_m2=1e-6, stages=[
        dict(sun_teeth=10, planet_teeth=40, ring_teeth=90, planets=3)] * 2),
        box=dict(overall=dict(length_mm=100.0 + 40 * n_, across_mm=117.0)),
        electrical=dict(rated_shaft_w=10.0 * n_, most_continuous_input_w=30.0 * n_),
        motor=dict(curve=[dict(speed_rad_s=100.0, continuous_torque_nm=0.14 * n_),
                          dict(speed_rad_s=400.0, continuous_torque_nm=0.05 * n_)], rotor_inertia_kg_m2=1e-5 * n_,
                   hold=dict(hold_torque_worst_nm=0.07 * n_)),
        couplings=dict(interconnects=[dict(kind=DP.HEAT, status='ok', items=items),
                                      dict(kind='mdi-envelope-parts-case', status='unknown', why='room not stated',
                                           items=[dict(quantity='mass_g', status='ok', given=1000.0 + 600 * n_,
                                                       needed=1.0)])]))


_Kp = dict(own_inertia_rounds=3, own_inertia_ratio_steps=25, gang_rotor_stagger='alike', motor_design='x', supply_v=36.0, gang_cooling='c', motor_counts=[1, 2, 3, 4, 6, 8], least_margin=1.3,
           fatigue_margin=3.0, gear_spaces=['no-gears', 'some-gears'])
_Ep = [dict(joint='joint1', mounting='on-base', units=1),
       dict(joint='joint2', mounting='on-joint', units=1, shaft_end_from_joint_mm=30.0),
       dict(joint='joint6', mounting='on-joint', units=1, shaft_end_from_joint_mm=30.0),
       dict(joint='joint5', mounting='on-joint', units=1, shaft_end_from_joint_mm=30.0)]
_Rq = {'joint1': {'on-base': 'r1'}, 'joint2': {'on-joint': 'r2'}, 'joint6': {'on-joint': 'r6'}}
_seen = []


def _td(E_):
    _seen.append([e_['joint'] for e_ in E_])
    return AT.arm_task_duty(None, payload_kg=1.0, joints=json.dumps(E_) if E_ else '')


_per, _Eo, _why = DP.plan_far_to_base(None, arm, _Ep, _td, _fake_solve, _Kp, _Rq, None)
_pj = {p_['joint']: p_ for p_ in _per}
check('an arm\'s drives planned from the far end to the base: each joint gets the fewest motors that keep the '
      'margin at rest; a unit already picked is weighed for the joints before it, one not yet picked is not; a '
      'joint with no request is named, not guessed; gears are looked for in each space in turn',
      _why is None and _seen[0] == [] and _seen[-1] == ['joint2', 'joint6'] and not _pj['joint5']['met']
      and all(_pj[j_]['met'] and _pj[j_]['least_margin'] >= 1.3 for j_ in ('joint1', 'joint2', 'joint6'))
      and _pj['joint6']['motors'] < _pj['joint2']['motors'] and _pj['joint2']['gear_space'] == 'some-gears'
      and _pj['joint2']['tried'][0].get('refusal') == 'no gearbox'
      and _pj['joint2']['reduction'] <= 100.0,
      (_why, _seen, [(p_['joint'], p_.get('motors'), p_.get('least_margin')) for p_ in _per]))
_dj = [dict(point='hold', output_torque_nm=5.0, output_speed_rad_s=0.0), dict(point='rated', output_torque_nm=5.0,
       output_speed_rad_s=1.0), dict(point='peak', output_torque_nm=6.0, output_speed_rad_s=None)]
_o0, _t0 = DP.one_joint(None, _fake_solve, dict(_Kp, gear_spaces=['some-gears']), dict(joint='j', units=1), 'r', _dj,
                        None, {})
_o1, _t1 = DP.one_joint(None, _fake_solve, dict(_Kp, gear_spaces=['some-gears']), dict(joint='j', units=1), 'r', _dj,
                        None, {}, speed_up_rad_s2=50.0)
_asked, _gap = [], dict(first=False)


def _gappy_solve(manager, reduction='', **kw):
    """a gear space with no set at the first reduction asked for: it makes one only at 0.85 of it or less"""
    if not reduction and _gap['first']:
        return dict(ok=False, refusal='no gearbox in some-gears makes 100 : 1', reduction=dict(reduction_asked=100.0))
    if reduction:
        _asked.append(float(reduction))
        if float(reduction) > 0.85 * _asked[0]:
            return dict(ok=False, refusal='no gearbox in some-gears makes %.4g : 1' % float(reduction))
    return _fake_solve(manager, reduction=reduction, **kw)


_Kg = dict(_Kp, gear_spaces=['some-gears'], own_ratio_step_down=0.9, own_ratio_steps_down=6, loop_peak_factor=1.0)
_o2, _t2 = DP.one_joint(None, _gappy_solve, _Kg, dict(joint='j', units=1), 'r', _dj, None, {}, speed_up_rad_s2=50.0)
_first = len(_asked) and _asked[0]
_o3, _t3 = DP.one_joint(None, _gappy_solve, dict(_Kg, own_ratio_steps_down=0), dict(joint='j', units=1), 'r', _dj,
                        None, {}, speed_up_rad_s2=50.0)
_n3 = len(_asked)
_gap['first'] = True
_o4, _t4 = DP.one_joint(None, _gappy_solve, _Kg, dict(joint='j', units=1), 'r', _dj, None, {})
_gap['first'] = False
check('the same when it is the rule\'s own reduction the gear space has no set at: asked again from 0.9 of it down',
      _o4['met'] and _asked[_n3] == 90.0 and not any(t_.get('refusal') for t_ in _t4), (_o4, _t4, _asked[_n3:]))
check('a gear space with no set at the reduction chosen with the unit\'s own inertia counted is asked again a '
      'step lower until it makes one (0.9 twice is under 0.85), never taken as "this many motors cannot"; with no '
      'steps allowed the refusal stands in what was tried',
      _o2['met'] and near(_t2[0]['reduction'], _first * 0.81) and _asked[:3] == [_first, _first * 0.9, _first * 0.81]
      and any('no gearbox' in str(t_.get('refusal')) for t_ in _t3), (_o2, _t2, _asked[:4]))
check('a unit must speed up its own rotors and gears too: (motors x rotor + gears) x reduction squared x the '
      'task\'s speeding up is added to the peak asked, and more motors are taken when that breaks the margin; '
      'with no speeding up stated nothing is added',
      _o0['own_inertia_torque_nm'] is None and _o0['motors'] == 1
      and near(_o1['own_inertia_torque_nm'], (_o1['motors'] * 1e-5 + 1e-6) * _o1['reduction'] ** 2 * 50.0)
      and _o1['reduction'] < 100.0 == _o0['reduction']
      and _o1['motors'] > _o0['motors'] and _o1['met']
      and near(_o1['duty_solved'][2]['output_torque_nm'], 6.0 + _o1['own_inertia_torque_nm']),
      (_o0['motors'], _o1['motors'], _o1['own_inertia_torque_nm'], _t1))
_mt = DP.move_time(30.0, None, 8.0, 1.0, 10.0, 2.0)
_mc = DP.move_time(30.0, 0.5, 8.0, 1.0, 10.0, 2.0)
check('a joint\'s least time over an angle: (30 - 10) N m on 8 + 2 kg m2 is 2 rad/s2, one radian in 2 sqrt(1 / 2) s '
      'never cruising; held to 0.5 rad/s it is 1 / 0.5 + 0.5 / 2 s; a load above the torque is refused',
      near(_mt['seconds'], 2 * (1 / 2.0) ** 0.5) and not _mt['reaches_speed_limit']
      and near(_mc['seconds'], 2.25) and _mc['reaches_speed_limit']
      and DP.move_time(30.0, None, 8.0, 1.0, 31.0, 2.0).get('refusal'), (_mt, _mc))


def _kr(patch):
    return dict(design='srx6-srm-axial-torque-s1', topology='t', model='m', detail='drive', status='ok',
                conditions=dict(bus_v=36.0), dims=dict(outer_d_mm=80.0, length_over_end_turns_mm=41.0),
                masses=dict(active_kg=1.0), rotor_inertia_kg_m2=1e-4, materials={}, winding={}, limits={}, gaps=[],
                basis='made up for the selftest', patch=patch,
                curve=[dict(speed_rad_s=100.0, continuous_torque_nm=0.14, current_a_peak=2.0, heat_w=10.0),
                       dict(speed_rad_s=400.0, continuous_torque_nm=0.05, current_a_peak=2.0, heat_w=5.0)],
                hold=dict(ok=True, hold_torque_worst_nm=0.07, hold_torque_mean_nm=0.12, current_a=2.1,
                          copper_loss_w=12.0, hot_spot_c=100.0, limited_by='made up',
                          basis='made up', not_modelled=[]))


_kept = dict(alone=_kr({}), end=_kr({'gang': {'faces': 1, 'gap_mm': 8.0}}),
             middle=_kr({'gang': {'faces': 2, 'gap_mm': 8.0}}))
_env = DP.drive_envelope(None, hold_torque_nm=10.0, load_inertia_kg_m2=0.5, speeds_rad_s='[0.5, 2.0, 50.0]',
                         motor_runs=_kept, gear_efficiency=1.0, knobs=json.dumps(dict(motor_counts=[1, 4])))
_e1, _e4 = (_env.get('counts') or [{}, {}])[:2]
check('what a joint\'s unit can do before gears are looked for: one motor holding 0.07 N m needs 1.3 x 10 / 0.07 '
      '= 186 to 1 to hold 10 N m: at 2 rad/s (372 rad/s at the motor) its torque no longer carries the joint, and '
      '50 rad/s is beyond its speeds; '
      'four motors need a quarter of that reduction and speed up faster; the speeding-up is (most torque x '
      'reduction / margin - hold) / (load + rotors x reduction squared)',
      _env.get('ok') and near(_e1['least_reduction_to_hold'], 1.3 * 10 / 0.07)
      and near(_e4['least_reduction_to_hold'], 1.3 * 10 / 0.28) and _e1['by_speed'][2]['reduction'] is None
      and _e1['by_speed'][1]['reduction'] is None and _e4['by_speed'][1]['reduction'] is not None
      and _e4['by_speed'][0]['speeding_up_rad_s2'] > _e1['by_speed'][0]['speeding_up_rad_s2'] > 0
      and near(_e1['by_speed'][0]['speeding_up_rad_s2'],
               (0.14 * _e1['by_speed'][0]['reduction'] / 1.3 - 10.0) / (0.5 + 1e-4 * _e1['by_speed'][0]['reduction'] ** 2))
      and not DP.drive_envelope(None, hold_torque_nm=10.0)['ok'], str(_env)[:600])
_dr = {'joint1': dict(hold_torque_nm=39.0, reflected_inertia_kg_m2=25.0, speed_limit_rad_s=2.0,
                     rest_rule_json=json.dumps(dict(heat_holding_at_the_limit_w=26.0))),
       'joint2': dict(hold_torque_nm=39.0, reflected_inertia_kg_m2=None, speed_limit_rad_s=2.0)}
_sc = DP.step_check(_dr, [
    dict(step='reach', seconds=3.0, joints={'joint1': dict(angle_rad=1.0, load_torque_nm=10.0, load_inertia_kg_m2=0.5,
                                                          end_hold_torque_nm=18.0)}),
    dict(step='fast', seconds=1.0, joints={'joint1': dict(angle_rad=1.0, load_torque_nm=10.0, load_inertia_kg_m2=0.5)}),
    dict(step='heavy', seconds=9.0, joints={'joint1': dict(end_hold_torque_nm=31.0),
                                            'joint2': dict(end_hold_torque_nm=5.0),
                                            'joint3': dict(end_hold_torque_nm=1.0)}),
    dict(step='vague', seconds=None, joints={'joint1': dict(angle_rad=0.2, load_torque_nm=1.0,
                                                            load_inertia_kg_m2=0.1)})], 1.3)
_ro = DP.step_check({'j': dict(hold_torque_nm=39.0, reflected_inertia_kg_m2=7.5, peak_torque_nm=40.0),
                     'k': dict(hold_torque_nm=39.0, reflected_inertia_kg_m2=7.5)},
                    [dict(step='halted', seconds=2.0, joints={'j': dict(peak_speed_rad_s=2.0, load_inertia_kg_m2=0.5),
                                                              'k': dict(peak_speed_rad_s=2.0)})], 1.3)
check('a move halted half-way runs on: 2 rad/s on 7.5 + 0.5 kg m2 against a peak of 40 N m is 4 x 8 / 80 = 0.4 rad; '
      'a drive row with no peak torque gives no figure, not zero',
      near(_ro[0]['joints']['j']['run_on_rad'], 0.4) and _ro[0]['joints']['k']['run_on_rad'] is None, _ro)
check('plan steps against planned drives: 39 N m of hold over a margin of 1.3 leaves 30 less the 10 N m load on '
      '25.5 kg m2, one radian in 2 sqrt(25.5 / 20) = 2.26 s: in time for a 3 s step, too slow for a 1 s one; 31 N m '
      'to hold at the end is over 39 / 1.3; a drive row with no inertia, a joint with no drive and a step with no '
      'time are named, not passed',
      [s_['ok'] for s_ in _sc] == [True, False, False, False]
      and near(_sc[0]['joints']['joint1']['least_seconds'], 2 * (25.5 / 20.0) ** 0.5)
      and _sc[1]['joints']['joint1']['status'] == 'too-slow' and _sc[2]['joints']['joint1']['status'] == 'cannot-hold'
      and _sc[2]['joints']['joint2']['status'] == 'not-stated' and _sc[2]['joints']['joint3']['status'] == 'not-driven'
      and _sc[3]['joints']['joint1']['status'] == 'not-stated'
      and near(_sc[0]['joints']['joint1']['standing_heat_w'], 26.0 * 18.0 / 39.0)
      and near(_sc[0]['standing_heat_w'], 12.0) and _sc[2]['standing_heat_w'] is None
      and not DP.plan_step_check(None, plan='no-such-plan', steps='[]')['ok'], _sc)
_tk = dict(joint_speed_rad_s=1.0, reach_time_s=2.0, peak_seconds=4.0, joint_speeds_rad_s={'a': 3.0},
           joint_reach_times_s={'a': 0.5})
_dh = AT.duty_hold_and_reach(dict(torques=[[5.0, 7.0]], joints=[dict(name='a'), dict(name='b')]), [[0.2, 0.4]], _tk)
_wt = next(r_ for r_ in S.SEED_ARM_TASKS if r_['name'] == 'mat-openarm-named-tasks')
_wk = json.loads(_wt['parameters_json'])
_src = {r_['name']: json.loads(r_['parameters_json']) for r_ in S.SEED_ARM_TASKS}
check('a task gives a joint its own speed and its own time to reach it: 0.2 kg m2 to 3 rad/s in 0.5 s adds 1.2 N m; '
      'a joint with none takes the task\'s (0.4 kg m2 to 1 rad/s in 2 s: 0.2 N m). The task row that covers the '
      'named tasks is derived from their rows: per joint the fastest speed and the quickest speeding-up of any',
      near(_dh[0]['duty'][2]['output_torque_nm'], 5.0 + 1.2) and near(_dh[1]['duty'][2]['output_torque_nm'], 7.2)
      and _dh[0]['duty'][1]['output_speed_rad_s'] == 3.0
      and _wk['joint_speeds_rad_s']['default']['joint1'] == _src['mat-openarm-long-reach-3s'][
          'joint_speeds_rad_s']['default']['joint1']
      and _wk['joint_speeds_rad_s']['default']['joint3'] == _src['mat-openarm-driver-dock-1p5s-smooth'][
          'joint_speeds_rad_s']['default']['joint3']
      and near(_wk['joint_reach_times_s']['default']['joint3'], 0.75)
      and near(_wk['joint_reach_times_s']['default']['joint1'], 1.5), (_dh, _wk))
_lr = dict(motor=dict(rotor_inertia_kg_m2=1e-4, hold=dict(hold_torque_worst_nm=1.0),
                      curve=[dict(speed_rad_s=10.0, continuous_torque_nm=0.2),
                             dict(speed_rad_s=400.0, continuous_torque_nm=0.2)]),
           gearbox=dict(ratio=100.0, efficiency=1.0, inertia_at_input_kg_m2=0.0))
_ld = [dict(point='peak', output_torque_nm=5.0, output_speed_rad_s=None)]
_l1 = DP.ratio_with_own_inertia(_lr, _ld, 1, 1.0, 2.0, 1)
_l2 = DP.ratio_with_own_inertia(_lr, _ld, 1, 1.0, 2.0, 1, 1.25)
check('what a position loop asks above the move multiplies the whole peak, the unit\'s own speeding-up included: '
      '0.2 N m x 100 against 5 + 1e-4 x 100^2 x 2 = 7 N m is a margin of 2.857, and 2.286 with a loop factor of '
      '1.25; the rule\'s factor is a knob with the run it was measured in as its basis',
      near(_l1[1], 20.0 / 7.0) and near(_l2[1], 20.0 / 7.0 / 1.25)
      and 'isle' in json.loads(S.SEED_DRIVE_PLAN_RULES[0]['parameters_json'])['loop_peak_factor']['basis'], (_l1, _l2))
check('a reduction as two whole numbers: (10 + 90) / 10 twice is 100 to 1; a cord drum adds its own turns',
      DP.whole_ratio([dict(sun_teeth=10, ring_teeth=90)] * 2) == [100, 1]
      and DP.whole_ratio([dict(sun_teeth=22, ring_teeth=114), dict(sun_teeth=16, ring_teeth=56)]) == [306, 11])
_jd = DP.joint_drive(_pj['joint2'], _Kp, next(e_ for e_ in _Eo if e_['joint'] == 'joint2'),
                     next(j_ for j_ in A.chain(arm)[0] if j_['name'] == 'joint2'), 'p', arm['name'])
_ns = json.loads(_jd['not_stated_json'])
check('a planned joint as a row for the controller: torques at the joint, hold below rated, whole-number '
      'reduction, inertia through the reduction squared, the unit\'s mass centre on the joint\'s axis; what '
      'nothing gives is null with its reason, never zero',
      _jd['reduction_num'] == 100 and _jd['reduction_den'] == 1
      and near(_jd['hold_torque_nm'], 0.07 * _pj['joint2']['motors'] * _pj['joint2']['reduction'])
      and near(_jd['rated_torque_nm'], 2 * _jd['hold_torque_nm'])
      and near(_jd['reflected_inertia_kg_m2'], (_pj['joint2']['motors'] * 1e-5 + 1e-6) * _pj['joint2']['reduction'] ** 2)
      and json.loads(_jd['com_m_json']) is not None and _jd['direction'] is None and _jd['backlash_rad'] is None
      and all(k_ in _ns for k_ in ('direction', 'command', 'encoder', 'backlash_rad', 'coulomb_nm'))
      and json.loads(_jd['command_json'])['command_kind'] is None
      and json.loads(_jd['rest_rule_json'])['holds_without_power'] is False
      and json.loads(_jd['rest_rule_json'])['host_silent'] is None, _jd)
check('the plan refuses without knowing which joints are driven, and an unknown rule or knob',
      not DP.arm_drive_plan(None)['ok'] and not DP.arm_drive_plan(None, rule='nope', joints='[]')['ok']
      and not DP.arm_drive_plan(None, joints=json.dumps(_Ep), knobs='{"nope": 1}')['ok'])
check('the drawing names every unit', bay['svg'].startswith('<svg') and all(n in bay['svg'] for n in by))

# ---------------------------------------------------------------- the suite of open arms (mpl-11)
from mech_pulleys.custom import arm_suite as SU  # noqa: E402
_g0 = 9.80665
_rod = dict(joints_json=json.dumps([dict(name='j1', parent='base', child='rod', origin_m=[0, 0, 0], rpy_rad=[0, 0, 0],
                                         axis=[0, 1, 0], lower_rad=-math.pi, upper_rad=math.pi)]),
            links_json=json.dumps([dict(name='rod', mass_kg=2.0, com_m=[0.25, 0, 0])]),
            tip_json=json.dumps(dict(link='rod', at_m=[0.5, 0, 0])),
            gravity_json=json.dumps(dict(direction=[0, 0, -1], g_m_s2=_g0)))
_dr1 = {'j1': dict(joint_ref='j1', hold_torque_nm=13.0, units=1, mounting='on-base')}
_h1, _w1 = SU.holds(None, _rod, _dr1, 1.3)
check('a one-joint arm by hand: 13 / 1.3 = 10 N m less 2 kg at 0.25 m, over g x 0.5 m = 1.0394 kg at the level pose; the tool '
      'point reaches 0.5 m', _w1 is None and near(_h1['load_everywhere_kg'], (10 - 2 * _g0 * 0.25) / (_g0 * 0.5), 2e-3)
      and near(_h1['tool_point_reach_m'], 0.5) and _h1['limited_by'] == 'j1', _h1)
_h2, _ = SU.holds(None, _rod, {'j1': dict(_dr1['j1'], hold_torque_nm=5.0)}, 1.3)
_h3, _ = SU.holds(None, _rod, {}, 1.3)
_h4, _ = SU.holds(None, _rod, {}, 1.3, '', {'j1': 0.0})
check('a joint that cannot hold the arm itself gives no load and says so; one with no torque stated is unknown; a rigid one is '
      'not a limit', _h2['load_everywhere_kg'] is None and _h2['holds_itself_everywhere'] is False
      and _h3['load_everywhere_kg'] is None and 'no hold torque for j1' in _h3['why'] and _h4['load_everywhere_kg'] == math.inf,
      (_h2, _h3, _h4))
_sw = {b['build']: b for b in SU.arm_suite(None)['builds']}
check('the build for making holds a kilogram in every pose with whole drives and its own pieces; the maker\'s motors are not counted beside ours', 1.0 < _sw['arm-openarm-a-rods']['load_everywhere_kg'] < 1.3 and abs(_sw['arm-openarm-a-rods']['drives_mass_kg'] - 13.16) < 0.1
      and abs(_sw['arm-openarm-published']['link_mass_kg'] - _sw['arm-openarm-a-general']['link_mass_kg'] - 2.52) < 0.01, _sw['arm-openarm-a-rods'])
_two, _ride = SU.with_drives(_rod, {'j1': dict(mounting='on-joint', mass_kg=2.0, units=1, com_m_json='[0.05, 0, 0]')})
_l2 = json.loads(_two['links_json'])[0]
check('a drive that rides on a joint adds its weight there: 2 kg at 0.25 and 2 kg at 0.05 m are 4 kg at 0.15 m',
      _ride == 2.0 and near(_l2['mass_kg'], 4.0) and near(_l2['com_m'][0], 0.15), _l2)
_su = SU.arm_suite(None, builds='arm-openarm-b-dock, arm-openarm-b7-dock, arm-parol6-published, arm-so-101-published')
_sb = {b_['build']: b_ for b_ in _su['builds']}
check('the suite: a build with rigid roll joints and drives on its base holds more than the seven-joint one that carries '
      '15.5 kg of drives, weighed whole; an arm whose maker states no torques has no figure; none is fully open yet, and it says which parts',
      _sb['arm-openarm-b-dock']['load_everywhere_kg'] > 2 * _sb['arm-openarm-b7-dock']['load_everywhere_kg']
      and near(_sb['arm-openarm-b7-dock']['drives_riding_kg'], 15.49, 1e-2)
      and _sb['arm-so-101-published']['load_everywhere_kg'] is None and not _su['fully_open']
      and _sb['arm-openarm-b-dock']['open']['not_known'] == ['encoder', 'motor driver', 'mounting']
      and _sb['arm-parol6-published']['open']['not_open'] == ['motors'], _su)
_st = {'arm-openarm-b-dock': [
           dict(step='op-seat', seconds=3.0, joints={'joint2': dict(angle_rad=0.2, load_torque_nm=10.0, load_inertia_kg_m2=1.0,
                                                                    end_hold_torque_nm=15.0)}),
           dict(step='op-turn', seconds=3.0, joints={'joint3': dict(angle_rad=1.0, load_torque_nm=0.5, load_inertia_kg_m2=0.1)}),
           dict(step='op-heavy', seconds=3.0, joints={'joint2': dict(end_hold_torque_nm=60.0)})],
       'arm-openarm-b7-dock': [
           dict(step='op-turn', seconds=3.0, joints={'joint3': dict(angle_rad=1.0, load_torque_nm=0.5, load_inertia_kg_m2=0.1)})]}
_ma = SU.arm_suite_match(None, steps=json.dumps(_st), builds='arm-openarm-b-dock,arm-openarm-b7-dock', operations='op-seat,op-unasked')
_mo = _ma['operations']
check('steps against builds: a turn of a rigid joint is not for that build but is for the seven-joint one; 60 N m to hold is '
      'over the joint; a step nobody gave figures for stays open',
      _mo['op-turn'] == dict(can=['arm-openarm-b7-dock'], cannot=['arm-openarm-b-dock'], unknown=[], is_a_routing_operation=None)
      and _mo['op-seat']['can'] == ['arm-openarm-b-dock'] and _mo['op-seat']['unknown'] == ['arm-openarm-b7-dock']
      and _mo['op-heavy']['cannot'] == ['arm-openarm-b-dock'] and _ma['open_question'] == ['op-unasked', 'op-heavy'], _ma)
_pq = {'shoulder_joint': dict(end_hold_torque_nm=2.0)}
_mp = SU.arm_suite_match(None, builds='arm-parol6-published', steps=json.dumps({'arm-parol6-published': [
    dict(step='light', seconds=2.0, load_kg=0.4, joints=_pq), dict(step='heavy', seconds=2.0, load_kg=2.0, joints=_pq),
    dict(step='unsaid', seconds=2.0, joints=_pq)]}))
_mw = {p_['operation']: p_ for p_ in _mp['pairs']}
check('a maker\'s stated payload decides over torques read from its model file: PAROL6 works out at 2.5 kg but counts for '
      '0.5; a 2 kg step is refused though every joint holds it, and with no load named it is open, not passed',
      _sb['arm-parol6-published']['load_everywhere_kg'] > 2 and _sb['arm-parol6-published']['load_to_count_on_kg'] == 0.5
      and _sb['arm-parol6-published']['load_from'] == 'stated by the maker' and _mw['light']['can'] is True
      and _mw['heavy']['can'] is False and 'maker states 0.5' in _mw['heavy']['why'] and _mw['unsaid']['can'] is None, _mp)
check('the suite refuses an unknown build and steps that are not stated', not SU.arm_suite(None, builds='nope')['ok']
      and not SU.arm_suite_match(None)['ok'] and not SU.arm_suite_match(None, steps='{"nope": []}')['ok'])
check('every arm build names an arm, drives that exist for its own joints (or none), and only joints of that arm as rigid', all(
    (lambda js, ds: b_['arm_ref'] in {a_['name'] for a_ in S.SEED_ARMS} and set(ds) <= js
     and (bool(ds) or not b_['drives_ref']) and set(json.loads(b_['fixed_joints_json'])) <= js - set(ds))(
         {j_['name'] for a_ in S.SEED_ARMS if a_['name'] == b_['arm_ref'] for j_ in json.loads(a_['joints_json'])},
         SU.drives_of(None, b_)) for b_ in S.SEED_ARM_BUILDS))

# --- oaf-1: the output end of our drives on a maker's joint
from mech_pulleys.custom import joint_seat as JS  # noqa: E402
_js = {j_: JS.joint_seat(None, drive='majd-openarm-a-general-' + j_, hung_kg=kg_, hung_at_mm=at_) for j_, kg_, at_ in (('joint1', 7.5, 110), ('joint2', 4.2, 50), ('joint4', 3.2, 30), ('joint6', 2.9, 30))}
_js['joint4'] = JS.joint_seat(None, drive='majd-openarm-a-general-joint4', hung_kg=3.2, hung_at_mm=30, knobs=dict(turn_thread_mm=4.0))
check('the maker\'s M3 at the elbow do not hold our drive with a hand of 212 mm; M4 on the same circle do', JS.joint_seat(None, drive='majd-openarm-a-general-joint4', hung_kg=3.2, hung_at_mm=30)['verdict'] == 'none' and _js['joint4']['verdict'] == 'found', _js['joint4']['pins'])
check('plan A: every joint gets a seat on the maker\'s own circle, with pins, for friction alone would ask more than strength 8.8', all(r_['verdict'] == 'found' and r_['grip'] == 'pins and screws' and r_['flange']['needs_yield_mpa'] > 640 for r_ in _js.values()),
      {j_: (r_.get('verdict'), r_.get('grip'), r_.get('error')) for j_, r_ in _js.items()})
check('the bearing housing at joint 1 is no longer than the bought drive it stands in for', _js['joint1']['seat']['long_mm'] <= 61.7, _js['joint1']['seat'])
_l = _js['joint1']['loads']
check('the tilt is what joint 2 can press at the finger tips, over the same reach, and the weight: 74.4 + 7.5 g x 0.11', abs(_l['side_n'] * .648 - 74.356) < .1 and abs(_l['tilt_nm'] - 74.356 - 7.5 * 9.80665 * .11) < .1, _l)
check('by hand: 6 M5 on 32 mm against 74.4 N m, friction 0.15, margin 1.3: clamp 6713 N each', abs(_js['joint1']['flange']['clamp_n'] - 74.36434 * 1.3 / (.15 * 6 * .016)) < 1 and abs(JS.screw_area(5.0) - 14.18) < .01)
check('Stribeck: a 6808 comes out near 4 kN', 3000 < JS.ring_c0(40, 52, JS.rule(None, 'mech-joint-seat')[0])[0] < 5000, JS.ring_c0(40, 52, JS.rule(None, 'mech-joint-seat')[0]))
_b7 = JS.joint_seat(None, drive='majd-openarm-b7-dock-joint1', hung_kg=7.5, hung_at_mm=110)
check('B7 at joint 1: the maker\'s circle does not hold it, and a wider one is named', _b7['verdict'] == 'none' and _b7['seat'] and 32 < _b7['friction_circle_mm'] < 100, (_b7['verdict'], _b7['friction_circle_mm']))
check('refused: unknown drive, nothing said of the weight, unknown knob', not any(JS.joint_seat(None, **a_)['ok'] for a_ in (dict(drive='x'), dict(drive='majd-openarm-a-general-joint1'), dict(drive='majd-openarm-a-general-joint1', hung_kg=1, hung_at_mm=1, knobs='{"x": 1}'))))

from mech_pulleys.custom import rod_pair as RP  # noqa: E402
_jr = {r['name']: r for r in S.SEEDS['MechArmJointRule']}
_soft = types.SimpleNamespace(objectTables={'MechArmJointRule': {'a': dict(_jr['mech-rod-pair'], rule_json=json.dumps(dict(json.loads(_jr['mech-rod-pair']['rule_json']), cranks_mm=[28.0])))}})
check('the joint analyses go by their rows: another crank in the row, another crank in the answer', RP.rod_pair(_soft, torque_nm=8, apart_mm=135, angle_deg=45, hub_mm=30, room_mm=46, reach_mm=98)['best']['crank_mm'] == 28.0)
_rp = RP.rod_pair(None, torque_nm=18.5, apart_mm=121, angle_deg=45, hub_mm=36, room_mm=45, reach_mm=98)
check('two rods for the wrist bend of plan A: found, inside 45 mm, by hand T / (2 r cos 45)', _rp['verdict'] == 'found' and _rp['best']['out_to_mm'] <= 45
      and abs(_rp['best']['rod_n'] - 18.5e3 / (2 * _rp['best']['crank_mm'] * math.cos(math.radians(45)))) < 1, _rp.get('best') or _rp.get('refused'))
_r5 = RP.rod_pair(None, torque_nm=18.5, apart_mm=135, angle_deg=50, hub_mm=36, room_mm=46, reach_mm=98)['best']
check('a pin held on one side bends: at 50 degrees each way it takes 6 mm, not 4 (400 N x 8 mm)', _r5['pin_mm'] == 6.0 and abs(_r5['pin_bends_mpa'] - 18.5e3 / (2 * 36 * math.cos(math.radians(50))) * 8 / (math.pi * 216 / 32)) < 1, _r5)
check('a joint that turns 80 degrees each way is refused, and a hub too thick leaves no room', not RP.rod_pair(None, torque_nm=1, apart_mm=100, angle_deg=80, hub_mm=10, room_mm=40, reach_mm=100)['ok']
      and RP.rod_pair(None, torque_nm=18.5, apart_mm=121, angle_deg=45, hub_mm=70, room_mm=45, reach_mm=98)['verdict'] == 'none')

from mech_pulleys.custom import joint_end as JE  # noqa: E402
_je = {r['name'][-6:]: JE.joint_end(None, end=r['name']) for r in S.SEEDS['MechArmJointEnd']}
check('the four joint ends of the arm pass: carrier, thread, seat, the wall between flange and spindle', len(_je) == 4 and all(r.get('verdict') == 'passes' for r in _je.values()), {k: r.get('fails') or r.get('error') or r.get('why') for k, r in _je.items()})
check('the bearings pass over every flange', all(r['seat']['bore_mm'] >= r['flange']['outside_mm'] for r in _je.values()))
_c = _je['joint2']['carrier']
check('a planet pin by hand: 74.4 N m on 4 planets at 25 mm, half as much again for the busiest = 1116 N; 10 mm presses its bush with 17.4', abs(_c['planet_n'] - 74.35643e3 / 100 * 1.5) < 2 and _c['pin']['size_mm'] == 10.0 and abs(_c['pin']['bush_mpa'] - 1115.3 / 64) < 0.1, _c)
check('a unit weighs more than its magnetic parts and gears: plates, rods, shaft, bearings, end', all(0.8 < r['weighs']['adds_kg'] < 1.4 and abs(r['weighs']['whole_kg'] - r['weighs']['bare_kg'] - sum(r['weighs']['parts_kg'].values())) < 0.01 for r in _je.values()), {k: r['weighs'] for k, r in _je.items()})
check('teeth too narrow for the pins\' bushes are refused with reasons; no stage is refused', JE.joint_end(None, end='maje-openarm-a-rods-joint4', stage=dict(sun_teeth=18, planet_teeth=18, planets=4, module_mm=1.0, face_width_mm=3.6))['verdict'] == 'fails'
      and not JE.joint_end(None, drive='majd-openarm-a-rods-joint2', hung_kg=5, hung_at_mm=50)['ok'])
import os as _os  # noqa: E402
if _os.environ.get('POLARI_FREECAD_PYTHON'):
    import itertools  # noqa: E402
    import tempfile  # noqa: E402
    from mech.custom.assembly_geometry import Worker  # noqa: E402
    _sp = {}
    for _j, _r in _je.items():
        for _k, _v in _r['parts'].items():
            _sp['%s--%s' % (_j, _k)] = _v['spec']
        for _k, _l in _r['bodies'].items():
            for _i, _v in enumerate(_l):
                _sp['%s--%s%d' % (_j, _k, _i)] = _v
    _w = Worker()
    try:
        with tempfile.TemporaryDirectory() as _t:
            _b = _w('build', specs=_sp, cache_dir=_t)
        _bad = [k for k, v in _b.items() if not v.get('valid') or v.get('solids') != 1]
        check('all %d pieces are one valid solid each: nothing hangs together on a mere edge' % len(_sp), not _bad, _bad)
        _w('place', bodies={k: dict(key=k, pos=[0, 0, 0], rot=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]) for k in _sp})
        _hit = [(a, c) for j in _je for a, c in itertools.combinations([k for k in _sp if k.startswith(j) and not k.endswith('planet_pin')], 2) if _w('pairs', pairs=[[a, c]])[0]['common_mm3'] > 0.05]
        check('no piece of a joint end cuts into another: bearings, spacers, planets and pins in their places', not _hit, _hit)
        check('the weights by measures are the solids\' weights within 8 percent, never the lighter by more than 4', all(abs(_b['%s--%s' % (j, p)]['volume_mm3'] * 2.7e-6 / r['weighs']['parts_kg'][p] - 0.97) < 0.07 for j, r in _je.items() for p in ('output', 'housing')),
              {(j, p): round(_b['%s--%s' % (j, p)]['volume_mm3'] * 2.7e-6 / r['weighs']['parts_kg'][p], 3) for j, r in _je.items() for p in ('output', 'housing')})
    finally:
        _w.close()

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
