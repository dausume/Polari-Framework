"""Selftest of assembly_orchestrator (ao-1 regions / level-0 screen, ao-2 composite contracts). Host only, pure.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.assembly_orchestrator_selftest"""
import math
import sys

import numpy as np

from assembly_orchestrator.custom import ao_cameras as K
from assembly_orchestrator.custom import ao_composite as C
from assembly_orchestrator.custom import ao_obsfield as O
from assembly_orchestrator.custom import ao_paired as P
from assembly_orchestrator.custom import ao_regions as R
from assembly_orchestrator.custom import ao_simreal as S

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
# an independent review (2026-12-30): a NaN or negative latency passed the loop-time rung (NaN passes every "over the
# period" test), and an error model whose values were NaN counted as complete
odd_lat = [float('nan'), -0.001]                                                       # seconds: selftest choice
r_lat = [C.check_composition([dict(c, latency_s=v) if c['name'] == 'pose' else c for c in full], period_s=0.1) for v in odd_lat]
odd_em = [('position_sigma_m', float('nan')), ('delay_s', -0.04), ('miss_rate', 1.5), ('mislabel_rate', float('nan'))]   # selftest choice
m_em = [C.error_model('odd', **dict({k: em[k] for k in ('position_sigma_m', 'rotation_sigma_rad', 'delay_s', 'miss_rate', 'mislabel_rate')},
                                     **{k: v}), basis=em['basis']) for k, v in odd_em]
c_em = [m_['complete'] for m_ in m_em]
check('a latency that is no number or below 0 is an error naming its component: %s; and an error model with a value that is no '
      'number, below 0 or a rate above 1 is not complete: %s (the measured one: complete %r)'
      % ('; '.join('pose at %r s -> ok %r, errors %r, latency %r' % (v, x['ok'], x['errors'], x['latency_s']) for v, x in zip(odd_lat, r_lat)),
         ', '.join('%s %r complete %r' % (k, m_[k], m_['complete']) for (k, _v), m_ in zip(odd_em, m_em)), em['complete']),
      all(x['ok'] is False and x['latency_s'] is None and any('pose' in e and 'latency' in e for e in x['errors']) for x in r_lat)
      and c_em == [False] * len(odd_em) and em['complete'] is True, (r_lat, c_em))

e = C.event('force_mismatch', 'arm:j2', 1.5, 'motor current 1.8 A against 1.1 A predicted', magnitude=0.7)
check('events: the four kinds; a force mismatch is one of them; an unknown kind is refused',
      set(C.EVENT_KINDS) == {'new_object', 'object_update', 'camera_moved', 'force_mismatch', 'alignment_mismatch'} and e['subject'] == 'arm:j2')
try:
    C.event('vibes', 'x', 0, '')
    bad = False
except ValueError:
    bad = True
check('an unknown event kind is refused', bad)
check('the divergence monitor reads joint state too (force events need it)',
      'joint_state' in C.KINDS['twin.divergence_monitor'][0])

# ---- cameras as real / sim pairs
v0 = K.view([0, 0, 1000], [0, 0, -1])
top = K.camera('top', 'fixed', v0, v0, 30, (200, 1500))
check('a camera pair that agrees: mismatch 0, matches', K.mismatch(top) == dict(position_mm=0.0, angle_deg=0.0)
      and K.matches(top, 1.0, 0.5) is True)
knocked = K.camera('top', 'fixed', K.view([3, 4, 1000], [0, 0, -1]), v0, 30, (200, 1500))
check('real camera 5 mm off its twin: over a 1 mm tolerance (a camera_moved event), within 10 mm',
      abs(K.mismatch(knocked)['position_mm'] - 5.0) < 1e-9 and K.matches(knocked, 1.0, 0.5) is False
      and K.matches(knocked, 10.0, 0.5) is True)
check('no tolerance given, or a camera not registered in the twin: unknown',
      K.matches(knocked, None, 0.5) is None and K.matches(K.camera('c', 'fixed', v0, None, 30, (1, 2)), 1, 1) is None)
check('view cone by hand: 500 mm off axis at 1000 mm is 26.6 deg (inside 30); 600 mm is 31.0 deg (outside)',
      K.sees(top, [500, 0, 0])['ok'] is True and K.sees(top, [600, 0, 0])['ok'] is False)
check('range: 100 mm below the lens is too near', K.sees(top, [0, 0, 900])['ok'] is False
      and 'range' in K.sees(top, [0, 0, 900])['why'])
check('line of sight: a 50 mm sphere on the ray blocks it; 60 mm aside it does not',
      K.sees(top, [0, 0, 0], [dict(center_mm=[0, 0, 500], r_mm=50)])['ok'] is False
      and K.sees(top, [0, 0, 0], [dict(center_mm=[60, 0, 500], r_mm=50)])['ok'] is True)
