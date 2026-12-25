"""Selftest of assembly_orchestrator (ao-1 regions / level-0 screen, ao-2 composite contracts). Host only, pure.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.assembly_orchestrator_selftest"""
import math
import sys

import numpy as np

from assembly_orchestrator.custom import ao_composite as C
from assembly_orchestrator.custom import ao_regions as R

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


G, F = R.G_N, R.STATIC

# ---- regions
sh = R.shell([0, 0, 100], 400, r_in_mm=100, z_min_mm=0)
check('shell: inside between the radii, boundary counts, inside the inner radius and below the plane are out',
      R.contains(sh, [300, 0, 100]) and R.contains(sh, [400, 0, 100]) and not R.contains(sh, [50, 0, 100])
      and not R.contains(sh, [0, 300, -1]) and not R.contains(sh, [401, 0, 100]))
check('shell with an unknown reach: unknown, not out', R.contains(R.shell([0, 0, 0], None), [1, 1, 1]) is None)
check('box and column', R.contains(R.box([0, 0, 0], [10, 10, 10]), [10, 5, 0])
      and not R.contains(R.column([0, 0], [10, 10], 0, 50), [5, 5, 51]))

# ---- arm force bound: rating / horizontal distance
a = R.arm('a1', [0, 0, 100], 400, pitch_rating_nm=4.0, rating_kind='stated', tools=[
    R.tool('gripper', stroke_mm=40, grip_force_n=30)])
check('arm bound at 200 mm horizontal: 4 N m / 0.2 m = 20 N (height does not change it)',
      abs(R.lift_bound_n(a, [200, 0, 300]) - 20.0) < 1e-9 and abs(R.lift_bound_n(a, [0, 200, 50]) - 20.0) < 1e-9)
check('arm with no cited rating: bound unknown',
      R.lift_bound_n(R.arm('a0', [0, 0, 0], 400, None), [200, 0, 0]) is None)

# ---- one action
act = R.action('place-1kg', [[150, 0, 100], [200, 0, 100]], 1.0)
r = R.screen_action(act, [a])
check('1 kg at 200 mm: load 1 x g x 1.25 = 12.258 N under the 20 N bound -> candidate, replay named',
      r['verdict'] == 'candidate' and abs(r['load_n'] - 1.0 * G * F) < 1e-9 and 'level 1' in r['replay'], r)
r = R.screen_action(R.action('place-2kg', [[200, 0, 100]], 2.0), [a])
check('2 kg at 200 mm: 24.5 N over the 20 N bound -> infeasible, with the numbers',
      r['verdict'] == 'infeasible' and '20.00' in r['why'] and '24.52' in r['why'], r)
h = R.hoist('h1', [-300, -300], [300, 300], 0, 600, 100.0)
r = R.screen_action(R.action('place-2kg', [[200, 0, 100]], 2.0), [a, h])
check('the same 2 kg with a hoist over it: bounds add (20 + 100) -> candidate; both carriers named',
      r['verdict'] == 'candidate' and [c['name'] for c in r['carriers']] == ['a1', 'h1'], r)
r = R.screen_action(R.action('far', [[900, 0, 100]], 0.1), [a])
check('a point outside every region: infeasible (no carrier)', r['verdict'] == 'infeasible' and not r['covering'], r)
check('unknown mass: verdict None, never treated as 0',
      R.screen_action(R.action('m?', [[200, 0, 100]], None), [a])['verdict'] is None)
r = R.screen_action(R.action('x', [[200, 0, 100]], 1.0), [R.arm('a0', [0, 0, 100], 400, None)])
check('unknown rating: verdict None', r['verdict'] is None and 'unknown' in r['why'], r)
r = R.screen_action(R.action('lift-only', [[0, 0, 50]], 5.0), [R.lift('l1', [-50, -50], [50, 50], 0, 80, 200.0)])
check('a lift alone: candidate, with the note that lateral and tipping directions need a jig or an arm',
      r['verdict'] == 'candidate' and r['notes'] and 'tipping' in r['notes'][0], r)

# ---- tools
need = R.tool_need('gripper', width_mm=30, hold_kg=0.5, mu=0.5)
r = R.screen_action(R.action('grip', [[200, 0, 100]], 0.5, tools=[need]), [a])
check('gripper: 0.5 kg, mu 0.5, two jaws needs 0.5 g 1.25 / (2 x 0.5) = 6.13 N; 30 N grip, 40 mm stroke -> ok',
      r['verdict'] == 'candidate' and r['tool_holders'] == {'gripper': ['a1']}, r)
