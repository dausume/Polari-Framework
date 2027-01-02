"""
@module maker_kits.arm_poses_selftest

python3 modules/maker_kits/arm_poses_selftest.py    (from the framework's folder)

The poses of our four-joint arm against its own kinematics, and one drawer served from before the bench, from a bay beside it and from the top.
"""
import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(_HERE, '..', '..', 'polariApiServer'), os.path.join(_HERE, '..'), os.path.join(_HERE, '..', '..')):
    sys.path.insert(0, _p)

import numpy as np                                                       # noqa: E402

from maker_kits.custom import arm_poses as AP                            # noqa: E402
from mech_pulleys import mech_pulleys_seed as PS                         # noqa: E402
from mech_pulleys.custom import arm_samples as A                         # noqa: E402

RESULTS = []


def check(name, ok, got=None):
    RESULTS.append(bool(ok))
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '   got %s' % (got,)))


BUILD = next(b for b in PS.SEEDS['MechArmBuild'] if b['name'] == 'arm-openarm-a-rods')
ARM = next(a for a in PS.SEED_ARMS if a['name'] == BUILD['arm_ref'])
P = AP.Poses(ARM, tuple(json.loads(BUILD['fixed_joints_json'])))
J, _ = A.chain(ARM)
X, Y, Z = np.eye(3)


def free(p, r, h):
    return np.zeros(len(p), bool)


def tip(q):
    R, p = A.place(J, [q[0], q[1], 0, q[2], 0, q[3], 0])[0]['link7']
    return (p + R @ np.array([0, 0, -P.k['tip_mm'] / 1000.0])) * 1000.0


rng, worst, lost = np.random.default_rng(1), 0.0, 0
for _ in range(100):
    goal = tip([rng.uniform(J[i]['lower_rad'], J[i]['upper_rad']) for i in (0, 1, 3, 5)])
    s = P.at(np.zeros(3), np.eye(3), goal, lambda d: np.ones(len(d), bool), free)
    lost += not len(s)
    worst = max([worst] + [np.linalg.norm(tip(q) - goal) for q in s[:3]])
check('every pose found puts the tip where it was asked, by the arm row\'s own kinematics', worst <= P.k['near_mm'] + 1e-6, worst)
check('hardly a place the arm can take is missed', lost <= 8, lost)
check('straight out it reaches the 648 mm of the row of bench arms', abs(P.reach - 648.0) < 1.0, P.reach)


def down(d):
    return -d[:, 2] >= math.cos(math.radians(5))


reach = max(y for y in range(0, 651, 25) if any(len(P.at(np.array([0, 0, 450.0]), T, np.array([122.5, y, 0.0]), down, free)) for T in AP.turns(X)))
check('hand straight down (within 5 degrees) at a shoulder of 450 it reaches 355 to 400 mm', 350 <= reach <= 400, reach)

# a drawer 500 x 320 under a top at 900, two trays in it
JOB = dict(x_mm=0.0, wide_mm=500.0, deep_mm=320.0, front_y=0.0, floor_z=435.0, rim_z=505.0, trays=[(110.0, 80.0), (390.0, 160.0)])
TOP, WALL = ((-3000, -665, 876), (3000, 0, 900)), ((-3000, -665, 0), (3000, 0, 876))
BAY = [TOP, ((-3000, -665, 0), (323, 0, 876)), ((653, -665, 0), (3000, 0, 876))]


def best(places, solid):
    opens, trays = False, np.zeros(2, bool)
    for b, stand, col in places:
        for T in AP.turns(stand):
            r = AP.serve(P, np.array(b, float), T, dict(JOB, solid=solid), stand, col)
            opens, trays = opens or r['opens'], trays | np.array(r['trays'])
    return opens, int(trays.sum())