check('unknown range: unknown, not unseen', K.sees(K.camera('c', 'fixed', v0, v0, 30, None), [0, 0, 0])['ok'] is None)
try:
    K.camera('w', 'arm', v0, v0, 30, (1, 2))
    bad = False
except ValueError:
    bad = True
check('a moving mount must name its arm', bad)
pts = {'jig': [0, 0, 0], 'bin': [900, 0, 0]}
cov = K.coverage([top], pts)
check('coverage: the jig is watched, the bin is proven unwatched', cov['ok'] is False and cov['unwatched'] == ['bin']
      and cov['points']['jig']['seen_by'] == ['top'])
wrist = K.camera('wrist', 'arm', K.aim([900, 0, 300], [900, 0, 0]), K.aim([900, 0, 300], [900, 0, 0]), 30,
                 (100, 600), parent='a1', busy=True)
check('a busy arm camera over the bin is not counted on; idle it covers the bin',
      K.coverage([top, wrist], pts)['unwatched'] == ['bin']
      and K.coverage([top, dict(wrist, busy=False)], pts)['ok'] is True)
check('two views needed of the jig, one camera: unwatched', K.coverage([top], {'jig': ([0, 0, 0], 2)})['ok'] is False)
cands = K.camera_arm_views('cam', 'camarm', [900, -400, 200], 700, [900, 0, 0], 25, (300, 500))
check('a camera arm (reach 700 mm) has candidate views of the bin, all inside its reach and above nothing forbidden',
      len(cands) > 0 and all(np.linalg.norm(np.array(c['real']['position_mm']) - [900, -400, 200]) <= 700 + 1e-6
                             for c in cands), len(cands))
cw = K.cover_with([top], cands, pts)
check('adding camera-arm views covers the bin with ONE view (an arm holds one view at a time)',
      cw['coverage']['ok'] is True and len(cw['added']) == 1, cw['added'])
cw2 = K.cover_with([top], cands, {'jig': [0, 0, 0], 'bin': ([900, 0, 0], 2)})
check('two views of the bin from one camera arm: still short (it can only be in one place)',
      cw2['coverage']['ok'] is False and len(cw2['added']) == 1, cw2['coverage'])

# ---- simReal: purposeful faults, then scoring
bodies = [dict(id='plate', part_ref='plate-a', position_m=[0, 0, 0], r_m=0.05),
          dict(id='bolt', part_ref='bolt-m6', position_m=[0.2, 0, 0], r_m=0.01),
          dict(id='binpart', part_ref='nut-m6', position_m=[0.9, 0, 0], r_m=0.01)]
w0 = S.world(bodies, [top], loads={'arm:j2': 2.0, 'hoist:z': 50.0})
TH = dict(position_m=0.002, camera_position_mm=1.0, camera_angle_deg=0.5, load_ratio=0.15)
real, twin = S.pair(w0)
check('simReal and the twin start identical: no differences', S.differences(real, twin, TH)['differences'] == [])
fs = [S.fault('move_object', 'bolt', 1.0, by_m=[0.01, 0, 0]),
      S.fault('add_object', '', 2.0, body=dict(id='stray', part_ref='', position_m=[0.1, 0.1, 0], r_m=0.01)),
      S.fault('move_object', 'binpart', 3.0, by_m=[0, 0.02, 0]),
      S.fault('scale_load', 'arm:j2', 4.0, factor=1.4),
      S.fault('move_object', 'plate', 5.0, by_m=[0.001, 0, 0]),
      S.fault('swap_part', 'bolt', 6.0, part_ref='bolt-m8')]
for f in fs:
    S.inject(real, f)
check('the twin was not touched by any fault', twin['bodies']['bolt']['position_m'] == [0.2, 0, 0]
      and 'stray' not in twin['bodies'] and twin['loads']['arm:j2'] == 2.0)
d = S.differences(real, twin, TH)['differences']
check('ground truth: 5 differences over threshold (the 1 mm plate move is under the 2 mm threshold)',
      sorted((x['kind'], x['subject']) for x in d) == [
          ('force_mismatch', 'arm:j2'), ('new_object', 'stray'), ('object_update', 'binpart'),
          ('object_update', 'bolt'), ('object_update', 'bolt')], d)
rep = S.perfect_monitor(real, twin, TH, 7.0, measured_loads=('arm:j2',))
sc = S.score(fs, rep, real, twin, TH, measured_loads=('arm:j2',))
check('the reference monitor: catches what can be seen; the bin part (outside every camera) is a COVERAGE GAP, '
      'not a miss; the 1 mm move is below threshold',
      len(sc['caught']) == 4 and not sc['missed'] and [g['subject'] for g in sc['coverage_gaps']] == ['binpart']
      and [b['subject'] for b in sc['below_threshold']] == ['plate'] and sc['rates']['caught_of_observable'] == 1.0,
      sc)
check('delays are report time minus fault time (worst 6 s here)', sc['rates']['worst_delay_s'] == 6.0)
real2, twin2 = S.pair(w0)
for f in fs:
    S.inject(real2, f)
