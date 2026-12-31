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
every = [(d, D.enter(3, d, 2, d + td, 0, 2.0, 5.0, 10.0, 0.3, dock=D.ROUNDED, nose=D.LOWER)['went_in']) for d in (0, 45, 90) for td in (0, 90, 180)]
check('ECON\'S HEAD, corner rounded and lugs 1 mm lower: 3 mm off and leaning 2 degrees, any of nine ways, goes in on a 10 N push', all(w for _, w in every), every)
short = D.enter(3, 0, 3, 0, 0, 2.0, 5.0, 20.0, 0.3, dock=dict(D.STEEP, pocket=9.0), nose=D.HEAD)
check('with the lugs where they were it stops %.1f mm short of locking when it leans 3 degrees' % (short['needed_mm'] - short['depth_mm']), not short['went_in'] and short['needed_mm'] - short['depth_mm'] < 0.6, short)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