front = best([((x, 350, z), s, Z) for x in (-225, 0, 225) for z in range(750, 1101, 50) for s in (X, -X, -Y)], [TOP, WALL])
bay = best([((488, y, z), s, Z) for y in (0, 150) for z in range(600, 1101, 100) for s in (X, -X, Y)], BAY)
over = best([((x, y, 1300), s, X) for x in (-200, 0, 200) for y in (-330, 0) for s in (X, -X, Y)], [TOP, WALL])
check('a gantry before the bench opens the drawer and takes both trays', front == (True, 2), front)
check('from a bay beside a cabinet this wide not every tray is reached', bay[1] < 2, bay)
check('from a rail over the top this drawer is not served', over == (False, 0), over)
check('every knob states its basis', set(AP.KNOBS) == set(AP.BASIS), set(AP.KNOBS) ^ set(AP.BASIS))

# THE ARM AND ITS OWN MOTOR BOXES (Dustin 2027-01-01, watching the video: the arm seemed to pass through them)
check('no pose the elbow and wrist can take puts forearm, hand or the box on the forearm into the boxes at shoulder and elbow: %.2f %% left out' % (100 * P.left_out), P.left_out < 0.01 and {'two', 'four', 'six', 'crank'} == set(P.drives))
_near = AP.Poses(ARM, tuple(json.loads(BUILD['fixed_joints_json'])), dict(drive2_mm=[-250.0, 200.0], step_deg=10.0, wrist_step_deg=15.0))
check('and that look does see it: a shoulder box that also reached over to the forearm\'s side would forbid poses', _near.left_out > 0.02, _near.left_out)
_o, _d, _v, _r = P.drives['six']
_i = int(np.abs(P.q).sum(1).argmin())
check('the box of joint 6 lies where it is drawn: 70 behind the forearm and 100 down it, 129 long, 117 across', np.allclose(_o[_i] - P.drives['four'][0][_i], [-70, 0, -100], atol=6) and abs(_v[1] - _v[0]) == 129 and _r == 58.5, _o[_i] - P.drives['four'][0][_i])

_gr = AP.Poses(ARM, tuple(json.loads(BUILD['fixed_joints_json'])), dict(step_deg=6.0, wrist_step_deg=15.0, grip_mm=[-40.0, 6.0], grip_at_mm=[-85.0, -5.0], grip_r_mm=37.5))
_bad = AP.Poses(ARM, tuple(json.loads(BUILD['fixed_joints_json'])), dict(step_deg=6.0, wrist_step_deg=15.0, grip_mm=[-23.0, 23.0], grip_at_mm=[62.0, 75.0], grip_r_mm=37.5))
check('a motor for the gripper behind the elbow costs no pose; before the forearm it costs many', 'grip' in _gr.drives and _gr.left_out < 0.01 and _bad.left_out > 0.2, (_gr.left_out, _bad.left_out))

_wide = AP.Poses(ARM, tuple(json.loads(BUILD['fixed_joints_json'])), dict(step_deg=6.0, wrist_step_deg=15.0, palm_mm=[[60.0, 185.0], 120.0, 120.0]))
check('the hand is as large as the maker\'s with its covers, 105 by 90; a hand of 240 would strike the arm itself', P.k['palm_mm'] == [[101.0, 185.0], 52.5, 45.0] and _wide.left_out > 0.005, _wide.left_out)

_ln, _cr = (AP.Poses(ARM, tuple(json.loads(BUILD['fixed_joints_json'])), dict(step_deg=6.0, wrist_step_deg=15.0, grip_r_mm=37.5, **q)) for q in (dict(grip_line_mm=[[-40.0, -85.0, -5.0], [6.0, -85.0, -5.0]]), dict(grip_mm=[-40.0, 6.0], grip_at_mm=[-85.0, -5.0])))
_e = lambda p: np.sort(np.stack([p.drives['grip'][0] + p.drives['grip'][1] * v for v in p.drives['grip'][2]], 1)[7], 0)
check('a box given by its two ends lies where the same box given across does', np.allclose(_e(_ln), _e(_cr)) and len(_ln.q) == len(_cr.q), (_e(_ln), _e(_cr)))

print('%d/%d' % (sum(RESULTS), len(RESULTS)))
sys.exit(0 if all(RESULTS) else 1)