real2['cameras']['wrist'] = dict(wrist, busy=False)
twin2['cameras']['wrist'] = dict(wrist, busy=False)
sc2 = S.score(fs, S.perfect_monitor(real2, twin2, TH, 7.0, ('arm:j2',)), real2, twin2, TH, ('arm:j2',))
check('with an idle arm camera over the bin the gap closes: 5 caught, no gap',
      len(sc2['caught']) == 5 and not sc2['coverage_gaps'], sc2)
weak = [r for r in rep if r['kind'] != 'new_object'] + [C.event('object_update', 'plate', 7.5, 'noise')]
sc3 = S.score(fs, weak, real, twin, TH, measured_loads=('arm:j2',),
              responses={0: 'stop', 1: 'continue', 2: 'rescan', 3: 'rescan'})
check('a weaker monitor: the stray object is a MISS (it was observable), and its report of the plate is a false alarm',
      [m['subject'] for m in sc3['missed']] == ['stray'] and len(sc3['false_alarms']) == 1
      and abs(sc3['rates']['caught_of_observable'] - 0.75) < 1e-9, sc3)
check('responses: a stronger response passes, "continue" after an object update fails',
      sc3['rates']['response_ok'] is not None and 0 < sc3['rates']['response_ok'] < 1, sc3['caught'])
sc4 = S.score(fs, S.perfect_monitor(real, twin, TH, 7.0, measured_loads=()), real, twin, TH, measured_loads=())
check('if the arm drive\'s load is not measured, the force fault is a coverage gap, not a miss',
      'arm:j2' in [g['subject'] for g in sc4['coverage_gaps']] and not sc4['missed'], sc4)
sc5 = S.score(fs, [], real, twin, dict(TH, position_m=None))
check('no position threshold: moves cannot be judged, and that is said', len(sc5['unjudged']) == 3, sc5['unjudged'])
real3, twin3 = S.pair(w0)
S.inject(real3, S.fault('shift_camera', 'top', 1.0, by_mm=[3, 4, 0]))
d3 = S.differences(real3, twin3, TH)['differences']
check('a knocked camera: one camera_moved difference of 5 mm, observable because it still sees known bodies',
      len(d3) == 1 and d3[0]['kind'] == 'camera_moved' and abs(d3[0]['magnitude']['position_mm'] - 5) < 1e-9
      and S.observable(d3[0], real3)[0] is True, d3)
try:
    S.fault('gremlin', 'x', 0)
    bad = False
except ValueError:
    bad = True
check('an unknown fault kind is refused; every fault maps to an event kind', bad
      and set(S.FAULTS.values()) == set(C.EVENT_KINDS))

# ---- experiments: camera mixes and thresholds are found by running scenarios
moves = [S.fault('move_object', 'bolt', 1.0, by_m=[0.003, 0, 0]), S.fault('move_object', 'binpart', 2.0, by_m=[0, 0.02, 0])]
rows = S.experiment(bodies, {'arm:j2': 2.0}, {'top only': [top], 'top + idle wrist': [top, dict(wrist, busy=False)]},
                    {'2 mm': TH, '5 mm': dict(TH, position_m=0.005)}, {'two moves': moves})
tab = {(r['cameras'], r['thresholds']): r for r in rows}
check('experiment: 2 camera sets x 2 thresholds x 1 fault set = 4 rows, all kept', len(rows) == 4)
check('top only, 2 mm: the 3 mm bolt move is caught, the bin move is a coverage gap',
      tab[('top only', '2 mm')]['caught'] == 1 and tab[('top only', '2 mm')]['coverage_gaps'] == ['binpart'])
check('adding the wrist camera closes the gap (2 caught)', tab[('top + idle wrist', '2 mm')]['caught'] == 2
      and not tab[('top + idle wrist', '2 mm')]['coverage_gaps'])
check('at a 5 mm threshold the 3 mm bolt move goes unreported: the error an agent must then tolerate',
      tab[('top + idle wrist', '5 mm')]['below_threshold'] == ['bolt'] and tab[('top + idle wrist', '5 mm')]['caught'] == 1)

# ---- the observational vector field
T30 = math.tan(math.radians(30))
c1 = K.camera('c1', 'fixed', K.aim([0, 0, 1000], [0, 0, 0]), K.aim([0, 0, 1000], [0, 0, 0]), 30, (100, 2000),
              pixels_across=1000)
c2 = K.camera('c2', 'fixed', K.aim([1000, 0, 0], [0, 0, 0]), K.aim([1000, 0, 0], [0, 0, 0]), 30, (100, 2000),
              pixels_across=1000)
