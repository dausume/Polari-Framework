"""Selftest of assembly_orchestrator.custom.ao_build_reach: OpenArm v2 (two arms on a pedestal, enactic/openarm_mujoco, Apache-2.0, not copied here) over the plan by which
the printed unit is built. NEEDS MUJOCO and the model at $ARM_MODEL_ROOT/openarm_mujoco (skipped, and said so, without them). About a minute.
From modules/: PYTHONPATH=.:.. ARM_MODEL_ROOT=... python3 -m assembly_orchestrator.ao_build_reach_mujoco_selftest"""
import os
import sys
import warnings

import numpy as np

ROOT = os.environ.get('ARM_MODEL_ROOT', '')
try:
    import mujoco  # noqa: F401
except ImportError:
    print('SKIPPED: mujoco is not installed here; nothing was checked')
    sys.exit(0)
if not os.path.isdir(os.path.join(ROOT, 'openarm_mujoco')):
    print('SKIPPED: no OpenArm model at ARM_MODEL_ROOT; nothing was checked')
    sys.exit(0)
warnings.filterwarnings('ignore')
from assembly_orchestrator.custom import ao_build_reach as BR
from materialsScience import arm_models as A
from shelving.custom import printed_unit as P
from shelving.custom import printed_unit_build as B

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


HANDS = {'right': BR.Hand(A.load('openarm-right-v2', ROOT), [0, 1, 0], 1), 'left': BR.Hand(A.load('openarm-left-v2', ROOT), [0, 1, 0], 2)}
h, rng = HANDS['right'], np.random.default_rng(3)
found = []
for _ in range(40):
    goal = h._state(rng.uniform(h.lo, h.hi))
    found.append(any(h.solve(goal, h.rng.uniform(h.lo, h.hi)) is not None for _ in range(20)))
check('A POSE THAT IS THERE IS FOUND: %d of 40 the arm was put in, within 20 tries' % sum(found), all(found))
u, w = P.unit(**P.FIRST), P.FIRST_SCREW
plan = [q for q in B.steps(u, w) if q['kind'] in ('place', 'drive')]
HEAD_KG = 0.5                                                # a driver head in the hand: this selftest's choice, no head is built
for q in plan:
    q.setdefault('head_kg', HEAD_KG)
X, Z, MID = 0.25, 0.5, (P.sizes(u)['height']) / 2000.0       # the turntable's axis in front of the pedestal; where the unit's front lies; its middle over the axis


def at(yaw):
    a = np.radians(yaw)
    return dict(origin_m=[X + np.sin(a) * MID, -np.cos(a) * MID, Z], yaw_deg=yaw)


# rated: the first OpenArm's continuous motor ratings (20 / 9 / 3 N m), lower than what the v2 model states and of known kind
RATED = A.RATINGS['openarm-right']['Nm']
done, left, turns = {}, plan, {}
for yaw in (0, 180, -90, 90):
    got = BR.judge(HANDS, BR.ways(left, at(yaw), 100, 8), RATED, 20)
    turns[yaw] = sum(g['arm'] is not None for g in got.values())
    done.update({k: dict(g, yaw=yaw) for k, g in got.items() if g['arm'] is not None})
    left = [q for q in left if q['name'] not in done]
worst = max(done, key=lambda k: done[k]['used'])
check('ON A TURNTABLE BOTH ARMS TOGETHER FOLLOW EVERY WAY: %d of %d (by the turn of the table: %s); without turning it only %d' % (len(done), len(plan), turns, turns[0]), not left and turns[0] < len(plan), [q['name'] for q in left])
check('THE JOINTS HOLD IT: at most %.0f %% of a joint\'s continuous rating (%s, by the %s arm), the arm\'s own weight and a %g kg head included' % (100 * done[worst]['used'], worst, done[worst]['arm'], HEAD_KG),
      done[worst]['used'] < 1.0, done[worst])
far = dict(at(0), origin_m=[0.9, 0, 0.5])
check('out of reach is said: the unit 0.9 m away', all(g['arm'] is None for g in BR.judge(HANDS, BR.ways(plan[:3], far, 100, 8), RATED, 5).values()))
print('not here:', BR.__doc__.split('NOT here: ')[1].split('\n')[0])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
