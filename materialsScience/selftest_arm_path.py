"""Selftest of arm_path (the model part needs mujoco; a host without it runs the pure part and says so). The arm is
written here, a three-link arm in a plane, so the test depends on no downloaded model.

    python -m materialsScience.selftest_arm_path
"""
import math
import os
import sys
import tempfile

import numpy as np

from materialsScience import arm_path as AP

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    return ''


pts, s = AP.polyline([[0, 0, 0], [0.1, 0, 0], [0.1, 0.05, 0]], 0.03)
check('polyline: 0.10 m then 0.05 m at 0.03 m spacing at most: four equal steps of 0.025 m and two of 0.025 m, corners kept, '
      'lengths along the path up to 0.15 m; fewer than two points or no spacing is refused',
      len(pts) == 7 and np.allclose(pts[4], [0.1, 0, 0]) and abs(s[-1] - 0.15) < 1e-12 and np.allclose(np.diff(s), 0.025)
      and 'two points' in bad(lambda: AP.polyline([[0, 0, 0]], 0.01)) and 'spacing' in bad(lambda: AP.polyline([[0, 0, 0], [1, 0, 0]], 0)))

try:
    import mujoco  # noqa: F401
except ImportError:
    mujoco = None
if mujoco is None:
    print('(mujoco not installed: the model checks were skipped)')
else:
    from materialsScience.arm_reach import Arm
    # three links of 0.3, 0.25 and 0.1 m in the x-z plane, joint axes +y; the tool point at the end of the third
    XML = """<mujoco><compiler angle="radian"/><worldbody><body name="base">
     <body name="l1"><joint name="j1" axis="0 1 0" range="-3 3"/><geom type="capsule" fromto="0 0 0 0.3 0 0" size="0.01"/>
      <body name="l2" pos="0.3 0 0"><joint name="j2" axis="0 1 0" range="-3 3"/><geom type="capsule" fromto="0 0 0 0.25 0 0" size="0.01"/>
       <body name="l3" pos="0.25 0 0"><joint name="j3" axis="0 1 0" range="-3 3"/><geom type="capsule" fromto="0 0 0 0.1 0 0" size="0.01"/>
        <site name="tcp" pos="0.1 0 0"/></body></body></body></body></worldbody></mujoco>"""
    path = os.path.join(tempfile.mkdtemp(), 'arm.xml')
    open(path, 'w').write(XML)
    arm = Arm(path, joints=['j1', 'j2', 'j3'])
    q0 = np.array([-0.6, 1.2, -0.6])                 # elbow bent, the third link level: tool axis along +x
    p0, _ = arm.fk(q0)
    line, _s = AP.polyline([p0, p0 + [0.0, 0.0, 0.15], p0 + [-0.10, 0.0, 0.15]], 0.005)
    f = AP.follow(arm, q0, line, pos_tol_m=1e-5, axis_tol_rad=1e-4, max_joint_step_rad=0.2, iters=200)
    back = [arm.fk(np.array(q))[0] for q in f['poses']]
    lvl = [q[0] + q[1] + q[2] for q in f['poses']]
    check('follow: the tool point goes 0.15 m up and 0.10 m back, 50 steps, each pose solved from the one before: every pose '
          'puts the tool point on its path point (largest miss %.1e m), the third link stays level (the tool does not tip: '
          'the joint angles keep adding up to %.4f rad within %.1e), no joint turns more than %.3f rad in a step, and the '
          'length is 0.25 m' % (f['pos_err_m'], lvl[0], max(abs(v - lvl[0]) for v in lvl), max(np.abs(np.diff(np.array(f['poses']), axis=0)).max(axis=0))),
          len(f['poses']) == len(line) == 51 and max(float(np.linalg.norm(b - p)) for b, p in zip(back, line)) < 1e-5
          and max(abs(v - lvl[0]) for v in lvl) < 2e-4 and abs(f['length_m'] - 0.25) < 1e-12
          and np.allclose(f['net_rad'], np.array(f['poses'][-1]) - q0) and all(t >= abs(n) - 1e-12 for t, n in zip(f['turned_rad'], f['net_rad'])), f['pos_err_m'])
    far, _s = AP.polyline([p0, p0 + [0.5, 0.0, 0.0]], 0.005)
    check('refused with where and why: a path that leaves the arm\'s reach (the point it stops at is named; with joints allowed '
          '0.2 rad a step it is refused earlier, where the elbow straightens and would have to whip round), a path that does '
          'not start where the tool point is, a step limit so small the arm would have to jump, a tolerance not stated',
          'is not reached' in bad(lambda: AP.follow(arm, q0, far, 1e-5, 1e-4, 3.0, 200))
          and 'j2 would turn' in bad(lambda: AP.follow(arm, q0, far, 1e-5, 1e-4, 0.2, 200))
          and 'starts' in bad(lambda: AP.follow(arm, q0, line + [0.01, 0, 0], 1e-5, 1e-4, 0.2, 200))
          and 'cannot pass here' in bad(lambda: AP.follow(arm, q0, line, 1e-5, 1e-4, 1e-4, 200))
          and 'pos_tol_m' in bad(lambda: AP.follow(arm, q0, line, None, 1e-4, 0.2, 200)))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