f1 = O.vectors_at([c1], [0, 0, 0])['vectors']
rho = 1000 / (2 * 1000 * T30)
check('one vector per observing camera: direction to the camera, rho = 1000 px / (2 x 1000 mm x tan 30) = 0.866 px/mm',
      len(f1) == 1 and np.allclose(f1[0]['v'], [0, 0, 1]) and abs(f1[0]['rho_px_per_mm'] - rho) < 1e-12)
check('obs-detect, one camera: across its line of sight 1 px is 1 / rho = 1.155 mm; along it nothing (inf)',
      abs(O.detectable_mm(f1, 1.0, [1, 0, 0])['delta_mm'] - 1 / rho) < 1e-9
      and math.isinf(O.detectable_mm(f1, 1.0, [0, 0, 1])['delta_mm']))
w1 = O.detectable_mm(f1, 1.0)
check('obs-worst, one camera: infinite, and the blind direction is its line of sight',
      math.isinf(w1['delta_mm']) and abs(abs(w1['direction'][2]) - 1) < 1e-9)
f2 = O.vectors_at([c1, c2], [0, 0, 0])['vectors']
w2 = O.detectable_mm(f2, 1.0)
check('two cameras at 90 deg: eigenvalues rho^2, rho^2, 2 rho^2 by hand; worst direction detects 1 / rho = 1.155 mm',
      np.allclose(w2['eigenvalues'], [rho ** 2, rho ** 2, 2 * rho ** 2]) and abs(w2['delta_mm'] - 1 / rho) < 1e-9, w2)
check('the direction both see (y) is better: 1 / (rho sqrt 2) = 0.816 mm',
      abs(O.detectable_mm(f2, 1.0, [0, 1, 0])['delta_mm'] - 1 / (rho * math.sqrt(2))) < 1e-9)
check('twice as far: half the resolution', abs(
    O.vectors_at([c1], [0, 0, -1000])['vectors'][0]['rho_px_per_mm'] - rho / 2) < 1e-12)
check('the field is empty where no camera looks, and behind an obstacle',
      O.vectors_at([c1], [900, 0, 0])['vectors'] == []
      and O.vectors_at([c1], [0, 0, 0], [dict(center_mm=[0, 0, 500], r_mm=50)])['vectors'] == [])
check('obs-surface: a patch facing c1 gets rho; tilted 60 deg gets rho / 2; facing away gets 0',
      abs(O.surface_quality(f1, [0, 0, 1])['px_per_mm'] - rho) < 1e-12
      and abs(O.surface_quality(f1, [math.sin(math.radians(60)), 0, 0.5])['px_per_mm'] - rho / 2) < 1e-9
      and O.surface_quality(f1, [0, 0, -1])['px_per_mm'] == 0.0)
refs = {
    'jig face': O.reference([0, 0, 0], need_mm=2.0),
    'jig depth': O.reference([0, 0, 0], need_mm=2.0, direction=[0, 0, 1]),
    'under shelf': O.reference([900, 0, -50], need_mm=2.0, accept_gap='parts there are fixed by screws'),
    'label': O.reference([0, 0, 0], normal=[0, 0, 1], need_px_per_mm=0.5),
    'report only': O.reference([0, 0, 0]),
}
ev = O.evaluate([c1, c2], refs, k_px=1.0)
check('two cameras: jig ok in every direction (1.155 mm < 2 mm); the label resolved',
      ev['references']['jig face']['verdict'] == 'ok' and ev['references']['label']['verdict'] == 'ok'
      and abs(ev['references']['label']['surface_px_per_mm'] - rho) < 1e-12, ev['references']['jig face'])
check('a gap with a stated reason is an ACCEPTED gap, listed apart; overall ok stays True',
      ev['references']['under shelf']['verdict'] == 'accepted gap' and ev['accepted'] == ['under shelf']
      and ev['ok'] is True, ev['references']['under shelf'])
ev1 = O.evaluate([c1], refs, k_px=1.0)
check('one camera: depth at the jig is a gap (nothing detectable along its line of sight), and so is the worst case',
      ev1['references']['jig depth']['verdict'] == 'gap' and 'jig face' in ev1['gaps'] and ev1['ok'] is False,
      ev1['gaps'])
check('every result carries the equations that judged it, as text an agent can read',
      set(ev['references']['label']['equations']) == {'obs-info', 'obs-worst', 'obs-surface'}
      and 'rho_i^2' in ev['references']['jig face']['equations']['obs-info']
      and set(ev['references']['jig depth']['equations']) == {'obs-info', 'obs-detect'})
check('k not measured: a requirement cannot be judged (unknown), a report-only reference is still ok',
      O.evaluate([c1, c2], refs, k_px=None)['references']['jig face']['verdict'] is None
      and O.evaluate([c1, c2], refs, k_px=None)['references']['report only']['verdict'] == 'ok')
nopix = K.camera('c3', 'fixed', K.aim([1000, 0, 0], [0, 0, 0]), K.aim([1000, 0, 0], [0, 0, 0]), 30, (100, 2000))
check('a camera with no pixel count: a shortfall becomes unknown (it might close it), never a silent gap or pass',
      O.evaluate([c1, nopix], refs, k_px=1.0)['references']['jig depth']['verdict'] is None)
