"""Selftest: controllers per region of the workspace (cs-17) on the OpenArm v2 right arm in MuJoCo (the model and the
world of control_arm_scene_mujoco_selftest). The first joint turns 23 times more inertia with the arm stretched out
than folded; here it is run three ways over the same move from its lightest sample pose to its heaviest:
  whole range, short period   one controller with the gains of the largest inertia at the period its smallest needs
  whole range, long period    the same gains at the long period (what must NOT be done)
  per region, long period     regions by formula at the long period, swapped as the arm moves, the whole-range
                              controller as the core that runs during each swap
Needs mujoco and the downloaded model, which is NOT in this repository:

    ARM_MODEL_ROOT=<dir holding openarm_mujoco>  PYTHONPATH=.:.. python3 -m controlspace.control_regions_mujoco_selftest
"""
import json
import os
import sys

import mujoco
import numpy as np

from controlspace.custom import control_arm_scene as AS
from controlspace.custom import control_regions as RG
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from materialsScience import arm_models

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('ARM_MODEL_ROOT', '')
KEY, EFFORT_XML = 'openarm-right-v2', 'v2/pedestal/pedestal_effort.xml'
if not ROOT or not os.path.exists(os.path.join(ROOT, arm_models.ARMS[KEY]['fetched'], EFFORT_XML)):
    print('SKIPPED the arm model is not here: state ARM_MODEL_ROOT (the directory that holds %s)' % arm_models.ARMS[KEY]['fetched'])
    sys.exit(1)