r = R.screen_action(R.action('grip', [[200, 0, 100]], 0.5, tools=[R.tool_need('gripper', width_mm=60)]), [a])
check('a 60 mm part in a 40 mm stroke: infeasible, the reason given', r['verdict'] == 'infeasible'
      and 'stroke 40 < width 60' in r['why'], r)
r = R.screen_action(R.action('grip', [[200, 0, 100]], 0.5, tools=[R.tool_need('gripper', hold_kg=0.5, mu=None)]), [a])
check('friction not given: unknown, pointing at the material model', r['verdict'] is None and 'interaction()' in r['why'],
      r)
v = R.fixture('v1', 'vice', [150, -50, 50], [250, 50, 150], tools=[R.tool('press', force_n=800.0)])
r = R.screen_action(R.action('press', [[200, 0, 100]], 0.5, tools=[R.tool_need('press', force_n=500)]), [a, v])
check('press 500 N x 1.25 = 625 N within the vice\'s 800 N; the vice carries no travelling load',
      r['verdict'] == 'candidate' and r['tool_holders']['press'] == ['v1']
      and [c['name'] for c in r['carriers']] == ['a1'], r)
r = R.screen_action(R.action('press', [[200, 0, 100]], 0.5, tools=[R.tool_need('press', force_n=700)]), [a, v])
check('press 700 N x 1.25 = 875 N over 800 N: infeasible', r['verdict'] == 'infeasible', r)
r = R.screen_action(R.action('drive', [[200, 0, 100]], 0.5, tools=[R.tool_need('driver', torque_nm=1.0)]), [a, v])
check('a tool nobody has: infeasible', r['verdict'] == 'infeasible' and 'driver' in r['why'], r)

# ---- a sequence: every result kept
s = R.screen_assembly([act, R.action('place-2kg', [[200, 0, 100]], 2.0), R.action('m?', [[200, 0, 100]], None)], [a])
check('assembly: one infeasible action makes it infeasible; all three results kept, the unknown one listed',
      s['verdict'] == 'infeasible' and len(s['actions']) == 3 and s['infeasible'] == ['place-2kg']
      and s['unknown'] == ['m?'], s)
check('assembly of candidates only: candidate', R.screen_assembly([act], [a])['verdict'] == 'candidate')

# ---- level-1 replay
h2 = R.hoist('h2', [-300, -300], [300, 300], 0, 600, 100.0)
a10 = R.action('hoist-10kg', [[0, 0, 100]], 10.0)
sc = R.screen_action(a10, [h2])
l1 = R.level1_plan(a10, sc, [h2])
check('a 100 N hoist under 10 kg: level 0 refuses (100 N < 122.6 N), and a refusal is not replayed',
      sc['verdict'] == 'infeasible' and l1['ran'] is False, (sc, l1))
sc = R.screen_action(a10, [h2, R.hoist('h2b', [-300, -300], [300, 300], 0, 600, 100.0)])
l1 = R.level1_plan(a10, sc, [h2, R.hoist('h2b', [-300, -300], [300, 300], 0, 600, 100.0)])
check('two 100 N hoists: level 0 passes it on (200 N), level 1 finds the split indeterminate (ok None): why '
      'every candidate is replayed', sc['verdict'] == 'candidate' and l1['ran'] and l1['result']['ok'] is None
      and l1['result']['verdict'] == 'indeterminate', l1)
h3 = R.hoist('h3', [-300, -300], [300, 300], 0, 600, 200.0)
sc = R.screen_action(a10, [h3])
l1 = R.level1_plan(a10, sc, [h3])
check('a 200 N hoist: candidate at level 0 and ok at level 1 (utilisation 0.613)',
      sc['verdict'] == 'candidate' and l1['ran'] and l1['result']['ok']
      and abs(l1['result']['worst_utilisation'] - 10 * G * F / 200.0) < 1e-9, l1)
sc = R.screen_action(act, [a])
l1 = R.level1_plan(act, sc, [a])
check('with an arm carrying, level 1 is returned as work to do (IK and Jacobians), not guessed',
      l1['ran'] is False and 'arm_reach' in l1['needs'][0], l1)

# ---- where the carriage must lock
iv = R.track_intervals([0, 0, 0], [1000, 0, 0], 0, [500, 300, 0], 500)
check('track interval by hand: target 300 mm off the track, reach 500 -> +-400 mm about x = 500 (u 0.1..0.9)',
      len(iv) == 1 and abs(iv[0][0] - 0.1) < 1e-9 and abs(iv[0][1] - 0.9) < 1e-9, iv)