sm = O.sample([c1, c2], [-100, 0, 0], [100, 0, 0], 100, 1.0)
check('sampling the air on a grid: 3 points, two vectors at each, finite detectability',
      len(sm['points']) == 3 and sm['n_vectors'] == [2, 2, 2] and all(math.isfinite(d) for d in sm['delta_mm']), sm)

# ---- known objects act on the field
occ = O.occluders({'crate': dict(position_m=[0, 0, 0.5], r_m=0.05), 'bar': dict(spheres=[
    dict(center_mm=[500, 0, 0], r_mm=40), dict(center_mm=[500, 80, 0], r_mm=40)])})
check('the twin\'s bodies become occluding spheres, each with its owner',
      [o['owner'] for o in occ] == ['crate', 'bar', 'bar'] and occ[0]['center_mm'] == [0, 0, 500] and occ[0]['r_mm'] == 50)
check('skip leaves a body out', [o['owner'] for o in O.occluders({'a': dict(position_m=[0, 0, 0], r_m=0.1)}, skip=('a',))] == [])
fo = O.vectors_at([c1, c2], [0, 0, 0], occ)['vectors']
check('a crate under c1 and a bar in front of c2: both vectors are removed from the air at the jig', fo == [])
jig = {'jig': O.reference([0, 0, 0], need_mm=2.0)}
clear = {'crate': dict(position_m=[0.4, 0.4, 0.5], r_m=0.05)}
link = {'crate': dict(position_m=[0.4, 0.4, 0.5], r_m=0.05), 'arm link': dict(position_m=[0, 0, 0.5], r_m=0.05)}
oa = O.over_action([c1, c2], jig, [dict(name='approach', bodies=clear), dict(name='over the jig', bodies=link),
                                    dict(name='retreat', bodies=clear)], k_px=1.0)
check('over an action: the arm link shadows c1 only while it is over the jig; the jig is judged by that worst '
      'frame (depth lost, a gap), with every frame kept',
      oa['references']['jig']['worst_frame'] == 'over the jig' and oa['references']['jig']['verdict'] == 'gap'
      and [r['verdict'] for r in oa['references']['jig']['per_frame']] == ['ok', 'gap', 'ok']
      and oa['references']['jig']['per_frame'][1]['cameras'] == ['c2'], oa)
oa2 = O.over_action([c1, c2], {'jig': O.reference([0, 0, 0], need_mm=2.0,
                                                  accept_gap='the arm holds the part there; drive current watches it')},
                    [dict(name='approach', bodies=clear), dict(name='over the jig', bodies=link)], k_px=1.0)
check('the same shadow, accepted with its reason: an accepted gap, overall ok', oa2['ok'] is True
      and oa2['accepted'] == ['jig'])

# ---- sim vs real baked into the objects
bolt = P.twin_of('body', 'bolt', dict(part_ref='bolt-m6', position_m=[0.2, 0, 0], r_m=0.01), dict(position_m=0.002))
j2 = P.twin_of('load', 'arm:j2', 2.0, dict(ratio=0.15))
camo = P.twin_of('camera', 'top', v0, dict(position_mm=1.0, angle_deg=0.5),
                 meta=dict(camera=K.camera('top', 'fixed', v0, v0, 30, (200, 1500))))
sp = P.space([bolt, j2, camo], 'simreal')
c0 = P.check(sp)
check('one object, two sides: a fresh simReal space agrees everywhere, every object confirmed, no event',
      c0['events'] == [] and sorted(c0['confirmed']) == ['arm:j2', 'bolt', 'top'])
P.set_real(sp, 'bolt', dict(part_ref='bolt-m6', position_m=[0.21, 0, 0], r_m=0.01))
P.set_real(sp, 'stray', dict(part_ref='', position_m=[0.1, 0.1, 0], r_m=0.01), kind='body')
P.set_real(sp, 'arm:j2', 2.8)
sp['time_s'] = 3.0
av = P.agent_view(sp)
check('the agent view holds the SIM side only: the bolt where the twin says, no stray, the predicted load; and how '
      'long since each was confirmed', av['bolt']['value']['position_m'] == [0.2, 0, 0] and 'stray' not in av
      and av['arm:j2']['value'] == 2.0 and av['bolt']['age_s'] == 3.0
      and not any('real' in v for v in av.values()), av)
check('the sensor side holds the REAL side: the moved bolt and the stray',
      P.sensor_side(sp)['bolt']['value']['position_m'] == [0.21, 0, 0] and 'stray' in P.sensor_side(sp))
