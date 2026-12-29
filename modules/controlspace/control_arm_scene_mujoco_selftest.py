"""Selftest: the arm scene (cs-16) on a real arm model in MuJoCo: the OpenArm v2 right arm on its pedestal, with the
maker's torque actuators, seven timed loops, and the sample set made from the same model (materialsScience/
arm_sample_sets). Needs mujoco and the downloaded model, which is NOT in this repository:

    ARM_MODEL_ROOT=<dir holding openarm_mujoco>  PYTHONPATH=.:.. python3 -m controlspace.control_arm_scene_mujoco_selftest

(model: materialsScience.arm_models.ARMS['openarm-right-v2']; without it this selftest says SKIPPED and fails.)"""
import json
import os
import sys

import mujoco
import numpy as np

from controlspace.custom import control_arm_scene as AS
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from materialsScience import arm_models

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('ARM_MODEL_ROOT', '')
KEY, EFFORT_XML = 'openarm-right-v2', 'v2/pedestal/pedestal_effort.xml'       # the same pedestal scene with the maker's torque motors
if not ROOT or not os.path.exists(os.path.join(ROOT, arm_models.ARMS[KEY]['fetched'], EFFORT_XML)):
    print('SKIPPED the arm model is not here: state ARM_MODEL_ROOT (the directory that holds %s)' % arm_models.ARMS[KEY]['fetched'])
    sys.exit(1)
KEPT = TM.load_file(os.path.join(HERE, 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
SET = json.load(open(os.path.join(HERE, '..', '..', 'materialsScience', 'arm_sample_sets', 'openarm_right_v2_mujoco_reachable_1kg.json')))
PID_STEP = 'pid, 16 fraction bits'
OMEGA, PAYLOAD = 12.0, SET['payload_kg']
JOINTS = [j['name'] for j in SET['joints']]


class Sim:
    """The model with torque motors; the sample set's point payload as its weight at the tool point; the LEFT arm, which
    is not part of this scene, kept still by the model's own gravity term on its motors."""

    def __init__(self):
        self.arm = arm_models.load(KEY, ROOT, path=EFFORT_XML)
        self.m, self.d = self.arm.m, self.arm.d
        m = self.m
        self.act = {}
        for a in range(m.nu):
            jn = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, int(m.actuator_trnid[a][0]))
            self.act[jn] = a
        self.qadr = {j: int(m.jnt_qposadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, j)]) for j in JOINTS}
        self.others = [(a, int(m.jnt_dofadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, jn)])) for jn, a in self.act.items()
                       if jn not in JOINTS and m.actuator_gainprm[a][0] == 1.0 and m.actuator_biastype[a] == mujoco.mjtBias.mjBIAS_NONE]
        self.body = int(m.site_bodyid[self.arm.site])
        self.damping = {j: float(m.dof_damping[self.arm.dadr[k]]) for k, j in enumerate(JOINTS)}
        mujoco.mj_resetData(m, self.d)
        mujoco.mj_forward(m, self.d)

    def now(self):
        return float(self.d.time)

    def read(self, j):
        return float(self.d.qpos[self.qadr[j]])

    def drive(self, j, v):
        a = self.act[j]
        lo, hi = self.m.actuator_ctrlrange[a]
        if not lo - 1e-9 <= v <= hi + 1e-9:
            raise ValueError('%s: %g is outside the motor\'s range %g to %g' % (j, v, lo, hi))
        self.d.ctrl[a] = v

    def step(self):
        m, d = self.m, self.d
        for a, dof in self.others:
            lo, hi = m.actuator_ctrlrange[a]
            d.ctrl[a] = min(max(float(d.qfrc_bias[dof]), lo), hi)
        d.qfrc_applied[:] = 0
        mujoco.mj_applyFT(m, d, PAYLOAD * np.asarray(m.opt.gravity), np.zeros(3), d.site_xpos[self.arm.site], self.body, d.qfrc_applied)
        mujoco.mj_step(m, d)

    def inertia(self, pose):
        """Each joint's own inertia at a pose: the diagonal of the model's joint-space inertia (armature included)."""
        d = self._scratch = getattr(self, '_scratch', None) or mujoco.MjData(self.m)
        d.qpos[:] = self.m.qpos0
        for j in JOINTS:
            d.qpos[self.qadr[j]] = pose[j]
        mujoco.mj_forward(self.m, d)
        out = {}
        for k, j in enumerate(JOINTS):                  # M e_j, read at j: the j-th diagonal term
            e, res = np.zeros(self.m.nv), np.zeros(self.m.nv)
            e[self.arm.dadr[k]] = 1.0
            mujoco.mj_mulM(self.m, d, res, e)
            out[j] = float(res[self.arm.dadr[k]])
        return out

    def inertia_range(self):
        """Each joint's smallest and largest own inertia over the model's reference pose and every pose of the sample set."""
        rows = [self.inertia(dict(zip(JOINTS, q))) for q in [[0.0] * len(JOINTS)] + SET['poses']]
        return {j: (min(r[j] for r in rows), max(r[j] for r in rows)) for j in JOINTS}