check('a target beyond reach from anywhere on the track: no interval',
      R.track_intervals([0, 0, 0], [1000, 0, 0], 0, [500, 600, 0], 500) == [])
iv = R.track_intervals([0, 0, 0], [1000, 0, 0], 0, [500, 300, 0], 500, r_in_mm=math.hypot(300, 100))
check('an inner radius removes the middle: two intervals (u 0.1..0.4 and 0.6..0.9)',
      len(iv) == 2 and abs(iv[0][1] - 0.4) < 1e-9 and abs(iv[1][0] - 0.6) < 1e-9, iv)
ls = R.lock_stops([0, 0, 0], [2000, 0, 0], 0, [[100, 300, 0], [300, 300, 0], [1700, 300, 0], [1900, 300, 0]], 500)
check('four targets in two groups 1400 mm apart, reach 500: two lock stops, exact',
      len(ls['stops_u']) == 2 and ls['exact'] and not ls['unreachable'], ls)
ls = R.lock_stops([0, 0, 0], [2000, 0, 0], 0, [[100, 300, 0], [100, 900, 0]], 500)
check('an unreachable target is listed, not dropped', ls['unreachable'] == [1] and len(ls['stops_u']) == 1, ls)

# ---- spheres
cube = [[x, y, z] for x in (0, 10) for y in (0, 10) for z in (0, 10)]
bs = R.bounding_sphere(cube)
check('bounding sphere of a 10 mm cube: centre (5,5,5), radius 5 sqrt 3',
      bs['center_mm'] == [5, 5, 5] and abs(bs['r_mm'] - 5 * math.sqrt(3)) < 1e-9)
ss = R.sphere_set(cube + [[5, 5, 5]], cells=2)
check('sphere set: every point inside some sphere', all(any(
    np.linalg.norm(np.array(p) - s_['center_mm']) <= s_['r_mm'] + 1e-9 for s_ in ss) for p in cube))
sw = R.swept_clearance([dict(center_mm=[0, 0, 0], r_mm=10)], [0, 0, 0], [100, 0, 0],
                       [dict(center_mm=[50, 40, 0], r_mm=10)])
check('swept sphere past an obstacle 40 mm off the path: gap 40 - 10 - 10 = 20 mm', abs(sw['gap_mm'] - 20) < 1e-9, sw)
sw = R.swept_clearance([dict(center_mm=[0, 0, 0], r_mm=10)], [0, 0, 0], [100, 0, 0],
                       [dict(center_mm=[50, 15, 0], r_mm=10)])
check('an obstacle 15 mm off the path: overlap (gap -5 mm)', abs(sw['gap_mm'] + 5) < 1e-9, sw)

# ---- composite
em = C.error_model('bench-cam3', 0.002, 0.01, 0.04, 0.05, 0.02, basis='(a selftest value, not a measurement)')
full = [
    C.component('reg', 'perception.camera_registration', latency_s=0.005),
    C.component('det', 'perception.detector_2d', 'learned', model='det-x', latency_s=0.02),
    C.component('pose', 'perception.pose_3d', 'learned', model='pose-x', latency_s=0.02),
    C.component('twin', 'twin.world_state', latency_s=0.002),
    C.component('query', 'twin.query', latency_s=0.001),
    C.component('div', 'twin.divergence_monitor', latency_s=0.005),
    C.component('phys', 'physics.features', latency_s=0.001),
    C.component('orch', 'agent.orchestrator', latency_s=0.005),
    C.component('arm', 'agent.device', 'learned', device='arm', model='polari-grasp-v1', error_model=em,
                latency_s=0.01),
    C.component('gantry', 'agent.device', device='gantry', latency_s=0.001),
    C.component('shield', 'safety.shield', latency_s=0.001),
]
r = C.check_composition(full, element_kinds=('arm', 'gantry', 'jig'), period_s=0.1)
check('a full composite: ok; the shield runs last; latency is the sum (0.071 s) within the 0.1 s period',
      r['ok'] is True and r['order'][-1] == 'shield' and abs(r['latency_s'] - 0.071) < 1e-9, r)
check('its agent categories are the hosting page\'s', r['categories'] == [
    '3d-reconstruction', 'robot-arm', 'robot-orchestration', 'robot-tool', 'vision'], r['categories'])