c1_ = P.check(sp)
check('check: three events from the objects themselves (bolt moved 10 mm, a new object, load 40 % over), the camera '
      'still confirmed', sorted((e['kind'], e['subject']) for e in c1_['events']) == [
          ('force_mismatch', 'arm:j2'), ('new_object', 'stray'), ('object_update', 'bolt')]
      and c1_['confirmed'] == ['top'] and sp['objects']['bolt']['last_event']['kind'] == 'object_update', c1_)
P.correct(sp, 'bolt')
P.correct(sp, 'stray')
c2_ = P.check(sp)
check('correct: the twin takes reality for the bolt and now holds the stray; only the load event remains',
      [e['subject'] for e in c2_['events']] == ['arm:j2'] and P.agent_view(sp)['bolt']['value']['position_m'] == [0.21, 0, 0]
      and 'stray' in P.agent_view(sp) and P.agent_view(sp)['bolt']['age_s'] == 0.0)
P.set_real(sp, 'bolt', dict(part_ref='bolt-m6', position_m=[0.211, 0, 0], r_m=0.01))
check('a 1 mm move under the 2 mm tolerance: still aligned (the error an agent tolerates)', P.aligned(sp['objects']['bolt'])[0] is True)
P.set_real(sp, 'bolt', None)
check('absence is a value: real None = removed from reality, an object_update', P.aligned(sp['objects']['bolt'])[:2] == (False, 'object_update'))
hw = P.space([P.paired('body', 'bolt', dict(part_ref='bolt-m6', position_m=[0.2, 0, 0])),
              P.paired('load', 'arm:j2', 2.0, tolerance=dict(ratio=0.15))], 'hardware')
try:
    P.set_real(hw, 'bolt', None)
    bad = False
except PermissionError:
    bad = True
check('on hardware a fault cannot be injected: the real side is not ours to set', bad)
ch = P.check(hw)
check('on hardware before any measurement: the real side is unknown, not assumed equal and not an event',
      ch['unknown'] == ['bolt', 'arm:j2'] and ch['events'] == [] and ch['confirmed'] == [] and P.sensor_side(hw) == {})
try:
    P.correct(hw, 'bolt')
    bad = False
except ValueError:
    bad = True
check('the twin is never corrected toward an unmeasured real side', bad)
P.measure(hw, 'arm:j2', 2.1)
P.measure(hw, 'tool', dict(part_ref='', position_m=[0, 0.3, 0]), kind='body')
ch = P.check(hw)
check('hardware after measuring: the load agrees (5 % under 15 %), a thing the twin does not hold is a new object; '
      'the same code as simReal', ch['confirmed'] == ['arm:j2'] and [(e['kind'], e['subject']) for e in ch['events']] == [
          ('new_object', 'tool')] and ch['unknown'] == ['bolt'], ch)
check('a difference with no tolerance is unjudged, never silently equal',
      P.aligned(P.paired('load', 'x', 2.0, 2.5))[0] is None)
sp2 = P.space([bolt, j2, camo, P.twin_of('body', 'plate', dict(part_ref='plate-a', position_m=[0, 0, 0], r_m=0.05),
                                         dict(position_m=0.002))], 'simreal')
P.set_real(sp2, 'bolt', dict(part_ref='bolt-m6', position_m=[0.21, 0, 0], r_m=0.01))
rw, tw = P.split(sp2)
dd = S.differences(rw, tw, TH)['differences']
check('split gives ao_simreal\'s two worlds, so its scoring runs on paired objects: the same single difference',
      [(x['kind'], x['subject']) for x in dd] == [('object_update', 'bolt')]
      and tw['bodies']['bolt']['position_m'] == [0.2, 0, 0] and rw['bodies']['bolt']['position_m'] == [0.21, 0, 0], dd)

# ---- a laser check with a number that is not a number (ao_lasers)
from assembly_orchestrator.custom import ao_lasers as L
nan = float('nan')
snr = L.sensor('s1', [1000.0, 0.0, 0.0], [-1, 0, 0], 2.0, 10.0)      # selftest choice: 1 m along x, a 2 mm aperture, 10 deg
good = L.aim([0.0, 0.0, 0.0], snr)
nan_view = K.view([0.0, nan, 0.0], [1.0, 0.0, 0.0])
nan_axis = dict(good, axis=[1.0, nan, 0.0])
nan_snr = dict(snr, position_mm=[1000.0, nan, 0.0])                   # built by hand: sensor() itself refuses it (below)