PERIODS = (0.01, 0.005, 0.002, 0.001)       # a selftest's choice of control periods to pick from, each a whole number of world steps
_RANGE = {}


def designs(sim, tag, omega=OMEGA):
    """Per joint: gains by formula for its LARGEST inertia over the sample set, and the longest of PERIODS at which the
    derivative takes away no more than the joint's whole speed in one period on its SMALLEST inertia."""
    R = _RANGE.setdefault('r', sim.inertia_range())
    out, facts = {}, {}
    for j in SET['joints']:
        n = j['name']
        g = AS.gains(R[n][1], sim.damping[n], omega)
        period = next((p for p in PERIODS if AS.derivative_ratio(g['kd'], R[n][0], p) <= 1.0), None)
        if period is None:
            raise ValueError('%s: none of the periods %s is short enough for these gains' % (n, PERIODS))
        out[n] = AS.joint_design('%s-%s' % (n[-6:], tag), lower_rad=j['lower_rad'], upper_rad=j['upper_rad'], effort=j['effort_nm'], period_s=period,
                                 **{k: v for k, v in g.items() if k != 'form'})
        facts[n] = dict(form=g['form'], period=period, lo=R[n][0], hi=R[n][1], ratio=AS.derivative_ratio(g['kd'], R[n][0], period))
    return out, facts


def scene(seed):
    sim = Sim()
    first, F = designs(sim, 'first')
    core, _ = designs(sim, 'core')
    loops = {j['name']: TD.TimedLoop(KEPT, first[j['name']], core[j['name']], 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'),
                                     10, seed * 100 + i, j['effort_nm']) for i, j in enumerate(SET['joints'])}
    return AS.ArmScene(SET, loops, sim.now, sim.read, sim.drive, sim.step), sim, F


# the sample whose second joint carries the most (the shoulder lifting the arm and the payload)
IDX = max(range(len(SET['poses'])), key=lambda i: abs(SET['torques'][i][1]))
TARGET = dict(zip(JOINTS, SET['poses'][IDX]))
LOAD = dict(zip(JOINTS, SET['torques'][IDX]))
fr = None

sc, sim, F = scene(1)
fr = {j: float(sim.m.dof_frictionloss[sim.arm.dadr[k]]) for k, j in enumerate(JOINTS)}
check('the scene is the maker\'s model: time step %g s, seven torque motors whose ranges are the sample set\'s efforts (%s N m). '
      'Each joint\'s controller is given by formula (poles at -%g rad/s) from the model\'s damping for it and its LARGEST own '
      'inertia over the %d poses of the sample set, and runs at the longest period that is short enough for its SMALLEST: '
      'inertia %s kg m^2; forms %s; periods %s ms. The first joint is why: stretched out it turns %.0f times the inertia it '
      'turns folded, so it gets the stretched-out gains at a 1 ms period'
      % (sim.m.opt.timestep, ' / '.join('%g' % j['effort_nm'] for j in SET['joints']), OMEGA, len(SET['poses']),
         ' / '.join('%.3f to %.3f' % (F[j]['lo'], F[j]['hi']) for j in JOINTS), ' / '.join(F[j]['form'] for j in JOINTS),
         ' / '.join('%g' % (F[j]['period'] * 1e3) for j in JOINTS), F[JOINTS[0]]['hi'] / F[JOINTS[0]]['lo']),
      all(float(sim.m.actuator_ctrlrange[sim.act[j['name']]][1]) == j['effort_nm'] for j in SET['joints']) and len(sim.others) == 7
      and all(F[j]['ratio'] <= 1.0 and abs(F[j]['period'] / sim.m.opt.timestep - round(F[j]['period'] / sim.m.opt.timestep)) < 1e-9 for j in JOINTS)
      and F[JOINTS[0]]['hi'] / F[JOINTS[0]]['lo'] > 5, (F, sim.others))

