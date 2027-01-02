"""Selftest of beam_grip_run: MuJoCo, about a minute. From modules/:  PYTHONPATH=.:.. python3 -m robot_grippers.beam_grip_run_selftest  (needs mujoco)"""
import json
import sys

try:
    import mujoco  # noqa: F401
except ImportError:
    print('SKIPPED: needs mujoco')
    sys.exit(0)
from robot_grippers.custom import beam_grip_run as R
from robot_grippers.custom import gripper_fingers as F
from robot_grippers.robot_grippers_seed import SEED_GRIPPER_FINGERS

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


SEED = {r['name']: F.finger(r['kind'], name=r['name'], **json.loads(r['params_json'])) for r in SEED_GRIPPER_FINGERS}
HAND = dict(force_n=25.0, opens_mm=126.0, keeps=False)
V20 = dict(open=6.14, lip=1.8, deep=6.1, heights=(0.0,))
V60 = dict(across_mm=60.0, high_mm=20.0, long_mm=550.0, g=633.3, groove=V20, free_below_mm=0.0)
C55 = dict(across_mm=80.0, high_mm=40.0, long_mm=550.0, g=1186.7, groove=dict(V20, open=6.79, heights=(-10.0, 10.0)), free_below_mm=0.0)
B15 = dict(across_mm=15.0, high_mm=15.0, long_mm=200.0, g=60.9, groove=dict(open=3.0, lip=1.1, deep=5.0, heights=(0.0,)), free_below_mm=0.0)
PAD = F.finger('pads', friction=0.3, wide_mm=25.0, high_mm=12.0, thick_mm=5.0, at_mm=70.0, spread_mm=40.0)
go = lambda b, f, off=0.0, **k: R.run(b, f, HAND, off, 3.0, **k)
a, o = go(V60, PAD), go(V60, PAD, friction=0.1)
check('pads hold the 2060 beam dry and lose it oily (friction 0.1)', a['held'] and not o['held'], (a, o))
r = go(V60, SEED['rib-20-wide'], friction=0.1)
check('THE RIB HOLDS IT OILY TOO', r['held'], r)
x, y = go(V60, PAD, 60.0), go(V60, SEED['rib-20-wide'], 60.0)
check('taken 60 mm off its middle pads let it tip, the rib does not', not x['held'] and y['held'], (x, y))
r = go(C55, SEED['rib-20-wide'], friction=0.1)
check('the heaviest beam, oily, at its middle', r['held'], r)
r = go(B15, SEED['rib-15'], 80.0, friction=0.1)
check('the Voron beam, oily, taken near its end', r['held'], r)
q = dict(V60, free_below_mm=4.0)
s = go(q, SEED['square-60x20'], 60.0, friction=0.1)
check('the closed jaw holds as well, from two bars', s['held'], s)
wrong = go(dict(q, across_mm=80.0, g=661.1, long_mm=440.0), dict(SEED['square-60x20'], at_mm=70.0))
check('a closed jaw made for another width does not hold it straight (so it is for one beam only)', not wrong['held'], wrong)
for n, b in (('2060', V60), ('C 550', C55), ('C 255', dict(C55, long_mm=255.0, g=550.2))):
    print('     rib-20-wide on %-6s reaches %s mm off its middle dry, %s oily' % (n, R.reach(b, SEED['rib-20-wide'], HAND, 3.0, 10.0), R.reach(b, SEED['rib-20-wide'], HAND, 3.0, 10.0, friction=0.1)))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