def refused(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    return ''


casts = [L.cast(v, s_) for v, s_ in ((nan_view, snr), (nan_axis, snr), (good, nan_snr))]
v_lit = L.validate(L.check('c-nan', L.laser('l', 'arm1', real=good, sim=nan_view), snr), True, 0.0)
check('a NaN in a laser pose, its direction or a sensor position is never cast lit: %s (the aimed beam is lit: %s); a sensor '
      'at a NaN position or with a NaN normal is refused (%r); and a twin pose of NaN against a lit real sensor proves '
      'nothing about alignment (agree %s, proves %r)'
      % (' / '.join('lit %s' % c_['lit'] for c_ in casts), L.cast(good, snr)['lit'],
         refused(lambda: L.sensor('s2', [1000.0, nan, 0.0], [-1, 0, 0], 2.0, 10.0)), v_lit['agree'], v_lit['proves']),
      L.cast(good, snr)['lit'] is True and all(c_['lit'] is False and 'finite' in c_['why'] for c_ in casts)
      and 'finite' in refused(lambda: L.sensor('s2', [1000.0, nan, 0.0], [-1, 0, 0], 2.0, 10.0))
      and 'finite' in refused(lambda: L.sensor('s3', [1000.0, 0.0, 0.0], [-1, nan, 0], 2.0, 10.0))
      and v_lit['agree'] is False and v_lit['proves'] == '', (casts, v_lit))

# ---- bolt groups that are not symmetric; numbers that are not numbers; names used twice (ao_surfaces)
from assembly_orchestrator.custom import ao_surfaces as SF
sf_fl = SF.surface('floor', [0, 0, 0], [1, 0, 0], [0, 1, 0], 10, 10, 50, 'threaded', bolt_tension_n=1000, bolt_shear_n=1000,
                   basis='selftest choice')                           # 50 mm pitch, 1 kN a bolt: selftest choices


def sf_load(name, pattern, force, moment, srf=sf_fl):
    p = SF.layout([srf], [SF.mount(name, 'jig', srf['name'], (2, 2), pattern)])['placed'][name]
    return p, SF.bolt_loads(srf, p, force, moment)


def sf_balance(p, r):
    """What the returned tensions carry, from the bolts and their positions: (sum t, sum t b, -sum t a)."""
    P_ = np.asarray(p['positions_mm'], float) / 1000.0
    a_, b_ = (P_ - P_.mean(0)) @ [1, 0, 0], (P_ - P_.mean(0)) @ [0, 1, 0]
    t_ = np.array([x['tension_n'] for x in r['bolts']])
    return float(t_.sum()), float(t_ @ b_), float(-(t_ @ a_)), a_, b_


diag = np.array([1.0, 1.0, 0.0]) / math.sqrt(2)
_, sf_slant = sf_load('slant', [(0, 0), (1, 1), (2, 2)], [0, 0, 0], (200 * diag).tolist())   # 200 N m: selftest choice
p_L, sf_L = sf_load('L', [(0, 0), (1, 0), (2, 0), (0, 1), (0, 2)], [0, 0, 0], [10.0, 0, 0])
L_sum, L_mu, L_mv, a_L, b_L = sf_balance(p_L, sf_L)
# an independent solve: tensions t = c0 + c1 a + c2 b with sum t = 0, sum t a = -Mv = 0, sum t b = Mu = 10
A_L = np.array([[len(a_L), a_L.sum(), b_L.sum()], [a_L.sum(), a_L @ a_L, a_L @ b_L], [b_L.sum(), a_L @ b_L, b_L @ b_L]])
c_L = np.linalg.solve(A_L, [0.0, 0.0, 10.0])
L_ind = float(max(c_L[0] + c_L[1] * a_L + c_L[2] * b_L))
check('bolts on one slanted line cannot carry a moment across it (verdict %r, worst %s); an L pattern under 10 N m about u '
      'gets tensions in balance (sum %.2g N, about u %.3f N m, about v %.3g N m) and its worst bolt is %.1f N where an '
      'independent rigid-plate solve gives %.1f N'
      % (sf_slant['verdict'], sf_slant['worst_tension_n'], L_sum, L_mu, L_mv, sf_L['worst_tension_n'], L_ind),
      sf_slant['verdict'] == 'cannot' and sf_slant['bolts'] == [] and sf_L['verdict'] == 'ok'
      and abs(L_sum) < 1e-9 and abs(L_mu - 10.0) < 1e-9 and abs(L_mv) < 1e-9 and abs(sf_L['worst_tension_n'] - L_ind) < 1e-6,
      (sf_slant, sf_L))
sym_F, sym_M = [0, 0, 300.0], [40.0, -25.0, 0]                       # selftest choices: a pull, moments about u and v
p_s, sf_s = sf_load('rect', [(0, 0), (3, 0), (0, 1), (3, 1), (0, 2), (3, 2)], sym_F, sym_M)
_, _, _, a_s, b_s = sf_balance(p_s, sf_s)
old_t = [sym_F[2] / 6 + sym_M[0] * b_s[k] / float(b_s @ b_s) - sym_M[1] * a_s[k] / float(a_s @ a_s) for k in range(6)]
sym_diff = max(abs(x['tension_n'] - o) for x, o in zip(sf_s['bolts'], old_t))
p_u, sf_uv = sf_load('row', [(0, 0), (1, 0), (2, 0)], [0, 0, 0], [0, 30.0, 0])    # 30 N m about v: selftest choice
_, sf_uu = sf_load('row', [(0, 0), (1, 0), (2, 0)], [0, 0, 0], [30.0, 0, 0])
_, row_mu, row_mv, _, _ = sf_balance(p_u, sf_uv)
check('a symmetric pattern gives what the old closed form gave (largest difference %.2g N of %.1f N worst); a line of bolts '
      'along u still carries a moment about v (verdict %r, %.1f N worst, %.3g N m about v carried) and still cannot carry '
      'one about u (%r)' % (sym_diff, sf_s['worst_tension_n'], sf_uv['verdict'], sf_uv['worst_tension_n'], row_mv, sf_uu['verdict']),
      sym_diff < 1e-9 and sf_s['verdict'] == 'ok' and sf_uv['verdict'] == 'ok' and abs(row_mv - 30.0) < 1e-9
      and abs(row_mu) < 1e-9 and abs(sf_uv['worst_tension_n'] - 300.0) < 1e-6 and sf_uu['verdict'] == 'cannot',
      (sf_s, sf_uv, sf_uu))

inf = float('inf')
sf_kw = dict(name='w', origin_mm=[0, 0, 0], u=[1, 0, 0], v=[0, 1, 0], cols=3, rows=3, pitch_mm=50, hole_kind='threaded')
sf_bad = [refused(lambda kw=kw: SF.surface(**dict(sf_kw, **kw))) for kw in (
    dict(u=[nan, 0, 0]), dict(v=[0, nan, 0]), dict(origin_mm=[nan, 0, 0]), dict(pitch_mm=nan), dict(pitch_mm=inf),
    dict(bolt_tension_n=nan), dict(bolt_shear_n=nan), dict(bolt_tension_n=inf))]
_, sf_nf = sf_load('L', [(0, 0), (1, 0)], [0, 0, nan], [0, 0, 0])
_, sf_nm = sf_load('L', [(0, 0), (1, 0)], [0, 0, 0], [nan, 0, 0])
sf_one = SF.cell('c', [sf_fl], [SF.mount('arm1', 'arm', 'floor', (0, 0), [(0, 0)]), SF.mount('j1', 'jig', 'floor', (5, 5), [(0, 0)])])
sf_okarm, sf_okjig = dict(shoulder_offset_mm=100, r_out_mm=500), dict(size_mm=[100, 100, 50])     # selftest choices
sf_badfig = [refused(lambda a=a, f=f: SF.elements(sf_one, arms={'arm1': a}, fixtures={'j1': f})) for a, f in (
    (dict(sf_okarm, shoulder_offset_mm=nan), sf_okjig), (dict(sf_okarm, r_out_mm=nan), sf_okjig),
    (dict(sf_okarm, pitch_rating_nm=nan), sf_okjig), (sf_okarm, dict(size_mm=[100, nan, 50])))]
check('a NaN or infinite surface figure is refused (%d of 8: direction u, v, origin, pitch NaN and inf, allowances); a NaN '
      'force or moment on a mount is verdict %r / %r, never ok; a NaN arm figure or fixture size is refused (%d of 4)'
      % (sum(1 for x in sf_bad if x), sf_nf['verdict'], sf_nm['verdict'], sum(1 for x in sf_badfig if 'finite' in x)),
      all(sf_bad) and sf_nf['verdict'] == 'unknown' and sf_nm['verdict'] == 'unknown' and sf_nf['worst_tension_n'] is None
      and all('finite' in x for x in sf_badfig), (sf_bad, sf_nf, sf_nm, sf_badfig))

sf_wall = SF.surface('floor', [0, 0, 500], [1, 0, 0], [0, 0, 1], 10, 10, 50, 'threaded')     # a wall that took the floor's name
sf_two = [SF.mount('arm1', 'arm', 'floor', (0, 0), [(0, 0), (1, 0)]), SF.mount('arm2', 'arm', 'floor', (3, 0), [(0, 0), (1, 0)])]
sf_same = refused(lambda: SF.layout([sf_fl, sf_wall], sf_two))
sf_twice = refused(lambda: SF.layout([sf_fl], [SF.mount('arm1', 'arm', 'floor', (0, 0), [(0, 0)]),
                                               SF.mount('arm1', 'arm', 'floor', (5, 5), [(0, 0)])]))
sf_stray = refused(lambda: SF.elements(sf_one, arms={'arm1': sf_okarm, 'arm9': sf_okarm, 'j1': sf_okarm}, fixtures={'j1': sf_okjig}))
check('two surfaces with one name are refused (%r); two mounts with one name are refused (%r); figures of the wrong kind for a '
      'mount the cell has are refused, while figures for a name it does not have are left alone, since one set serves several '
      'cells (%r)' % (sf_same, sf_twice, sf_stray),
      'two surfaces share a name' in sf_same and 'two mounts share a name' in sf_twice
      and 'arm9' not in sf_stray and 'j1' in sf_stray and 'another kind' in sf_stray, (sf_same, sf_twice, sf_stray))

print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