sc.enable()
sc.run(1.0)
rest = sc.pose()
r_move = sc.move(TARGET, 3.0)
track = []
sc.run(6.0, lambda s_: track.append(max(abs(s_.loops[j].setpoint - sim.read(j)) for j in JOINTS)))
pose, drv = sc.pose(), sc.drives()
err = {j: pose[j] - TARGET[j] for j in JOINTS}
gap = {j: drv[j] + LOAD[j] for j in JOINTS}
check('seven timed loops hold the arm where it is turned on (within %.5f rad after 1 s), MOVE it with its %g kg payload over 3 s '
      'to sample %d of the reachable set (the one that loads the shoulder most: %.2f N m on joint 2), following the line within '
      '%.4f rad, and hold it there (worst joint %.5f rad off)' % (max(abs(v) for v in rest.values()), PAYLOAD, IDX, LOAD[JOINTS[1]], max(track),
                                                                 max(abs(v) for v in err.values())),
      r_move == 'applied' and max(abs(v) for v in rest.values()) < 2e-3 and max(abs(v) for v in err.values()) < 2e-3 and max(track) < 0.1, (rest, err, max(track)))
check('THE DRIVES HOLD WHAT THE SAMPLE SET SAYS THE POSE COSTS: per joint the drive is minus the set\'s load there, to within '
      'the joint\'s own dry friction in the model (which can carry that much of a load at rest): differences %s N m against '
      'friction %s N m; the loads %s N m'
      % (' / '.join('%+.3f' % gap[j] for j in JOINTS), ' / '.join('%g' % fr[j] for j in JOINTS), ' / '.join('%.2f' % LOAD[j] for j in JOINTS)),
      all(abs(gap[j]) <= fr[j] + 0.02 for j in JOINTS) and abs(LOAD[JOINTS[1]]) > 10, (gap, fr))

# a swap on the loaded shoulder joint while the arm holds
J2 = JOINTS[1]
second, _ = designs(sim, 'second', 15.0)
t0 = sim.now()
plan = sc.swap(J2, second[J2], 'load', load_of='general')
sw = []
sc.run(t0 + 1.5, lambda s_: sw.append((sim.read(J2) - TARGET[J2], s_.loops[J2].output, s_.loops[J2].source)))
check('the controller of the loaded shoulder joint is swapped over the link with the arm holding %.1f N m there: %.1f ms on the '
      'core, the joint moves at most %.5f rad, its drive stays between %.2f and %.2f N m, and it ends on %r %.5f rad from the '
      'pose' % (abs(LOAD[J2]), (plan[3][0] - plan[1][0]) * 1e3, max(abs(x[0]) for x in sw), min(abs(x[1]) for x in sw), max(abs(x[1]) for x in sw),
               sc.loops[J2].design['name'], abs(sw[-1][0])),
      max(abs(x[0]) for x in sw) < 2e-3 and min(abs(x[1]) for x in sw) > 0.9 * abs(LOAD[J2]) and {x[2] for x in sw} == {TD.PROGRAM, TD.CORE}
      and sc.loops[J2].design is second[J2], (max(abs(x[0]) for x in sw), sw[-1]))

out = dict(TARGET)
out[JOINTS[3]] = SET['joints'][3]['upper_rad'] + 0.05
check('a pose outside the arm\'s travel is refused whole (%s) and nothing moves' % sc.command(out)[:70],
      sc.command(out) != 'applied' and all(abs(sc.loops[j].setpoint - TARGET[j]) < 2e-3 for j in JOINTS))


def task(seed):
    s_, sm, _ = scene(seed)
    s_.enable()
    s_.move(TARGET, 3.0)
    s_.run(1.5)
    sec, _ = designs(sm, 'second', 15.0)
    pl = s_.swap(J2, sec[J2], 'select')
    s_.run(6.0)
    p_ = s_.pose()
    return pl[3][0] - pl[0][0], max(abs(p_[j] - TARGET[j]) for j in JOINTS), [round(p_[j], 12) for j in JOINTS], s_.stopped


runs = [task(s_) for s_ in range(6)]
check('six simulations of one task (move to the pose, swap the shoulder\'s controller out of the kept library in mid-move), each '
      'with its own draw of the timing: the swap took %s ms, and every run ended at the pose (worst joint %.5f rad off) with '
      'the move never stopped; seed 2 again gives the same arm to the last digit kept'
      % (' / '.join('%.1f' % (r[0] * 1e3) for r in runs), max(r[1] for r in runs)),
      len({round(r[0], 9) for r in runs}) >= 5 and all(r[1] < 2e-3 and r[3] == '' for r in runs) and task(2)[2] == runs[2][2], [r[:2] for r in runs])

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