from appstore.custom.agent_hosting import CATEGORY_KEYS
check('every category is one agent_hosting knows', set(r['categories']) <= set(CATEGORY_KEYS))
r = C.check_composition([c for c in full if c['name'] != 'shield'], period_s=0.1)
check('no shield: refused', r['ok'] is False and any('shield' in e for e in r['errors']), r)
r = C.check_composition([c for c in full if c['name'] != 'div'], period_s=0.1)
check('object tokens used with no divergence monitor: refused', r['ok'] is False
      and any('divergence_monitor' in e for e in r['errors']), r)
r = C.check_composition(full, element_kinds=('arm', 'gantry', 'hoist'), period_s=0.1)
check('a hoist in the configuration with no hoist agent: refused', r['ok'] is False
      and any('hoist' in e for e in r['errors']), r)
noem = [dict(c, error_model=None) if c['name'] == 'arm' else c for c in full]
r = C.check_composition(noem, element_kinds=('arm',), period_s=0.1)
check('a learned arm agent with no measured error model: unproven (ok None), named', r['ok'] is None
      and any('error model' in u for u in r['unknown']), r)
r = C.check_composition(full, period_s=0.05)
check('over the control period: refused', r['ok'] is False and any('period' in e for e in r['errors']), r)
r = C.check_composition([dict(c, latency_s=None) if c['name'] == 'pose' else c for c in full], period_s=0.1)
check('an unmeasured latency: loop time unknown (ok None)', r['ok'] is None and r['latency_s'] is None, r)
try:
    C.component('s', 'safety.shield', 'learned')
    bad = False
except ValueError:
    bad = True
check('a learned shield cannot be declared', bad)
try:
    C.component('o', 'agent.orchestrator', device='arm') and C.component('d', 'agent.device')
    bad = False
except ValueError:
    bad = True
check('a device agent must name its device', bad)

# ---- tokens and the error model
t0 = C.token('b1', 'bolt-m6', [0.1, 0.2, 0.3], [1, 0, 0, 0])
check('token vector width', C.token_vector(t0).shape == (C.TOKEN_WIDTH,) and len(C.OBJECT_TOKEN) == 8)
rng = np.random.default_rng(1)
o0 = C.observe(t0, em, rng, scale=0.0)
check('scale 0: the exact state (position, rotation, zero covariance and age, confidence 1)',
      np.allclose(o0['position_m'], t0['position_m']) and np.allclose(o0['quaternion'], [1, 0, 0, 0])
      and o0['covariance'] == [0.0] * 6 and o0['age_s'] == 0.0 and o0['confidence'] == 1.0)
rng = np.random.default_rng(2)
obs = [C.observe(t0, em, rng, other_parts=('nut-m6',)) for _ in range(20000)]
seen = [o for o in obs if o is not None]
pos = np.array([o['position_m'] for o in seen]) - t0['position_m']
miss = 1 - len(seen) / len(obs)
mis = sum(o['part_ref'] != 'bolt-m6' for o in seen) / len(seen)
check('scale 1 over 20000 draws: position sigma 2 mm, miss 5 %, mislabel 2 % (within sampling error)',
      abs(pos.std() - 0.002) < 1e-4 and abs(miss - 0.05) < 0.006 and abs(mis - 0.02) < 0.004, (pos.std(), miss, mis))
check('the token says what it is: covariance sigma^2, age = the delay, source = the error model',
      abs(seen[0]['covariance'][0] - 0.002 ** 2) < 1e-15 and seen[0]['age_s'] == 0.04
      and seen[0]['source'] == 'error-model:bench-cam3' and abs(np.linalg.norm(seen[0]['quaternion']) - 1) < 1e-12)
try:
    C.observe(t0, C.error_model('guess', 0.002, None, 0.04, 0.05, 0.02, basis='x'), rng)
    bad = False
except ValueError:
    bad = True
check('an incomplete error model is refused for training', bad)
check('an error model with no basis is incomplete',
      not C.error_model('nobasis', 0.002, 0.01, 0.04, 0.05, 0.02, basis='')['complete'])

e = C.event('force_mismatch', 'arm:j2', 1.5, 'motor current 1.8 A against 1.1 A predicted', magnitude=0.7)
check('events: the four kinds; a force mismatch is one of them; an unknown kind is refused',
      set(C.EVENT_KINDS) == {'new_object', 'object_update', 'camera_moved', 'force_mismatch'} and e['subject'] == 'arm:j2')
try:
    C.event('vibes', 'x', 0, '')
    bad = False
except ValueError:
    bad = True
check('an unknown event kind is refused', bad)
check('the divergence monitor reads joint state too (force events need it)',
      'joint_state' in C.KINDS['twin.divergence_monitor'][0])

print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
