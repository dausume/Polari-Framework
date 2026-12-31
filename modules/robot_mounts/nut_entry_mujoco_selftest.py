"""Selftest of robot_mounts.custom.nut_entry: a square nut into econ's chute and slot. NEEDS MUJOCO (skipped, and said so, without it).
From modules/: PYTHONPATH=.:.. python3 -m robot_mounts.nut_entry_mujoco_selftest"""
import sys

try:
    import mujoco  # noqa: F401
except ImportError:
    print('SKIPPED: mujoco is not installed here; nothing was checked')
    sys.exit(0)
from robot_mounts.custom.nut_entry import seat

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def ways(off, lean, turn, lowered=True, mu=0.3):
    out = {}
    for x, y in ((off, 0), (0, off), (0.7 * off, 0.7 * off), (-0.7 * off, 0.7 * off)):
        for to in (0, 90, 180, 270) if lean else (0,):
            out[(round(x, 1), round(y, 1), to)] = seat((x, y), lean, to, turn, 16.0, mu, lowered)['seated']
    return out


a, b, c, d = ways(2.0, 5, 0), ways(2.8, 0, 0), ways(2.0, 0, 5), ways(1.0, 0, 0, lowered=False)
check('LOWERED 4.5 mm DEEP BEFORE THE TIPS LET GO, the nut ends flat in its slot: 2 mm off and leaning 5 degrees any of 16 ways; 2.8 mm off; 2 mm off and turned 5 degrees', all(a.values()) and all(b.values()) and all(c.values()), (a, b, c))
check('DROPPED FROM JUST OVER THE MOUTH it tips over on the flank, already 1 mm off', not all(d.values()), d)
e = ways(2.0, 10, 0)
check('leaning 10 degrees it does not always go in', not all(e.values()), e)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
