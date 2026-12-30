"""Selftest of assembly_orchestrator.custom.ao_build_reach: OpenArm v2 (two arms on a pedestal, enactic/openarm_mujoco, Apache-2.0, not copied here) over the plan by which
the printed unit is built. NEEDS MUJOCO and the model at $ARM_MODEL_ROOT/openarm_mujoco (skipped, and said so, without them). About two minutes.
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
plan = [q for q in B.steps(u, w) if q['kind'] in ('place', 'drive', 'push')]
HEAD_KG = BR.HEAD['mass_kg']                                 # econ's driver head and finger tips: designed, not made
X, Z = 0.30, 0.35                                            # the turntable's axis before the pedestal; the height the unit's front lies at
MID = P.sizes(u)['height'] / 2000.0
YAWS = (0, 180, 90, -90, 45, -45, 135, -135)
# rated: the first OpenArm's continuous motor ratings (20 / 9 / 3 N m), lower than what the v2 model states and of known kind
RATED = np.asarray(A.RATINGS['openarm-right']['Nm'])


def turn(yaw):
    a = np.radians(yaw)
    return np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1.0]])


def at(yaw):
    a = np.radians(yaw)
    return dict(origin_m=[X + np.sin(a) * MID, -np.cos(a) * MID, Z], yaw_deg=yaw)


def box(part, yaw):
    x0, x1, y0, y1, z0, z1 = B.extents(u, part)
    lo, hi = np.array([y0, z0, -x1]) / 1000.0, np.array([y1, z1, -x0]) / 1000.0
    return part, np.array(at(yaw)['origin_m']) + turn(yaw) @ ((lo + hi) / 2), (hi - lo) / 2, turn(yaw)


def ground(yaw):
    return [('the fixture', np.array([X, 0, Z - 0.055]), np.array([0.10, 0.05, 0.02]), turn(yaw)), ('the turntable', np.array([X, 0, (Z - 0.08) / 2]), np.array([0.13, 0.13, (Z - 0.08) / 2]), turn(yaw))]


SIDE = float(os.environ.get('TIPS_SIDE', '1')) * BR.TIPS['aside_mm']      # to which side the sleeves carry the tips: the same on both arms, mirrored
ARMS = {}
for k, side in enumerate(('right', 'left')):
    arm, s = A.load('openarm-%s-v2' % side, ROOT, spare_boxes=24), -1 if side == 'right' else 1
    ARMS[side] = dict(jaw=BR.Hand(arm, [0, 1, 0], k + 11, longer_mm=BR.TIPS['longer_mm'], aside_mm=s * SIDE), head=BR.Hand(arm, [0, 1, 0], k + 21, longer_mm=BR.HEAD['longer_mm']), bare=BR.Hand(arm, [0, 1, 0], k + 31),
                      around=BR.Around(arm, 'openarm_%s_' % side, {'openarm_%s_finger_joint1' % side: s * 0.35, 'openarm_%s_finger_joint2' % side: s * 0.35}))


def build(plan, slim, tries=40, yaws=YAWS):
    """Every step in its order, with what is already there in the way. -> (done {step: (yaw, arm, load)}, missed {step: what was met last})"""
    there, done, missed = [], {}, {}
    for q in plan:
        met = ''
        for yaw in yaws:
            way = BR.ways([dict(q, head_kg=HEAD_KG)], at(yaw), 2, 15 if slim else 8)[0]
            for side, a in ARMS.items():
                a['around'].boxes([box(p, yaw) for p in there if not (q['kind'] == 'push' and p == q['part'])] + ground(yaw))
                if q['kind'] == 'drive':
                    hand = a['head']
                    a['around'].carries(hand, BR.head_bars())
                else:
                    hand = a['jaw'] if slim else a['bare']
                    a['around'].carries(hand, [] if not slim else BR.finger_bars(-4.0 if q['kind'] == 'push' else q['grip_mm'], q.get('by') == 'holes'))
                path = hand.follow(way, tries, a['around'].clear)
                if path is not None:
                    done[q['name']] = (yaw, side, max(float(np.max(np.abs(hand.holding(p, way['mass_kg'])) / RATED)) for p in path))
                    break
                met = hand.met
            if q['name'] in done:
                break
        if q['name'] not in done:
            missed[q['name']] = met
        if q['kind'] == 'place':
            there.append(q['part'])
    return done, missed


bare, not_bare = build([q for q in plan if q['kind'] == 'place'], False, 12, (0, 180, 90, -90))
check('WITH ITS OWN JAW THE ARM CANNOT BUILD IT: %d of 15 parts go in; its fingers are too thick for the room beside them (e.g. %s)' % (len(bare), next((v for v in not_bare.values() if 'finger' in v), '-')), len(bare) < 8, bare)
done, missed = build(plan, True)
turns = {}
for y, _, _ in done.values():
    turns[y] = turns.get(y, 0) + 1
worst = max(done, key=lambda k: done[k][2])
check('EVERY PART, PUSH AND SCREW WITHOUT TOUCHING ANYTHING: %d of %d ways, with econ\'s finger tips and driver head, both arms and a turntable (turns: %s); in the way are the parts already there, the fixture, '
      'the table, the pedestal and the other arm hanging' % (len(done), len(plan), turns), not missed and len(plan) == 41, missed)
check('THE JOINTS HOLD IT: at most %.0f %% of a continuous rating (%s), the arm\'s own weight and a %g kg head included; tips (56 g) not weighed' % (100 * done[worst][2], worst, HEAD_KG), done[worst][2] < 1.0)
print('not here:', BR.__doc__.split('NOT here: ')[1].split('\n')[0])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
