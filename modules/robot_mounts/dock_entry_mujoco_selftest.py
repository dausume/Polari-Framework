"""Selftest of robot_mounts.custom.dock_entry: econ's two-lug nose finds its way into the cone dock. NEEDS MUJOCO (skipped, and said so, without it).
Arm stiffness, push and friction are swept, not known.  From modules/: PYTHONPATH=.:.. python3 -m robot_mounts.dock_entry_mujoco_selftest"""
import sys

try:
    import mujoco  # noqa: F401
except ImportError:
    print('SKIPPED: mujoco is not installed here; nothing was checked')
    sys.exit(0)
from robot_mounts.custom import dock_entry as D

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


S = D.STEEP
go = lambda e, t=0, td=0, turn=0, k=2.0, push=20.0, f=0.3, d=0, dock=None: D.enter(e, d, t, td, turn, k, 5.0, push, f, dock=dock)
given = {e: go(e) for e in (0.1, 1, 3)}
check('AS GIVEN the nose goes in 0.1 mm off its mark, and 1 mm off it stops at %.1f mm, its end on the flat ring inside the cone (%.2f mm down)' % (given[1]['depth_mm'], D.DOCK['cone_deep']),
      given[0.1]['went_in'] and not given[1]['went_in'] and not given[3]['went_in'] and abs(given[1]['depth_mm'] - D.DOCK['cone_deep']) < 0.3, given)
steep = {n: go(*a, dock=S, **k)['went_in'] for n, a, k in (('3 mm', (3,), {}), ('3 mm, 5 N, soft arm', (3,), dict(k=1.0, push=5.0)), ('3 mm and 1 degree, 10 N', (3, 1), dict(push=10.0)))}
check('A STEEP CONE THAT RUNS ON TO THE BORE catches %s' % ', '.join(steep), all(steep.values()), steep)
check('A STIFF ARM DOES NOT GO IN: 40 N/mm and 3 mm, against a 20 N push', not go(3, k=40.0, dock=S)['went_in'])
lean = [go(3, 3, td, k=1.0, push=5.0, dock=S)['went_in'] for td in (0, 180)]
check('LEAN IS THE HARD PART: 3 degrees with 3 mm does not go in on a 5 N push, one way or the other', not all(lean), lean)
turned = {t: go(0, turn=t, dock=S)['went_in'] for t in (4, 8)}
check('TURNED on its axis 4 degrees goes in, 8 does not', turned == {4: True, 8: False}, turned)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