KEPT = TM.load_file(os.path.join(HERE, 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
SET = json.load(open(os.path.join(HERE, '..', '..', 'materialsScience', 'arm_sample_sets', 'openarm_right_v2_mujoco_reachable_1kg.json')))
PID_STEP = 'pid, 16 fraction bits'
OMEGA, PAYLOAD = 12.0, SET['payload_kg']
JOINTS = [j['name'] for j in SET['joints']]
J1 = JOINTS[0]
LONG, OVERLAP = 0.005, 0.2          # this selftest's choices: the period the second joint runs at, and the regions' overlap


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


PERIODS = (0.01, 0.005, 0.002, 0.001)
probe = Sim()
RANGE = probe.inertia_range()
ROWS = [probe.inertia(dict(zip(JOINTS, q)))[J1] for q in SET['poses']]
LIGHT, HEAVY = dict(zip(JOINTS, SET['poses'][int(np.argmin(ROWS))])), dict(zip(JOINTS, SET['poses'][int(np.argmax(ROWS))]))
SPEC = {j['name']: j for j in SET['joints']}


def design(sim, n, tag, inertia_hi, period):
    g = AS.gains(inertia_hi, sim.damping[n], OMEGA)
    return AS.joint_design('%s-%s' % (n[-6:], tag), lower_rad=SPEC[n]['lower_rad'], upper_rad=SPEC[n]['upper_rad'], effort=SPEC[n]['effort_nm'],
                           period_s=period, **{k: v for k, v in g.items() if k != 'form'})


def whole(sim, n, tag):
    g = AS.gains(RANGE[n][1], sim.damping[n], OMEGA)
    return design(sim, n, tag, RANGE[n][1], next(p for p in PERIODS if AS.derivative_ratio(g['kd'], RANGE[n][0], p) <= 1.0))


REG = RG.regions(RANGE[J1][0], RANGE[J1][1], probe.damping[J1], OMEGA, LONG, OVERLAP)


def run(mode, seed=1):
    sim = Sim()
    first = {n: whole(sim, n, 'first') for n in JOINTS}
    core = {n: whole(sim, n, 'core') for n in JOINTS}
    sched = None
    if mode == 'long':
        first[J1] = design(sim, J1, 'long', RANGE[J1][1], LONG)
    if mode == 'regions':
        ds = {r['name']: design(sim, J1, r['name'], r['cover_hi'], LONG) for r in REG}
        sched = RG.Scheduler(REG, ds, lambda pose: sim.inertia(pose)[J1])
        first[J1] = ds[sched.home(sim.inertia(LIGHT)[J1])]
    loops = {n: TD.TimedLoop(KEPT, first[n], core[n], 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'), 10, seed * 100 + i,
                             SPEC[n]['effort_nm']) for i, n in enumerate(JOINTS)}
    sc = AS.ArmScene(SET, loops, sim.now, sim.read, sim.drive, sim.step)
    for n in JOINTS:                        # the arm starts AT the light pose, at rest
        sim.d.qpos[sim.qadr[n]] = LIGHT[n]
    mujoco.mj_forward(sim.m, sim.d)
    sc.enable()
    sc.command(LIGHT)
    sc.run(1.5)
    if sched:
        sc.schedule(J1, sched)
    sc.move(HEAVY, 3.0)
    track, src = [], set()
    try:
        sc.run(4.5, lambda s_: (track.append(abs(s_.loops[J1].setpoint - sim.read(J1))), src.add(s_.loops[J1].source)))
        sc.move(LIGHT, 3.0)
        sc.run(9.0, lambda s_: (track.append(abs(s_.loops[J1].setpoint - sim.read(J1))), src.add(s_.loops[J1].source)))
    except ValueError as exc:
        return dict(blew=str(exc), track=max(track) if track else None)
    lp = loops[J1]
    return dict(blew='', track=max(track), end=abs(sim.read(J1) - LIGHT[J1]), periods=lp.periods, overruns=lp.overruns, sources=src,
                log=sc.scheduled[J1]['log'] if sched else [], outside=sc.scheduled[J1]['outside'] if sched else 0,
                wspeed=max(abs(float(v)) for v in sim.d.qvel))


short, long_, reg = run('short'), run('long'), run('regions')
check('THE FIRST JOINT OF THE ARM, THREE WAYS, over a move from its lightest sample pose to its heaviest and back (3 s each '
      'way, %g kg payload): it turns %.3f to %.3f kg m^2, %.0f times. Regions by formula at a %g ms period with %.0f %% overlap: '
      '%d (%s kg m^2). The whole-range controller at 1 ms follows the line within %.4f rad in %d periods. The same gains at '
      '%g ms do not hold: %.3f rad off the line, %.4f rad from the pose at the end with a joint of the model still moving at '
      '%.1f rad/s. A controller per region at %g ms follows within %.4f rad in %d periods (%.1f times fewer) and ends %.1e rad '
      'from the pose, the arm at rest'
      % (PAYLOAD, RANGE[J1][0], RANGE[J1][1], RANGE[J1][1] / RANGE[J1][0], LONG * 1e3, OVERLAP * 100, len(REG),
         ' | '.join('%.3f-%.3f' % (r['lo'], r['hi']) for r in REG), short['track'], short['periods'], LONG * 1e3, long_['track'],
         long_['end'], long_['wspeed'], LONG * 1e3, reg['track'], reg['periods'], short['periods'] / reg['periods'], reg['end']),
      not short['blew'] and not reg['blew'] and short['track'] < 0.06 and reg['track'] < 2.0 * short['track'] and reg['end'] < 1e-3
      and reg['wspeed'] < 0.01 and reg['periods'] < short['periods'] / 4 and all(r['ratio'] <= 1.0 for r in REG)
      and (long_['blew'] or long_['track'] > 2 * reg['track'] or long_['wspeed'] > 1.0), (short, long_, reg))
names = [n for _t, n, _v in reg['log']]
check('the swaps on the way: regions %s, asked at %s s when the commanded pose left what the running controller covers; '
      'each went through the core (the whole-range controller at 1 ms), no period overran, and the value never left the '
      'regions' % (' > '.join(names), ' / '.join('%.2f' % t for t, _n, _v in reg['log'][1:])),
      len(names) >= 3 and names[0] == names[-1] and reg['sources'] == {TD.PROGRAM, TD.CORE} and reg['overruns'] == 0 and reg['outside'] == 0, reg['log'])
runs = [run('regions', s_) for s_ in (2, 3, 4)]
check('three more simulations with other draws of the timing: every one follows within %.4f rad and ends at the pose (worst '
      '%.1e rad)' % (max(r['track'] for r in runs), max(r['end'] for r in runs)),
      all(not r['blew'] and r['track'] < 2.0 * short['track'] and r['end'] < 1e-3 for r in runs), [(r['track'], r['end']) for r in runs])

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
