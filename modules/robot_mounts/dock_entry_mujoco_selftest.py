"""Selftest of robot_mounts.custom.dock_entry: econ's two-lug nose finds its way into the cone dock. NEEDS MUJOCO (skipped, and said so, without it).
Arm stiffness, push and friction are swept, not known.  From modules/: PYTHONPATH=.:.. python3 -m robot_mounts.dock_entry_mujoco_selftest"""
import sys

try:
    import mujoco  # noqa: F401
except ImportError:
    print('SKIPPED: mujoco is not installed here; nothing was checked')
    sys.exit(0)
from robot_mounts.custom.dock_entry import enter

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


go = lambda e, t=0, td=0, turn=0, k=2.0, push=20.0, f=0.3, d=0: enter(e, d, t, td, turn, k, 5.0, push, f)
a = {e: go(e)['went_in'] for e in (0, 4, 5)}
check('THE CONE CATCHES 4 mm to the side and not 5 (econ reckons 4.15) on an arm that gives 2 N/mm, pushed with 20 N', a == {0: True, 4: True, 5: False}, a)
b = [go(3, 3, td)['went_in'] for td in (0, 180, 90)]
check('3 mm AND 3 degrees together go in, whichever way it leans; 5 degrees with 3 mm does not', all(b) and not all(go(3, 5, td)['went_in'] for td in (0, 180)), b)
stiff, soft = go(3, k=10.0), go(3, k=0.5)
check('A STIFF ARM DOES NOT GO IN: at 10 N/mm the cone cannot push it over (%.1f mm deep, %.0f N sideways); at 0.5 it can' % (stiff['depth_mm'], stiff['side_n']), not stiff['went_in'] and soft['went_in'])
weak = go(3, 3, push=10.0)
check('NOR A WEAK PUSH: 10 N is not enough for 3 mm and 3 degrees on an arm of 2 N/mm', not weak['went_in'])
c = {t: go(0, turn=t)['went_in'] for t in (4, 7)}, {t: go(3, 3, turn=t)['went_in'] for t in (4, 6)}
check('TURNED: 4 degrees are caught, 7 are not; with 3 mm and 3 degrees of lean 4 are and 6 are not', c == ({4: True, 7: False}, {4: True, 6: False}), c)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
