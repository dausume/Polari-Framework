"""Selftest of arm_reach (needs mujoco; host without it: the pure parts only). A small 6-joint arm is written here, so
the test does not depend on any downloaded model.

    python -m materialsScience.selftest_arm_reach
"""
import json
import os
import tempfile

import numpy as np

from materialsScience import arm_reach as A

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


JOBS = [
    {'step': 'u/1', 'unit': 'u', 'part': 'a', 'direction': [0, 0, -1], 'mass_kg': 0.02,
     'placed': {'pos_mm': [200, 0, 50], 'rot': None}},
    {'step': 'u/2', 'unit': 'u', 'part': 'b', 'direction': [-1, 0, 0], 'mass_kg': 0.131,
     'placed': {'pos_mm': [250, 50, 60], 'rot': None}},
    {'step': 'v/1', 'unit': 'v', 'part': 'c', 'direction': None, 'mass_kg': None,
     'placed': {'pos_mm': [0, 0, 0], 'rot': None}},
]
T = A.targets_of(JOBS)
check('targets: grouped by unit, mm -> m; a downward insertion is one approach, a sideways one adds from-above, '
      'no direction gives from-above only',
      sorted(T) == ['u', 'v'] and np.allclose(T['u'][0]['p'], [0.2, 0, 0.05])
      and [n for n, _ in T['u'][0]['approaches']] == ['along-insertion']
      and [n for n, _ in T['u'][1]['approaches']] == ['along-insertion', 'from-above']
      and [n for n, _ in T['v'][0]['approaches']] == ['from-above'], T)
B = A._bases(T['u'], None)
k = A.KNOBS
check('base search covers every ring x angle x height, each base facing the targets\' centre',
      len(B) == len(k['base_ring_radii_mm']['value']) * k['base_ring_angles']['value'] * len(k['base_dz_mm']['value'])
      and all(abs(np.arctan2(*(np.array([0.225, 0.025]) - b['xyz'][:2])[::-1]) - b['yaw']) < 1e-9 for b in B))
b = {'xyz': np.array([1.0, 2.0, 0.5]), 'yaw': np.pi / 2}
check('world -> base frame: a point in front of a base yawed +90 deg is on its +x',
      np.allclose(A._to_base(b, [1.0, 2.3, 0.5]), [0.3, 0, 0]) and np.allclose(A._to_base(b, [0, 1, 0], True), [1, 0, 0]))
check('every knob states its basis', all(v.get('basis') for v in A.KNOBS.values()))

try:
    import mujoco  # noqa: F401
except ImportError:
    mujoco = None
if mujoco is None:
    print('(mujoco not installed: arm checks skipped)')
else:
    XML = """<mujoco><compiler angle="radian"/><worldbody><geom name="floor" type="plane" size="1 1 0.1"/>
    <body name="b1" pos="0 0 0.1"><joint name="j1" axis="0 0 1" range="-3 3"/><geom type="capsule" fromto="0 0 -0.08 0 0 0" size="0.02" contype="0" conaffinity="0"/>
     <body name="b2"><joint name="j2" axis="0 1 0" range="-1.6 1.6"/><geom type="capsule" fromto="0 0 0 0 0 0.2" size="0.015"/>
      <body name="b3" pos="0 0 0.2"><joint name="j3" axis="0 1 0" range="-2.6 2.6"/><geom type="capsule" fromto="0 0 0 0.2 0 0" size="0.015"/>
       <body name="b4" pos="0.2 0 0"><joint name="j4" axis="1 0 0" range="-3 3"/><geom type="sphere" size="0.01" contype="0" conaffinity="0"/>
        <body name="b5"><joint name="j5" axis="0 1 0" range="-2 2"/><geom type="sphere" size="0.01" contype="0" conaffinity="0"/>
         <body name="b6"><joint name="j6" axis="1 0 0" range="-3 3"/><geom type="sphere" size="0.01" pos="0.03 0 0"/>
          <site name="tcp" pos="0.06 0 0"/></body></body></body></body></body></body></worldbody></mujoco>"""
    d = tempfile.mkdtemp()
    path = os.path.join(d, 'arm.xml')
    open(path, 'w').write(XML)
    arm = A.Arm(path, floor_geom='floor')
    check('tool axis is derived from the model: last joint anchor -> TCP is the TCP frame\'s +x here',
          np.allclose(arm.axis_local, [1, 0, 0], atol=1e-9), arm.axis_local)
    check('reach sphere (derived by sampling) is no larger than the link lengths allow (0.2 + 0.2 + 0.06 m + margin)',
          0.40 < arm.max_reach <= 0.46 + 0.006, arm.max_reach)
    rng = np.random.default_rng(3)
    n = 0
    for _ in range(10):
        q0 = rng.uniform(arm.lo, arm.hi)
        p, R = arm.fk(q0)
        q, pe, ae = arm.ik(p, R @ arm.axis_local, rng=rng)
        n += q is not None and pe < 1e-4
    check('IK finds every pose that forward kinematics produced (10/10, within the knob tolerances)', n == 10, n)
    check('a target outside the reach sphere is refused without iterating', arm.ik(np.array([1.0, 0, 0.1]), A.DOWN)[0] is None)
    q, _, _ = arm.ik(np.array([0.3, 0.0, 0.05]), A.DOWN)
    check('a reachable top-down target near the floor is solved, and the arm clears the floor there', q is not None
          and arm.floor_contact(q) is False)
    check('a pose with the forearm through the mounting plane is reported as floor contact',
          arm.floor_contact(np.array([0, 1.6, 0.0, 0, 0, 0])) is True)
    r = A.check_unit(arm, T['u'], max_bases=40)
    check('check_unit reports targets, the best base and a cover that only lists reached steps',
          r['targets'] == 2 and r['best_base'] is not None and set(sum((c['reached'] for c in r['cover']), [])) <= {'u/1', 'u/2'}
          and r['heaviest_kg'] == 0.131 and json.dumps(r, default=str), r)

print('%d/%d checks passed' % (sum(ok), len(ok)))
raise SystemExit(0 if all(ok) else 1)
