"""Selftest: a STATED DRIVE PLAN put on the OpenArm v2 model in MuJoCo, and the driver/dock task run on it. The model as
the maker built it has light drives (armature 0.002 to 0.03 kg m2); the drive units econ sized (plans A and B for joints
1, 2, 4 and 6, plan A7 for all seven) reflect 2 to 68 kg m2 to the joint. This selftest sets each plan's figures on the
joints it states (the set of driven joints is each plan's own), puts the units that ride on the arm into the model's
bodies (A7; and A once more with its joint-2 unit), designs the position
loops again by the SAME rule as tool_scene_mujoco_selftest (designs(): gains for the largest inertia about the joint,
poles at -OMEGA, the longest period whose derivative ratio is at most 1 on the smallest), runs the same 7-step driver/
dock plan with 1.5 s smooth moves, and reports what the task asks of each joint against the plan's own columns. A
plan that does not meet the task is a RESULT (said in capitals in the label), not a failed check: this selftest
measures. Needs mujoco and the downloaded model, which is NOT in this repository:

    ARM_MODEL_ROOT=<dir holding openarm_mujoco>  PYTHONPATH=.:.. python3 -m robot_mounts.arm_drive_plan_mujoco_selftest

THE FIGURES (the only source; nothing else here is typed as a fact):
  econ's message of 2026-12-30, "FINAL table for tonight, from committed code (framework branch econ/arm-hold, tip
  76bba991)". SIMULATED motors (their axial reluctance motor, 36 V), MODEL gears. OpenArm v2 with hand, 1 kg part.
  Torques at the joint, N m. 'peak' = the most the unit gives WITHOUT END at its best speed. Efficiency is one figure
  both ways. Joints 3, 5, 7: not driven, not stated (the maker's drives are kept in the model for them).
  PLAN A (general moves) and PLAN B (sized for this very driver/dock task at 1.5 s smooth; efficiency not given).
  econ's correction (tip a5d24eda): joint 4's speed limit 1.73 rad/s in A and B. PLAN A7 (all seven joints) from econ's
  message of 2026-12-30, branch econ/arm-hold, tip a5d24eda; the masses riding on the arm in A from econ's FINAL table
  (tip 76bba991), its mass column (see the comments by PLANS).

How a plan is put on the model (on the joints it states only):
  m.dof_armature            = the plan's inertia at the joint (it REPLACES the maker's armature, which stands for the
                              maker's drive; the links' own inertia is the model's)
  actuator ctrlrange AND forcerange, and the JOINT's actuatorfrcrange = +- the plan's PEAK (the model limits a drive
                              three times: the control, the actuator's force and, on the joint, the sum of what acts on
                              it, 40 / 40 / 27 / 27 / 7 / 7 / 7 N m by the maker; leaving any one of them caps the plan
                              at the maker's figure while the actuator still REPORTS the plan's torque)
  the sample set's effort_nm = PEAK (the loops' output limit and ArmScene's check) and velocity_rad_s = the plan's
                              speed limit (ArmScene.move refuses a move that asks more; the paper screen does the same)
  the HOLD column           = the standstill limit of ao_tools.screen(..., standing=dict(hold_of, limit))
  the RATED column          = compared with the RMS torque the run asks (a reading, not applied in the dynamics)
  efficiency                = NOT APPLIED in the dynamics: one figure both ways does not say where the loss goes
                              (friction against speed, against load, or both), so it is reported beside the torques only
  damping and dry friction  = the maker's, unchanged: what the plan's gears and motors add is not stated
  a unit 'on joint'         = RIDES ON THE ARM: a point mass put into the joint's child body (mass, centre and inertia
                              by the parallel-axis rule, then mj_setConst), at jnt_pos + the stated mass centre in that
                              body's axes (this selftest's reading of "the joint's frame"; econ's is not confirmed). Units
                              'on base' or 'by cord' add no mass to the arm. B's riding mass is not stated per unit: not put on.
A joint a plan does not state keeps the maker's armature, effort and (unstated) speed limit (joints 3, 5, 7 in A and B).

COPIED from tool_scene_mujoco_selftest.py (that file runs its checks at import, so it is not imported): check(), the
constants above its Sim, Sim (its wall and about_axis left out, a plan and the maker's limits added: see the class),
Sim.inertia_range, designs() (the rule; here with the inertia range passed in, not cached once for all
models), row() and the hand / driver / rack / dock rows, POSE, scene(), prepared(), PLAN, ARGS, hold_of(), the
standing part of restart_trial(). Each copied piece says so where it stands."""
import inspect
import json
import os
import sys
import time
from types import SimpleNamespace

import mujoco
import numpy as np

import controlspace
from controlspace.custom import control_arm_scene as AS
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS
from controlspace.custom import control_vm as VM
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from materialsScience import arm_models
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import tool_heads as TH
from robot_mounts.custom import tool_scene as TS
from assembly_orchestrator.custom import ao_envelope as EN
from assembly_orchestrator.custom import ao_plan as PL
from assembly_orchestrator.custom import ao_tools as AT

T_START = time.time()
ok = []


def check(label, cond, extra=''):           # copied from tool_scene_mujoco_selftest.py
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


# ---- THE PLANS, as stated (source: econ's message of 2026-12-30, "FINAL table for tonight, from committed code
# (framework branch econ/arm-hold, tip 76bba991)"; simulated motors, model gears; N m at the joint, rad/s, kg m2).
# Joints 3, 5, 7: not driven, not stated. An efficiency that is not given is the string 'not stated', never a number.
PLAN_SOURCE = ('econ, 2026-12-30, "FINAL table for tonight, from committed code (framework branch econ/arm-hold, tip 76bba991)": '
               'SIMULATED motors (axial reluctance, 36 V), MODEL gears')
COLS = ('hold_nm', 'rated_nm', 'peak_nm', 'speed_rad_s', 'inertia_kg_m2', 'efficiency')
# CORRECTION by econ the same night (branch econ/arm-hold, tip a5d24eda): the speed limit of the joints driven BY CORD was
# understated (the drum's turns were counted on one side only). Joint 4: 1.73 rad/s in plans A and B (was 1.30). Joint 6
# "was also low by the same slip", and its corrected figure for plans A and B was not sent: the earlier, lower figures
# are kept for joint 6 (4.46 and 2.34 rad/s), which holds its moves to less than the unit is said to give.
PLANS = {
    'A': dict(what='PLAN A (general moves)', source=PLAN_SOURCE, joints={
        1: dict(zip(COLS, (38.6, 46.3, 76.8, 1.95, 25.2, 0.944))),
        2: dict(zip(COLS, (37.3, 46.2, 74.3, 2.00, 23.9, 0.939))),
        4: dict(zip(COLS, (17.6, 24.9, 34.9, 1.73, 8.76, 0.956))),
        6: dict(zip(COLS, (9.3, 16.8, 18.3, 4.46, 2.40, 0.958)))}),
    'B': dict(what='PLAN B (sized for this driver/dock task at 1.5 s smooth)', source=PLAN_SOURCE, joints={
        1: dict(zip(COLS, (32.3, 56.3, 63.9, 1.25, 30.9, 'not stated'))),
        2: dict(zip(COLS, (48.1, 87.9, 95.0, 0.84, 67.6, 'not stated'))),
        4: dict(zip(COLS, (17.5, 34.3, 34.6, 1.73, 8.76, 'not stated'))),
        6: dict(zip(COLS, (17.5, 34.1, 34.6, 2.34, 8.76, 'not stated')))}),
}
# What RIDES ON THE ARM in plans A and B (econ's FINAL table of 2026-12-30, branch econ/arm-hold, tip 76bba991, its mass
# column and header): plan A's joint-2 unit, 2.87 kg, mass centre [-0.121, 0, 0] in joint 2's frame, rides on joint 2; 2.9 kg
# rides on the arm in A and 1.8 kg in B. B's riding mass is NOT stated per unit (no unit, mass or mass centre), so B is
# run without it. A is run twice: as first run (no unit mass on the arm) and with joint 2's unit riding.
RIDE_A_SOURCE = 'econ, 2026-12-30 (FINAL table, branch econ/arm-hold, tip 76bba991, mass column): plan A joint-2 unit 2.87 kg at [-0.121, 0, 0] in joint 2\'s frame'
PLANS['A']['riding'], PLANS['A']['riding_stated_kg'] = [], 2.9         # A as first run: the unit's mass NOT put on the arm
PLANS['B']['riding'], PLANS['B']['riding_stated_kg'] = 'not stated per unit', 1.8
PLANS['A2'] = dict(PLANS['A'], what='PLAN A with joint 2\'s unit riding', riding=[dict(joint=2, mass_kg=2.87, com_m=[-0.121, 0.0, 0.0], source=RIDE_A_SOURCE)])

# PLAN A7: a drive for ALL SEVEN joints (source: econ's message of 2026-12-30, framework branch econ/arm-hold, tip a5d24eda).
# Columns: mounting | motors | hold / rated / peak N m | speed limit rad/s | inertia at joint kg m2 | efficiency | unit mass kg
# | mass centre in the joint's frame, m ('at the base': the unit does not ride on the arm). Joint 3's rated (22.5) is BELOW
# its hold (22.9) in econ's table: kept as sent. A7 was sized for econ's task mat-assembly-move, not for this driver/dock
# task; it is run here on this task.
PLAN_A7_SOURCE = ('econ, 2026-12-30, framework branch econ/arm-hold, tip a5d24eda: "PLAN A7, task mat-assembly-move (every joint '
                  'to 1.3 rad/s in 1.5 s), 1 kg part + driver head, 10 motors, drives 14.2 kg of which 8.5 kg rides on the arm, supply '
                  'at most 400 W continuous"; SIMULATED motors, MODEL gears')
A7_NOT_CHECKED = 'NOT CHECKED: whether the maker\'s links and bearings carry 8.5 kg of drives, and room for the units at joints 3, 5, 7'
COLS7 = ('mounting', 'motors') + COLS + ('unit_kg', 'com_m')
_A7 = {1: ('on base', 2, 43.0, 44.6, 85.6, 1.29, 31.4, 0.943, 3.08, 'at the base'),
       2: ('on joint', 3, 56.4, 69.0, 112.0, 1.96, 37.5, 0.951, 4.42, [-0.151, 0.0, 0.0]),
       3: ('on joint', 1, 22.9, 22.5, 45.3, 1.31, 15.3, 0.941, 1.51, [0.0, 0.0, -0.092]),       # rated below hold: as sent
       4: ('by cord', 1, 17.6, 24.8, 34.8, 1.73, 8.76, 0.956, 1.37, 'at the base'),
       5: ('on joint', 1, 8.8, 16.2, 17.4, 4.67, 2.19, 0.953, 1.29, [0.0, 0.0, -0.081]),
       6: ('by cord', 1, 10.5, 18.0, 20.7, 3.93, 3.11, 0.954, 1.26, 'at the base'),
       7: ('on joint', 1, 8.8, 16.2, 17.4, 4.67, 2.19, 0.953, 1.29, [0.081, 0.0, 0.0])}
PLANS['A7'] = dict(what='PLAN A7 (all seven joints)', source=PLAN_A7_SOURCE, joints={n: dict(zip(COLS7, r)) for n, r in _A7.items()},
                   riding_stated_kg=8.5)
PLANS['A7']['riding'] = [dict(joint=n, mass_kg=r['unit_kg'], com_m=r['com_m'], source=PLAN_A7_SOURCE)
                         for n, r in PLANS['A7']['joints'].items() if r['mounting'] == 'on joint']
PLANS['A7'].update(not_checked=A7_NOT_CHECKED, supply_w=400)

# PLAN B7: all seven joints, SIZED FOR THIS TASK (source: econ's message of 2026-12-30 answering the A7 result; branch
# econ/arm-hold, no tip named in the message). Same columns. econ confirms the reading of the mass centre: on the unit's
# own joint axis, in the joint's frame at the joint ("sign along the axis is my layout choice of 'behind the joint'; the
# room there is not checked").
PLAN_B7_SOURCE = ('econ, 2026-12-30, framework branch econ/arm-hold (message answering the A7 result, no tip named): "B7 rows (task '
                  'mat-openarm-driver-dock-1p5s-smooth, 1 kg part + driver head, 8 motors, 12.5 kg, 7.6 kg riding, supply at most 246 W '
                  'continuous)"; SIMULATED motors, MODEL gears')
B7_NOT_CHECKED = ('NOT CHECKED (econ, of A7; nothing said otherwise for B7): whether the maker\'s links and bearings carry 7.6 kg of '
                  'drives, and room for the units at joints 3, 5, 7')
_B7 = {1: ('on base', 1, 48.7, 73.1, 96.3, 0.62, 68.2, 0.947, 2.23, 'at the base'),
       2: ('on joint', 1, 63.2, 102.2, 124.8, 0.64, 115.8, 0.942, 2.36, [-0.100, 0.0, 0.0]),
       3: ('on joint', 2, 21.5, 36.1, 42.7, 2.59, 7.86, 0.940, 2.71, [0.0, 0.0, -0.119]),
       4: ('by cord', 1, 17.5, 34.3, 34.5, 1.73, 8.76, 0.947, 1.34, 'at the base'),
       5: ('on joint', 1, 7.7, 14.8, 15.2, 5.34, 1.68, 0.950, 1.29, [0.0, 0.0, -0.081]),
       6: ('by cord', 1, 17.7, 34.6, 35.0, 2.31, 8.97, 0.948, 1.26, 'at the base'),
       7: ('on joint', 1, 8.7, 17.1, 17.3, 4.67, 2.19, 0.948, 1.27, [0.080, 0.0, 0.0])}
PLANS['B7'] = dict(what='PLAN B7 (all seven joints, sized for this task)', source=PLAN_B7_SOURCE,
                   joints={n: dict(zip(COLS7, r)) for n, r in _B7.items()}, riding_stated_kg=7.6, not_checked=B7_NOT_CHECKED, supply_w=246)
PLANS['B7']['riding'] = [dict(joint=n, mass_kg=r['unit_kg'], com_m=r['com_m'], source=PLAN_B7_SOURCE)
                         for n, r in PLANS['B7']['joints'].items() if r['mounting'] == 'on joint']
for _p in PLANS.values():
    _p['driven'] = tuple(sorted(_p['joints']))          # the joints the plan states (1-based); the others keep the maker's drives

# ---- copied from tool_scene_mujoco_selftest.py (the constants above its Sim)
CSDIR = os.path.dirname(os.path.abspath(controlspace.__file__))
ROOT = os.environ.get('ARM_MODEL_ROOT', '')
KEY, EFFORT_XML = 'openarm-right-v2', 'v2/pedestal/pedestal_effort.xml'
if not ROOT or not os.path.exists(os.path.join(ROOT, arm_models.ARMS[KEY]['fetched'], EFFORT_XML)):
    print('SKIPPED the arm model is not here: state ARM_MODEL_ROOT (the directory that holds %s)' % arm_models.ARMS[KEY]['fetched'])
    sys.exit(1)
KEPT = TM.load_file(os.path.join(CSDIR, 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
SET = json.load(open(os.path.join(CSDIR, '..', '..', 'materialsScience', 'arm_sample_sets', 'openarm_right_v2_mujoco_reachable_1kg.json')))
PID_STEP = 'pid, 16 fraction bits'
OMEGA = 12.0
JOINTS = [j['name'] for j in SET['joints']]
EFFORT = np.array([j['effort_nm'] for j in SET['joints']])
HEAD_KG, BIT_NM = 0.31, 5.0
SP = dict(J=2e-4, b=1e-3, w=40.0, period=0.005, screw_nm_per_rad=0.5, speed=30.0)
PERIODS = (0.01, 0.005, 0.002, 0.001)

# ---- this selftest's own
TASK_S, TASK_PROFILE = 1.5, 'smooth'        # the task econ sized plan B for ("this very driver/dock task at 1.5 s smooth")
RESTART_S = TM.seconds(KEPT, 'restart-drive')   # the board's restart, the profile's measured figure (action restart-drive)
STAND_S = 2.0                                # selftest choice: how long the arm stands at the dock before the standing reading
STAND_LOOK_S = 0.5                           # selftest choice: the standing torque is the mean over the last 0.5 s of that


def set_for(plan):
    """The sample set with the plan's PEAK as each driven joint's effort and its speed limit as velocity_rad_s; the
    other joints as the set states them (the maker's effort, no speed limit)."""
    s = json.loads(json.dumps(SET))
    if plan is not None:
        for n, r in plan['joints'].items():
            s['joints'][n - 1]['effort_nm'] = r['peak_nm']
            s['joints'][n - 1]['velocity_rad_s'] = r['speed_rad_s']
    return s


def ride(m, joint, kg, com):
    """A drive unit that RIDES ON THE ARM, put INTO the model as a point mass on the body the joint moves (the joint's
    child body), so gravity AND inertia about every joint upstream are the model's own (inertia_range, the loop design,
    hold_of, the paper's standing check and the run all see it). THE JOINT'S FRAME is taken as the child body's frame
    moved to the joint's anchor: the point is jnt_pos + com in body coordinates (this selftest's convention; econ's frame
    convention is NOT confirmed). The body's mass, centre of mass and inertia are combined with the point mass by the
    parallel-axis rule and diagonalised again; the caller runs mj_setConst. -> what was done."""
    jid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, joint)
    b = int(m.jnt_bodyid[jid])
    p = np.asarray(m.jnt_pos[jid], dtype=float) + np.asarray(com, dtype=float)
    m0, c0 = float(m.body_mass[b]), np.array(m.body_ipos[b], dtype=float)
    Rq = np.zeros(9)
    mujoco.mju_quat2Mat(Rq, m.body_iquat[b])
    Rq = Rq.reshape(3, 3)
    I0 = Rq @ np.diag(m.body_inertia[b]) @ Rq.T                     # the body's inertia about its own centre, body axes
    mt = m0 + kg
    c = (m0 * c0 + kg * p) / mt
    shift = lambda mm, r: mm * (float(r @ r) * np.eye(3) - np.outer(r, r))
    I = I0 + shift(m0, c0 - c) + shift(kg, p - c)
    ev, V = np.linalg.eigh(I)
    if np.linalg.det(V) < 0:
        V[:, 0] = -V[:, 0]
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, V.flatten())
    m.body_mass[b], m.body_ipos[b], m.body_inertia[b], m.body_iquat[b] = mt, c, ev, q
    return dict(joint=joint, body=mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, b), at_m=[float(v) for v in p], kg=kg, body_kg=(m0, mt))


class Sim:
    """Copied from tool_scene_mujoco_selftest.py (the model with torque motors; loads as forces), without the wall
    (not used here). New: `plan` puts a drive plan on its joints (armature, control, force and joint torque range) and
    the units that ride on the arm into the model's bodies (ride())."""

    def __init__(self, plan=None):
        self.arm = arm_models.load(KEY, ROOT, path=EFFORT_XML)
        self.m, self.d = self.arm.m, self.arm.d
        m = self.m
        self.act = {mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, int(m.actuator_trnid[a][0])): a for a in range(m.nu)}
        self.qadr = {j: int(m.jnt_qposadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, j)]) for j in JOINTS}
        self.others = [(a, int(m.jnt_dofadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, jn)])) for jn, a in self.act.items()
                       if jn not in JOINTS and m.actuator_gainprm[a][0] == 1.0 and m.actuator_biastype[a] == mujoco.mjtBias.mjBIAS_NONE]
        self.body = int(m.site_bodyid[self.arm.site])
        self.link = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, self.body)
        self.tcp = [float(v) for v in m.site_pos[self.arm.site]]
        self.maker_armature = {j: float(m.dof_armature[self.arm.dadr[k]]) for k, j in enumerate(JOINTS)}
        self.maker_range = {j: [float(v) for v in m.actuator_forcerange[self.act[j]]] for j in JOINTS}
        self.maker_joint_range = {j: [float(v) for v in m.jnt_actfrcrange[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, j)]] for j in JOINTS}
        if plan is not None:
            for n, r in plan['joints'].items():
                j = JOINTS[n - 1]
                m.dof_armature[self.arm.dadr[n - 1]] = r['inertia_kg_m2']
                m.actuator_ctrlrange[self.act[j]] = [-r['peak_nm'], r['peak_nm']]
                m.actuator_forcerange[self.act[j]] = [-r['peak_nm'], r['peak_nm']]
                m.jnt_actfrcrange[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, j)] = [-r['peak_nm'], r['peak_nm']]
        self.mass0 = float(mujoco.mj_getTotalmass(m))
        self.rides = []
        if plan is not None and isinstance(plan.get('riding'), list):
            for u in plan['riding']:
                self.rides.append(ride(m, JOINTS[u['joint'] - 1], u['mass_kg'], u['com_m']))
            mujoco.mj_setConst(m, self.d)
        self.damping = {j: float(m.dof_damping[self.arm.dadr[k]]) for k, j in enumerate(JOINTS)}
        self.loads, self.axis_link, self.react = [], None, 0.0
        self.payload_kg = 0.0
        self.sw = self.sa = self.su = 0.0
        self.screw = False
        mujoco.mj_resetData(m, self.d)
        mujoco.mj_forward(m, self.d)

    def now(self):
        return float(self.d.time)

    def read(self, j):
        return float(self.d.qpos[self.qadr[j]])

    def drive(self, j, v):
        self.d.ctrl[self.act[j]] = v

    def set_carried(self, loads):
        self.loads = [(ld['mass_kg'], np.asarray(ld['on_link_m'])) for ld in loads if ld['mass_kg'] > 0]

    def reaction(self, by, nm):
        self.react = -nm if by == 'arm' else 0.0

    def step(self):
        m, d = self.m, self.d
        for a, dof in self.others:
            lo, hi = m.actuator_ctrlrange[a]
            d.ctrl[a] = min(max(float(d.qfrc_bias[dof]), lo), hi)
        d.qfrc_applied[:] = 0
        R = d.xmat[self.body].reshape(3, 3)
        for kg, at in self.loads:
            mujoco.mj_applyFT(m, d, kg * np.asarray(m.opt.gravity), np.zeros(3), d.xpos[self.body] + R @ at, self.body, d.qfrc_applied)
        if self.payload_kg:
            mujoco.mj_applyFT(m, d, self.payload_kg * np.asarray(m.opt.gravity), np.zeros(3), d.site_xpos[self.arm.site], self.body, d.qfrc_applied)
        if self.react:
            mujoco.mj_applyFT(m, d, np.zeros(3), self.react * (R @ self.axis_link), d.xpos[self.body], self.body, d.qfrc_applied)
        mujoco.mj_step(m, d)
        res = min(SP['screw_nm_per_rad'] * max(self.sa, 0.0), abs(self.su)) if self.screw else 0.0
        self.sw += m.opt.timestep * (self.su - res - SP['b'] * self.sw) / SP['J']
        self.sa += m.opt.timestep * self.sw

    def inertia_range(self):                # copied unchanged: the diagonal of the mass matrix (armature included)
        d = mujoco.MjData(self.m)
        rows = []
        for q in [[0.0] * len(JOINTS)] + SET['poses']:
            d.qpos[:] = self.m.qpos0
            for j, v in zip(JOINTS, q):
                d.qpos[self.qadr[j]] = v
            mujoco.mj_forward(self.m, d)
            row_ = []
            for k in range(len(JOINTS)):
                e, res = np.zeros(self.m.nv), np.zeros(self.m.nv)
                e[self.arm.dadr[k]] = 1.0
                mujoco.mj_mulM(self.m, d, res, e)
                row_.append(float(res[self.arm.dadr[k]]))
            rows.append(row_)
        return {j: (min(r[k] for r in rows), max(r[k] for r in rows)) for k, j in enumerate(JOINTS)}


def joint_design_ff(name, kp, ki, kd, lower_rad, upper_rad, effort, period_s, J, tau_s=None):
    """AS.joint_design (same row-building pattern, same nodes sp, y, err, pid) with ACCELERATION FEEDFORWARD added: a
    DISCRETE state_space block 'ff' fed by sp, two states holding the last two setpoints (x1 = sp[k-1], x2 = sp[k-2]),
    output J (sp[k] - 2 sp[k-1] + sp[k-2]) / Ts^2; 'tot' = pid + ff; 'lim' clamps to +- effort; then the output.
    tau_s: a lowpass of that time constant after the block (None: none). The PID keeps its own out_min / out_max = +-
    effort and its own anti-windup, which sees ITS output only: when pid + ff is clipped by 'lim' while the PID is inside
    its limits, the integral still runs (the windup this layout allows; the run counts those periods). Chosen over
    feeding the PID a per-period limit (its second input) because that input is an UPPER limit only: the lower one would
    stay blind, so it would hide the problem on one side and not the other."""
    k = J / period_s ** 2
    nodes = [('sp', 'setpoint', dict(lo=lower_rad, hi=upper_rad, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
             ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
             ('pid', 'pid', dict(kp=kp, ki=ki, kd=kd, out_min=-effort, out_max=effort), ['err']),
             ('ff', 'state_space', dict(a=[[0.0, 0.0], [1.0, 0.0]], b=[[1.0], [0.0]], c=[-2.0 * k, k], d=[k]), ['sp'])]
    last = 'ff'
    if tau_s is not None:
        nodes.append(('ffl', 'lowpass', dict(tau_s=tau_s), ['ff']))
        last = 'ffl'
    nodes += [('tot', 'sum', dict(signs=[1, 1]), ['pid', last]), ('lim', 'limit', dict(lo=-effort, hi=effort), ['tot']),
              ('out', 'output', dict(actuator='drive', unit='N m'), ['lim'])]
    rows = [SimpleNamespace(name=n, design_name=name, kind=kd_, params_json=json.dumps(p), inputs_json=json.dumps(i)) for n, kd_, p, i in nodes]
    return CS.design_specs(SimpleNamespace(objectTables={'ControlDesign': {name: SimpleNamespace(name=name, period_s=period_s)},
                                                         'ControlNode': {r.name: r for r in rows}}), name)


def designs(sim, sset, R, tag, ff=None):
    """The loop design rule of tool_scene_mujoco_selftest.designs(), unchanged: AS.gains for the LARGEST inertia about
    the joint with the model's damping and poles at -OMEGA; the longest period in PERIODS whose derivative ratio on the
    SMALLEST inertia is at most 1. Here the inertia range and the sample set (its effort) are passed in. A joint for
    which no period passes gets None (the rule gives no loop) and is reported, not patched.
    ff None: the rule's PID alone; 'max' / 'min': the same PID with acceleration feedforward (joint_design_ff) for the
    LARGEST / SMALLEST inertia about the joint from the same range the gains use."""
    out, info = {}, {}
    for j in sset['joints']:
        n = j['name']
        g = AS.gains(R[n][1], sim.damping[n], OMEGA)
        period = next((p for p in PERIODS if AS.derivative_ratio(g['kd'], R[n][0], p) <= 1.0), None)
        info[n] = dict(g, period_s=period, ratio=None if period is None else AS.derivative_ratio(g['kd'], R[n][0], period))
        if period is not None and ff is not None:
            info[n]['J_ff'] = R[n][1] if ff == 'max' else R[n][0]
            out[n] = joint_design_ff('%s-%s-ff' % (n[-6:], tag), lower_rad=j['lower_rad'], upper_rad=j['upper_rad'], effort=j['effort_nm'],
                                     period_s=period, J=info[n]['J_ff'], **{k: v for k, v in g.items() if k != 'form'})
            continue
        out[n] = None if period is None else AS.joint_design('%s-%s' % (n[-6:], tag), lower_rad=j['lower_rad'], upper_rad=j['upper_rad'],
                                                             effort=j['effort_nm'], period_s=period, **{k: v for k, v in g.items() if k != 'form'})
    return out, info


# ---- the rows of the head and the stations: copied from tool_scene_mujoco_selftest.py (the hand, the driver, rack, dock)
probe = Sim()
z = np.asarray(probe.tcp) / np.linalg.norm(probe.tcp)
x = np.cross(z, [1.0, 0.0, 0.0] if abs(z[0]) < 0.9 else [0.0, 1.0, 0.0])
x /= np.linalg.norm(x)
M = SimpleNamespace(objectTables={c.__name__: {} for c in B.ROBOT_MOUNTS_CLASSES})


def row(cls, **k):                          # copied
    d = {p.name: p.default for p in inspect.signature(getattr(cls.__init__, '__wrapped__', cls.__init__)).parameters.values()
         if p.name not in ('self', 'manager')}
    assert not set(k) - set(d), set(k) - set(d)
    d.update(k)
    M.objectTables[cls.__name__][d['name']] = SimpleNamespace(**d)


SRC = 'selftest choice (see the head of tool_scene_mujoco_selftest.py)'
row(B.RoboticToolCoupling, name='hand', arm_ref=KEY, on_link=probe.link,
    face_json=json.dumps(dict(at_m=probe.tcp, axis=[float(v) for v in z], x_axis=[float(v) for v in x])), arm_half_mass_kg=0.0,
    head_half_mass_kg=0.0, seat='held at the hand', lock_kind='spring-latch', lock_holds_without_power='yes', lock_torque_nm='not stated',
    lock_axial_n='not stated', lock_moment_nm='not stated', repeat_m='not stated', lines_json=json.dumps([dict(name='p', kind='power')]), source=SRC)
row(B.RoboticToolHead, name='driver', coupling_ref='hand', kind='driver', mass_kg=HEAD_KG, com_json='[0, 0, 0]', tool_point_json='[0, 0, 0]',
    spindle_axis_json='[0, 0, 1]', engine_place='in-head', drive_unit_ref='its own motor', engine_at_json='[0, 0, 0]', spindle_ratio=1.0,
    spindle_efficiency='not stated', spindle_torque_nm=str(BIT_NM), spindle_speed_rad_s='not stated',
    source='shelving MICROFACTORY_CONFIG_PLAN "Tools at jigs": 0.31 kg benchmark driver; 5 N m third-party figure')
row(B.RoboticToolStation, name='rack', kind='rack-pocket', coupling_ref='hand', lock_kind='detent', lock_holds_without_power='yes',
    hold_torque_nm='not stated', hold_axial_n='not stated', hold_moment_nm='not stated', senses_seated='yes', feeds_head='no', source=SRC)
row(B.RoboticToolStation, name='dock', kind='jig-dock', coupling_ref='hand', lock_kind='vice', lock_holds_without_power='yes',
    hold_torque_nm=str(BIT_NM * 1.25), hold_axial_n='not stated', hold_moment_nm='not stated', senses_seated='yes', feeds_head='yes', source=SRC)
CP, HEAD = TH.read_coupling(M, 'hand'), TH.read_head(M, 'driver')
STATIONS = [TH.read_station(M, 'rack'), TH.read_station(M, 'dock')]
UNITS = {'its own motor': dict(mass_kg=0.0)}
# the station poses: copied (the sample that loads the shoulder most, and the one after)
order = sorted(range(len(SET['poses'])), key=lambda i: -abs(SET['torques'][i][1]))
POSE = dict(rack=dict(zip(JOINTS, SET['poses'][order[0]])), dock=dict(zip(JOINTS, SET['poses'][order[1]])))


class _HostFFCtl:
    """A controller of the loop with the host's stated torque added to its output (see HostFFLoop). Everything else is
    the wrapped controller's (reset, integral_out, values, dt)."""

    def __init__(self, ctl, loop):
        self._c, self._l = ctl, loop

    def step(self, inputs):
        out = self._c.step(inputs)
        v = float(self._l.ff_of()) if self._l.ff_of is not None else 0.0
        self._l.ff_seen = v
        return {a: (x + v if a == self._l.act else x) for a, x in out.items()}

    def __getattr__(self, name):
        return getattr(self._c, name)


class HostFFLoop(TD.TimedLoop):
    """EXPERIMENT, not in controlspace: TimedLoop with a torque STATED BY THE HOST added to the loop's output. TimedLoop.advance
    computes, when a period begins, u = ctl.step(sp, y)[drive] + carry, then clamps u to +- drive_full; here ctl.step's
    output has ff_of() added, called at that same moment, so the value is taken with the setpoint when the period begins
    and held for the whole period (zero-order hold, like the setpoint), and it goes through the same clamp and the same
    computation delay as the PID's output. A loop that is not running (off, restarting, no controller) calls no step, so
    adds nothing. The integral part (integral_out, what a swap carries over) does not include it."""
    ff_of, ff_seen = None, 0.0

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.core = _HostFFCtl(self.core, self)

    def _program(self, design):
        super()._program(design)
        self.ctl = _HostFFCtl(self.ctl, self)


def host_ff(arm, sim, j, k, mode, R):
    """The host's torque for joint j: J x the setpoint's acceleration of the move under way, from the move's own numbers
    (ArmScene.ramp = (t0, t1, from, to)): smooth s = 3 f^2 - 2 f^3 gives J (b - a)(6 - 12 f) / T^2. 0 when no move is under
    way, for a 'line' move (its acceleration is two impulses, not stated here) and for a path (follow(): not used by this
    task, left at 0). mode 'max': J the largest inertia about the joint (inertia_range); 'pose': the mass matrix's diagonal
    entry for the joint at the pose the arm IS at (mj_mulM on the live data: the joint alone, the coupling to the other
    joints left out)."""
    def f():
        r = arm.ramp
        if r is None or getattr(arm, 'route', None) or getattr(arm, 'profile', 'line') != 'smooth':
            return 0.0
        t0, t1, a, b = r
        T = t1 - t0
        fr = min(max((arm.now() - t0) / T, 0.0), 1.0)
        if mode == 'max':
            J = R[j][1]
        else:
            e, res = np.zeros(sim.m.nv), np.zeros(sim.m.nv)
            e[sim.arm.dadr[k]] = 1.0
            mujoco.mj_mulM(sim.m, sim.d, res, e)
            J = float(res[sim.arm.dadr[k]])
        return J * (b[j] - a[j]) * (6.0 - 12.0 * fr) / T ** 2
    return f


def scene(seed, plan, ff=None, host=None):
    """Copied from tool_scene_mujoco_selftest.scene() (free run refused: None), with the plan's model, sample set and
    loops. -> (ts, sim, design info), or (None, sim, info) when the rule gives no loop for some joint."""
    sim = Sim(plan)
    sim.axis_link = np.asarray(CP['frame'][2])
    sset = set_for(plan)
    R = sim.inertia_range()
    first, info = designs(sim, sset, R, 'first', ff)
    core, _i = designs(sim, sset, R, 'core', ff)
    if any(v is None for v in first.values()):
        return None, sim, info
    loops = {j['name']: (TD.TimedLoop if host is None else HostFFLoop)(KEPT, first[j['name']], core[j['name']], 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'),
                                     10, seed * 100 + i, j['effort_nm']) for i, j in enumerate(sset['joints'])}
    arm = AS.ArmScene(sset, loops, sim.now, sim.read, sim.drive, sim.step)
    if host is not None:
        for k, j in enumerate(JOINTS):
            loops[j].ff_of = host_ff(arm, sim, j, k, host, R)
    sd = TS.spindle_design('spin', 2 * SP['J'] * SP['w'] - SP['b'], SP['J'] * SP['w'] ** 2, 60.0, BIT_NM, SP['period'])
    sl = TD.TimedLoop(KEPT, sd, sd, 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'), 10, seed * 100 + 9, BIT_NM)
    ch = TH.Changer(CP, [HEAD], STATIONS, {'rack': 'driver'}, free_run_torque_nm=None)
    ts = TS.ToolScene(arm, ch, UNITS, POSE, 0.003, sim.set_carried,
                      dict(driver=dict(loop=sl, read=lambda: sim.sw, drive=lambda v: setattr(sim, 'su', v), reaction=sim.reaction)))
    arm.enable(True)
    return ts, sim, info


def prepared(seed, plan, ff=None, each=None, host=None):
    """Copied from tool_scene_mujoco_selftest.prepared(): at rest at the dock's pose, the 1 kg part held. each: called
    every step of the first second (after the dock's pose is commanded)."""
    ts_, sim_, info = scene(seed, plan, ff, host)
    if ts_ is None:
        return None, sim_, info
    for j_ in JOINTS:
        sim_.d.qpos[sim_.qadr[j_]] = POSE['dock'][j_]
    mujoco.mj_forward(sim_.m, sim_.d)
    ts_.arm.command(POSE['dock'])
    sim_.payload_kg = 1.0
    ts_.run(1.0, each)
    sim_.screw = True
    return ts_, sim_, info


# the plan: copied from tool_scene_mujoco_selftest.PLAN, the moves at TASK_S / TASK_PROFILE instead of 3 s smooth
def plan_steps(move_s):
    _to = lambda n, where, after: dict(name=n, device='arm', kind='move_to', goal=dict(pose=POSE[where], seconds=move_s, profile=TASK_PROFILE), after=after, retry=1)
    _at = lambda n, kind, st, after: dict(name=n, device='arm', kind=kind, goal=dict(station=st), after=after)
    return [_to('to the rack', 'rack', []), _at('take the driver', 'take', 'rack', ['to the rack']), _to('to the dock', 'dock', ['take the driver']),
            dict(name='drive the screw', device='arm', kind='work', after=['to the dock'],
                 goal=dict(station='dock', torque_nm=BIT_NM, speed_rad_s=SP['speed'], let_go=True, until=dict(seated_within_s=5.0))),
            _at('release', 'finish', 'dock', ['drive the screw']), _to('back to the rack', 'rack', ['release']),
            _at('put the driver back', 'put_down', 'rack', ['back to the rack'])]


PLAN = plan_steps(TASK_S)
SLOWER_STEP_S = 0.05        # selftest choice: a plan whose speeds refuse the task's moves is run again at its shortest allowed time, rounded up to this
ARGS = dict(dwell={}, settle_s=3.0, settled_rad=0.003, rest_s=0.05, stalled_rad_s=0.01)     # copied (settled_rad = min(0.003, ts.tol))


def hold_of_for(sim_):
    """Copied from tool_scene_mujoco_selftest.hold_of(), bound to one Sim: what each joint holds standing at a pose
    (the model's gravity terms, the carried weight and the part at the tool point)."""
    def hold_of(device, pose, carried_kg):
        d = mujoco.MjData(sim_.m)
        d.qpos[:] = sim_.m.qpos0
        for j in JOINTS:
            d.qpos[sim_.qadr[j]] = pose[j]
        mujoco.mj_forward(sim_.m, d)
        f = np.zeros(sim_.m.nv)
        kg = carried_kg + sim_.payload_kg
        if kg:
            mujoco.mj_applyFT(sim_.m, d, kg * np.asarray(sim_.m.opt.gravity), np.zeros(3), d.site_xpos[sim_.arm.site], sim_.body, f)
        return {j: float(d.qfrc_bias[sim_.arm.dadr[k]] - f[sim_.arm.dadr[k]]) for k, j in enumerate(JOINTS)}
    return hold_of


def plan_run(ts_, sim_, plan=PLAN, extra=None):
    """The plan carried out (as tool_scene_mujoco_selftest.plan_run), every world step measured: per joint the actuator
    force, speed, acceleration, setpoint error."""
    rec = dict(tau=[], act=[], w=[], a=[], err=[])
    blew = [None]

    def adv():
        ts_.step()
        d = sim_.d
        if blew[0] is None and not np.all(np.isfinite(d.qpos)):
            blew[0] = sim_.now()
        rec['tau'].append([float(d.qfrc_actuator[sim_.arm.dadr[k]]) for k in range(len(JOINTS))])        # what reaches the joint
        rec['act'].append([float(d.actuator_force[sim_.act[j]]) for j in JOINTS])                         # what the actuator gives
        rec['w'].append([float(d.qvel[sim_.arm.dadr[k]]) for k in range(len(JOINTS))])
        rec['a'].append([float(d.qacc[sim_.arm.dadr[k]]) for k in range(len(JOINTS))])
        rec['err'].append([abs(ts_.arm.loops[j].setpoint - sim_.read(j)) for j in JOINTS])
        if extra:
            extra()
    R = AT.run_plan(PL.Orchestrator(plan, 'halt_all'), {'arm': AT.ToolStepper(ts_, **ARGS)}, adv, ts_.arm.now, 120.0)
    return R, {k: np.asarray(v) for k, v in rec.items()}, blew[0]


def restart_standing(seed, plan, joint, ff=None, each=None, host=None):
    """The standing part of tool_scene_mujoco_selftest.restart_trial(), copied: at the dock with the 1 kg part, the
    joint's board restarts; how far the joint gives way and the tool point drops in the next 2 s, and how much of the
    drop had happened when the board was up again."""
    ts_, sim_, _i = prepared(seed, plan, ff, host=host)
    seen = dict(q=sim_.read(joint), z=float(sim_.d.site_xpos[sim_.arm.site][2]), fell=0.0, drop=0.0, down_drop=None)
    seen['up'] = ts_.arm.restart(joint) - sim_.now()

    def note(_s):
        seen['fell'] = max(seen['fell'], abs(sim_.read(joint) - seen['q']))
        seen['drop'] = max(seen['drop'], seen['z'] - float(sim_.d.site_xpos[sim_.arm.site][2]))
        if seen['down_drop'] is None and joint not in ts_.arm.not_driven():
            seen['down_drop'] = seen['drop']
        if each:
            each(ts_)
    ts_.run(sim_.now() + 2.0, note)
    return seen


MOVES = [('dock', 'rack', 0.0), ('rack', 'dock', HEAD_KG), ('dock', 'rack', HEAD_KG)]     # the plan's three moves and the head carried in each
IDEAL_N = 300                               # selftest choice: points along each move for the inverse dynamics


def ideal(sim_, move_s=TASK_S):
    """What the task's moves ask if the setpoint were followed EXACTLY: MuJoCo's inverse dynamics along each 1.5 s smooth
    move (q, its speed and acceleration from s = 3 f^2 - 2 f^3), with the 1 kg part and the head where it is carried, at
    the tool point (as hold_of). The model's damping is in it; its dry friction is left out (set to 0 for this only, then
    put back), so this is the arm's and the drives' inertia, gravity and damping. -> peak |N m| per joint."""
    m, d = sim_.m, mujoco.MjData(sim_.m)
    fl = m.dof_frictionloss.copy()
    m.dof_frictionloss[:] = 0.0
    pk = np.zeros(len(JOINTS))
    for a, b, head in MOVES:
        qa, qb = np.array([POSE[a][j] for j in JOINTS]), np.array([POSE[b][j] for j in JOINTS])
        for i in range(IDEAL_N + 1):
            f = i / IDEAL_N
            d.qpos[:], d.qvel[:], d.qacc[:] = m.qpos0, 0.0, 0.0
            for k, j in enumerate(JOINTS):
                d.qpos[sim_.qadr[j]] = qa[k] + (3 * f * f - 2 * f ** 3) * (qb[k] - qa[k])
                d.qvel[sim_.arm.dadr[k]] = (6 * f - 6 * f * f) * (qb[k] - qa[k]) / move_s
                d.qacc[sim_.arm.dadr[k]] = (6 - 12 * f) * (qb[k] - qa[k]) / move_s ** 2
            mujoco.mj_inverse(m, d)
            g = np.zeros(m.nv)
            mujoco.mj_applyFT(m, d, (1.0 + head) * np.asarray(m.opt.gravity), np.zeros(3), d.site_xpos[sim_.arm.site], sim_.body, g)
            pk = np.maximum(pk, np.abs(np.array([d.qfrc_inverse[sim_.arm.dadr[k]] - g[sim_.arm.dadr[k]] for k in range(len(JOINTS))])))
    m.dof_frictionloss[:] = fl
    return pk




# ---- every configuration: the maker's model, plan A (as first run, and with joint 2's unit riding), plan B, plan A7
CONFIGS = [('baseline', None), ('A', PLANS['A']), ('A2', PLANS['A2']), ('B', PLANS['B']), ('A7', PLANS['A7']), ('B7', PLANS['B7'])]
R0 = probe.inertia_range()
RES = {}
fmt = lambda xs, f='%.2f': ' / '.join(f % v for v in xs)
nm = lambda j: 'joint %s' % j[-1]
ALL = tuple(range(1, len(JOINTS) + 1))


def kept_txt(dn):
    keep = [n for n in ALL if n not in dn]
    return ('joints %s keep the maker\'s drives (not driven, not stated by the plan)' % ', '.join(map(str, keep))) if keep else \
        'no joint keeps the maker\'s drive'


def ride_txt(plan, sim_):
    r = plan.get('riding')
    if r == 'not stated per unit':
        return ('its riding mass (%g kg on the arm, stated) is NOT STATED PER UNIT and is not on the model' % plan['riding_stated_kg'])
    if not r:
        return ('the unit mass that rides on the arm (%g kg, stated) is NOT on the model: as first run' % plan['riding_stated_kg'])
    return ('the units that ride on the arm are IN the model (point masses at the joint\'s anchor + their mass centre in the child '
            'body\'s axes, this selftest\'s reading of "the joint\'s frame", econ\'s convention not confirmed): %s; %.2f kg in all '
            '(%g kg stated on the arm); the model\'s total mass %.3f -> %.3f kg (+%.4f)'
            % ('; '.join('joint %s %.2f kg at [%s] m on %s' % (u['joint'][-1], u['kg'], fmt(u['at_m'], '%.3f').replace(' / ', ', '), u['body'])
                         for u in sim_.rides), sum(u['kg'] for u in sim_.rides), plan['riding_stated_kg'], sim_.mass0,
               mujoco.mj_getTotalmass(sim_.m), mujoco.mj_getTotalmass(sim_.m) - sim_.mass0))


def stated(plan, dn, col):
    return np.array([plan['joints'][n][col] for n in dn], dtype=float)


check('THE PLANS AS STATED. A and B (%s) on joints 1, 2, 4, 6, joints 3, 5, 7 keeping the maker\'s drives; A7 (%s) on all seven '
      'joints (joint 3\'s rated %g N m is below its hold %g in econ\'s table: kept as sent). The maker\'s armature on joints 1..7 '
      'is %s kg m2, its motors are limited to %s N m and its joints to %s N m; plan A sets %s kg m2 and +-%s N m on joints 1/2/4/6, '
      'plan B %s kg m2 and +-%s N m, plan A7 %s kg m2 and +-%s N m on joints 1..7. The board\'s restart is %.3f ms by the timing '
      'profile (restart-drive)'
      % (PLAN_SOURCE, PLAN_A7_SOURCE, PLANS['A7']['joints'][3]['rated_nm'], PLANS['A7']['joints'][3]['hold_nm'],
         fmt(probe.maker_armature.values(), '%.3f'), fmt([r[1] for r in probe.maker_range.values()], '%g'),
         fmt([r[1] for r in probe.maker_joint_range.values()], '%g'),
         fmt(stated(PLANS['A'], PLANS['A']['driven'], 'inertia_kg_m2'), '%g'), fmt(stated(PLANS['A'], PLANS['A']['driven'], 'peak_nm'), '%g'),
         fmt(stated(PLANS['B'], PLANS['B']['driven'], 'inertia_kg_m2'), '%g'), fmt(stated(PLANS['B'], PLANS['B']['driven'], 'peak_nm'), '%g'),
         fmt(stated(PLANS['A7'], ALL, 'inertia_kg_m2'), '%g'), fmt(stated(PLANS['A7'], ALL, 'peak_nm'), '%g'), RESTART_S * 1e3),
      max(probe.maker_armature.values()) <= 0.03 and RESTART_S > 0 and PLANS['A']['driven'] == PLANS['B']['driven'] == (1, 2, 4, 6)
      and PLANS['A7']['driven'] == ALL and [u['joint'] for u in PLANS['A7']['riding']] == [2, 3, 5, 7],
      (probe.maker_armature, RESTART_S))

for tag, plan in CONFIGS:
    who = 'BASELINE (the maker\'s model)' if plan is None else plan['what']
    dn = ALL if plan is None else plan['driven']
    DJ, ks = [JOINTS[n - 1] for n in dn], [n - 1 for n in dn]
    jl = 'Joints %s' % '/'.join(map(str, dn))
    rec = RES.setdefault(tag, dict(dn=dn))
    # 1. inertia and the loops the rule then gives
    ts, sim, info = scene(1, plan)
    R = sim.inertia_range()
    rec['R'], rec['info'] = R, info
    rec['ideal'] = ideal(sim)
    no_loop = [j for j in JOINTS if info[j]['period_s'] is None]
    rides = sim.rides
    arm_now = {j: float(sim.m.dof_armature[sim.arm.dadr[k]]) for k, j in enumerate(JOINTS)}
    extra = '' if plan is None else ' %s; %s.' % (kept_txt(dn).capitalize(), ride_txt(plan, sim))
    if plan is not None and plan.get('not_checked'):
        extra += ' ' + plan['not_checked'] + '.'
    check('%s, 1. INERTIA AND LOOPS.%s %s present %s kg m2 over the %d sample poses (the maker\'s model: %s); the '
          'rule (poles at -%g rad/s for the largest inertia, the longest period with derivative ratio <= 1 on the smallest) '
          'gives kp %s N m/rad, ki %s N m/(rad s), kd %s N m s/rad, periods %s ms (ratios %s). %s'
          % (who, extra, jl, fmt(['%.3f..%.3f' % R[j] for j in DJ], '%s'), len(SET['poses']) + 1, fmt(['%.3f..%.3f' % R0[j] for j in DJ], '%s'), OMEGA,
             fmt([info[j]['kp'] for j in DJ], '%.4g'), fmt([info[j]['ki'] for j in DJ], '%.4g'), fmt([info[j]['kd'] for j in DJ], '%.4g'),
             fmt([info[j]['period_s'] * 1e3 if info[j]['period_s'] else float('nan') for j in DJ], '%g'),
             fmt([info[j]['ratio'] if info[j]['ratio'] is not None else float('nan') for j in DJ], '%.3f'),
             ('THE RULE GIVES NO LOOP for %s: no period passes; this plan stops here' % ', '.join(nm(j) for j in no_loop)) if no_loop else
             'Every joint gets a loop'),
          all(R[j][0] <= R[j][1] for j in JOINTS)
          # the units' mass: the model's total rose by exactly their sum, and each child body by its unit
          and abs(mujoco.mj_getTotalmass(sim.m) - sim.mass0 - sum(u['kg'] for u in rides)) < 1e-9
          and all(abs(u['body_kg'][1] - u['body_kg'][0] - u['kg']) < 1e-12 for u in rides)
          # the armature: with nothing riding the inertia rises by exactly the armature's change; with a unit riding, by at least that
          and all(((R[j][0] - R0[j][0]) - (arm_now[j] - probe.maker_armature[j])) > -1e-9 and
                  (rides or abs((R[j][0] - R0[j][0]) - (arm_now[j] - probe.maker_armature[j])) < 1e-6) for j in JOINTS)
          and (plan is None or all(
              abs(sim.m.actuator_ctrlrange[sim.act[j]][1] - p_) + abs(sim.m.actuator_forcerange[sim.act[j]][1] - p_)
              + abs(sim.m.jnt_actfrcrange[mujoco.mj_name2id(sim.m, mujoco.mjtObj.mjOBJ_JOINT, j)][1] - p_) < 1e-12
              and abs(arm_now[j] - plan['joints'][n]['inertia_kg_m2']) < 1e-12
              for n, j, p_ in ((n, JOINTS[n - 1], plan['joints'][n]['peak_nm']) for n in dn))), (R, R0, rides))
    if no_loop:
        rec['stopped'] = 'no loop'
        continue

    # 2. the paper screen
    ts, sim, _i = prepared(5, plan)
    hold_of = hold_of_for(sim)
    limit = {} if plan is None else {'arm': {JOINTS[n - 1]: r['hold_nm'] for n, r in plan['joints'].items()}}
    SCR = AT.screen(lambda: PL.Orchestrator(PLAN, 'halt_all'), {'arm': TS.paper(ts)}, ARGS, standing=dict(hold_of=hold_of, limit=limit))
    least = {}
    for a, b in (('dock', 'rack'), ('rack', 'dock')):
        s_, unk = ts.arm.least_seconds([POSE[a], POSE[b]], TASK_PROFILE)
        ask, _f, _u = ts.arm.speeds([POSE[a], POSE[b]], TASK_S, TASK_PROFILE)
        binds = None if s_ is None else max((j for j in JOINTS if ts.arm.spec[j].get('velocity_rad_s') is not None),
                                            key=lambda j: ask[j] / ts.arm.spec[j]['velocity_rad_s'])
        least['%s to %s' % (a, b)] = (s_, binds, unk)
    worst_move = max(least.items(), key=lambda kv: kv[1][0] or 0.0)
    over = SCR['stands_over']
    hold_bad = sorted({(s_, j) for s_, rows in over.items() for r_ in rows for j in JOINTS if "'%s'" % j in r_})
    rec.update(scr=SCR, least=least, over=over)
    if plan is None:
        # the row a drive plan should be sized for: the worst each joint is asked over the named tasks (the maker's arm, no
        # drive units riding: a plan that puts units on the arm raises the holds of the joints before them)
        sp0 = {j: ts.arm.loops[j].setpoint for j in JOINTS}
        SCR3 = AT.screen(lambda: PL.Orchestrator(plan_steps(3.0), 'halt_all'), {'arm': TS.paper(ts)}, ARGS, standing=dict(hold_of=hold_of, limit={}))
        NAMED = {'driver/dock, moves %.1f s %s' % (TASK_S, TASK_PROFILE): dict(steps=PLAN, start_pose={'arm': sp0}, stands=SCR['stands']),
                 'driver/dock, moves 3.0 s %s (tool_scene_mujoco_selftest)' % TASK_PROFILE: dict(steps=plan_steps(3.0), start_pose={'arm': sp0}, stands=SCR3['stands'])}
        ENV = EN.envelope(NAMED)
        ej = ENV['joints']['arm']
        rec['envelope'] = ENV
        col = lambda k, f='%.3g': ' / '.join('not asked' if ej[j][k] is None else f % ej[j][k] for j in JOINTS)
        check('THE ROW TO SIZE DRIVES FOR, the worst each joint is asked over the named tasks (%s), joints 1..7, read off the plans on '
              'paper (ao_envelope): setpoint speed %s rad/s, reached from rest in %s s (mean %s rad/s2, at an instant %s rad/s2), '
              'longest move %s rad, hold standing still %s N m (the twin, the maker\'s arm with what each step carries, NO drive units '
              'riding). The speed and its time come from "%s". Not in the row: %s'
              % ('; '.join(sorted(NAMED)), col('speed_rad_s'), col('reach_s'), col('mean_accel_rad_s2'), col('peak_accel_rad_s2'),
                 col('travel_rad'), col('hold_nm'), ej[JOINTS[2]]['accel_from'][1], '; '.join(ENV['not_stated']) or 'nothing'),
              all(ej[j]['speed_rad_s'] is not None and ej[j]['hold_nm'] is not None and ej[j]['reach_s'] == TASK_S / 2.0 for j in JOINTS)
              and not ENV['steps_in_speed']
              and all(abs(ej[j]['speed_rad_s'] - 1.5 * max(abs(POSE['rack'][j] - POSE['dock'][j]), abs(POSE['rack'][j] - sp0[j])) / TASK_S) < 1e-9 for j in JOINTS),
              ENV)
    keep = [n for n in ALL if n not in dn]
    if plan is None:
        speed_txt = ('the maker\'s model states no speed limit: the 1.5 s move is not held to one (%d joints named)'
                     % len({j for v in least.values() for j in v[2]}))
        hold_txt = 'it states no hold at rest: all %d joints named, nothing passed by default' % len([x for x in SCR['not_stated'] if 'at rest' in x])
    else:
        speed_txt = ('the %.1f s %s moves are %s by the stated speeds (the shortest they allow: %s%s)'
                     % (TASK_S, TASK_PROFILE, 'ALLOWED' if worst_move[1][0] <= TASK_S + 1e-9 else 'NOT MET: REFUSED',
                        '; '.join('%s %.3f s, bound by %s' % (k, v[0], nm(v[1])) for k, v in least.items()),
                        ('; joints %s state none and are named' % ', '.join(map(str, keep))) if keep else ''))
        hold_txt = (('NOT MET: %s' % '; '.join('after "%s" %s' % (s_, nm(j)) for s_, j in hold_bad)) if hold_bad else
                    'every step ends within the HOLD column') + ' (the most each of %s stands at over the steps: %s N m against %s)' % (
            jl.lower(), fmt([max(abs(v['arm'][j]) for v in SCR['stands'].values() if v.get('arm')) for j in DJ]),
            fmt(stated(plan, dn, 'hold_nm'), '%g'))
    refused_speed = [s_ for s_, why in SCR['refused'].items() if 'faster than' in why]
    check('%s, 2. ON PAPER: %s; standing, %s. The screen %s (%d steps refused%s)'
          % (who, speed_txt, hold_txt, 'passes' if SCR['ok'] else 'DOES NOT PASS', len(SCR['refused']),
             (': ' + '; '.join('"%s" %s' % (k, v[:90]) for k, v in SCR['refused'].items())) if SCR['refused'] else ''),
          bool(SCR['stands']) and (plan is None or (bool(refused_speed) == (worst_move[1][0] > TASK_S + 1e-9))) and (bool(over) == bool(hold_bad))
          and (SCR['ok'] or bool(SCR['refused']) or bool(over)), (SCR['refused'], over, least))

    # 3. the run: the task as it is; if the plan's speeds refuse its moves, the same task again at the shortest time they allow
    RUN, m_, blew = plan_run(ts, sim)
    first_txt, move_s = '', TASK_S
    rec['run15'] = RUN
    if plan is not None:
        # the plan against the row, on paper (three lower bounds a joint): what it calls short must not complete in the run
        SO = EN.short_of(RES['baseline']['envelope']['joints']['arm'],
                         {JOINTS[n - 1]: dict(speed_rad_s=r['speed_rad_s'], hold_nm=r['hold_nm'], peak_nm=r['peak_nm'], inertia_kg_m2=r['inertia_kg_m2'])
                          for n, r in plan['joints'].items()})
        rec['short_of'] = SO
        check('%s, 2b. AGAINST THE ROW ON PAPER (ao_envelope.short_of: speed, hold, and the drive\'s own inertia x the setpoint\'s '
              'greatest speeding-up against its peak; lower bounds, so "short" is certain and "not refuted" proves nothing): %s; not '
              'refuted: %s%s. The run at %.1f s then %s'
              % (who, ('SHORT: ' + '; '.join('%s (%s)' % (nm(j), ', '.join(w)) for j, w in sorted(SO['short'].items()))) if SO['short'] else 'nothing short',
                 ', '.join(nm(j) for j in SO['not_refuted']) or 'none',
                 ('; no drive stated for %d joints' % len([u for u in SO['not_stated'] if 'no drive' in u])) if SO['not_stated'] else '',
                 TASK_S, 'COMPLETES' if RUN['outcome']['complete'] else 'DOES NOT COMPLETE'),
              not (SO['short'] and RUN['outcome']['complete']) and len(SO['short']) + len(SO['not_refuted']) == len(dn), SO)
    if plan is not None and worst_move[1][0] > TASK_S + 1e-9:
        stopped0 = '; '.join('"%s" %s' % (k, v[:100]) for k, v in RUN['outcome'].get('stopped', {}).items())
        move_s = float(np.ceil(worst_move[1][0] / SLOWER_STEP_S - 1e-9) * SLOWER_STEP_S)
        first_txt = ('AT %.1f s: NOT MET: %s (stopped: %s). The figures below are of the same task with moves of %.2f s, the '
                     'shortest the stated speeds allow (%.3f s) rounded up to %.2f s (selftest choice): '
                     % (TASK_S, 'DOES NOT COMPLETE' if not RUN['outcome']['complete'] else 'completes', stopped0 or 'none', move_s,
                        worst_move[1][0], SLOWER_STEP_S))
        ts, sim, _i = prepared(5, plan)
        RUN, m_, blew = plan_run(ts, sim, plan_steps(move_s))
        rec['ideal'] = ideal(sim, move_s)
    rec['run'], rec['move_s'] = RUN, move_s
    tau, w, acc, err = m_['tau'], m_['w'], m_['a'], m_['err']
    pk = np.abs(tau).max(axis=0)
    rms = np.sqrt((tau ** 2).mean(axis=0))
    wpk = np.abs(w).max(axis=0)
    arm_ = np.array([float(sim.m.dof_armature[sim.arm.dadr[k]]) for k in range(len(JOINTS))])
    ipk = np.abs(tau).argmax(axis=0)
    share_at_pk = np.array([arm_[k] * acc[ipk[k], k] / tau[ipk[k], k] if tau[ipk[k], k] else float('nan') for k in range(len(JOINTS))])
    arm_pk = (np.abs(acc) * arm_).max(axis=0)
    lim_ = np.array([abs(float(sim.m.actuator_forcerange[sim.act[j]][1])) for j in JOINTS])
    at_lim = (np.abs(tau) >= lim_ * (1 - 1e-6)).sum(axis=0) * sim.m.opt.timestep        # seconds each joint's torque stood at its limit
    pw = np.clip(tau * w, 0.0, None).sum(axis=1)       # mechanical power the drives deliver at the joints (W), each step
    rec.update(at_lim=at_lim, pk=pk, rms=rms, wpk=wpk, err=err.max(axis=0), share=share_at_pk, arm_pk=arm_pk, complete=RUN['outcome']['complete'],
               blew=blew, pw=(float(pw.max()), float(pw.mean())))
    over_speed = {r_['step']: r_['over_speed'] for r_ in RUN['steps'] if r_.get('over_speed')}
    if plan is None:
        vs = 'the maker\'s limits %s N m (peak %s of them)' % (fmt(EFFORT[ks], '%g'), fmt(pk[ks] / EFFORT[ks]))
        id_txt = '%s N m (%s of the maker\'s limits)' % (fmt(rec['ideal'][ks]), fmt(rec['ideal'][ks] / EFFORT[ks]))
        sp_txt = 'no speed limit stated'
    else:
        f_pk, f_rms, f_w = pk[ks] / stated(plan, dn, 'peak_nm'), rms[ks] / stated(plan, dn, 'rated_nm'), wpk[ks] / stated(plan, dn, 'speed_rad_s')
        bad = ['%s asks %.2f times its peak' % (nm(DJ[i]), f_pk[i]) for i in range(len(dn)) if f_pk[i] >= 1 - 1e-6] + \
              ['%s RMS %.2f times its rated' % (nm(DJ[i]), f_rms[i]) for i in range(len(dn)) if f_rms[i] > 1] + \
              ['%s turns %.2f times its speed limit' % (nm(DJ[i]), f_w[i]) for i in range(len(dn)) if f_w[i] > 1]
        vs = ('PEAK %s of the peak column, RMS %s of the rated column (efficiency %s: not applied)%s'
              % (fmt(f_pk), fmt(f_rms), fmt([plan['joints'][n]['efficiency'] for n in dn], '%s'),
                 ('; NOT MET: ' + '; '.join(bad)) if bad else ''))
        sp_txt = 'peak speed %s of the speed limit' % fmt(f_w)
        f_id = rec['ideal'][ks] / stated(plan, dn, 'peak_nm')
        id_txt = '%s N m (%s of the peak column%s)' % (fmt(rec['ideal'][ks]), fmt(f_id), ('; NOT MET: ' + '; '.join(
            '%s %.2f times its peak' % (nm(DJ[i]), f_id[i]) for i in range(len(dn)) if f_id[i] > 1)) if np.any(f_id > 1) else '')
    # what the LOOP asks over what the move asks: the run's peak torque over the peak of exact following, per joint. A drive
    # plan's margin on the move followed exactly must cover this ratio. A joint at its torque limit in the run is capped, so
    # its ratio is a lower bound and is marked.
    rec['loop_over'] = pk[ks] / rec['ideal'][ks]
    id_txt += '; THE LOOP\'S RATIO, run peak over exact-following peak: %s%s' % (
        fmt(rec['loop_over']), '' if not np.any(at_lim[ks] > 0) else ' (a lower bound for %s, capped at the torque limit)' % ', '.join(
            nm(DJ[i]) if plan is not None else str(JOINTS[i]) for i in range(len(ks)) if at_lim[ks][i] > 0))
    stopped = '; '.join('"%s" %s' % (k, v[:80]) for k, v in RUN['outcome'].get('stopped', {}).items())
    check('%s, 3. THE RUN (7 steps, moves %.1f s %s, from the dock with the 1 kg part): %s%s in %.2f s%s. %s ask '
          'peak %s N m, RMS %s N m, at the torque limit for %s s: %s. Peak speed %s rad/s (%s)%s; worst following error %s rad (all 7 joints: %.4f). '
          'ESTIMATE (armature x measured joint acceleration) of the torque spent on the drive\'s own inertia: at each '
          'joint\'s peak-torque moment %s of it; its largest anywhere %s N m. The moves FOLLOWED EXACTLY (inverse dynamics of the '
          'setpoint, dry friction left out) would ask at most %s: what the run asks beyond that is the loops\' doing. Mechanical '
          'power the drives deliver at the joints (no losses: efficiency not applied), all seven summed: peak %.0f W, mean %.0f W%s'
          % (who, TASK_S, TASK_PROFILE, first_txt, 'COMPLETES' if RUN['outcome']['complete'] else 'NOT MET: DOES NOT COMPLETE', RUN['time_s'],
             (' (stopped: %s)' % stopped) if stopped else '', jl, fmt(pk[ks]), fmt(rms[ks]), fmt(at_lim[ks], '%.3f'), vs, fmt(wpk[ks]), sp_txt,
             ('; seen over a speed limit in %s' % ', '.join(over_speed)) if over_speed else '',
             fmt(err.max(axis=0)[ks], '%.4f'), err.max(), fmt(share_at_pk[ks], '%+.2f'), fmt(arm_pk[ks]), id_txt, rec['pw'][0], rec['pw'][1],
             ('; econ states a supply of at most %g W continuous, electrical, which this is not. %s' % (plan['supply_w'], plan['not_checked'])) if plan is not None and plan.get('supply_w') else ''),
          len(tau) > 0 and blew is None and (plan is not None or RUN['outcome']['complete'])
          and all(pk[k] <= abs(sim.m.actuator_forcerange[sim.act[JOINTS[k]]][1]) + 1e-9 for k in range(len(JOINTS)))
          and np.abs(m_['act'] - tau).max() < 1e-9 and (not first_txt or move_s >= worst_move[1][0] - 1e-9),
          (RUN['outcome'], blew))

    # 4. standing at the dock with the 1 kg part
    ts4, sim4, _i = prepared(11, plan)
    look = []
    t_end = sim4.now() + STAND_S
    ts4.run(t_end, lambda s: look.append([s.arm.loops[j].output for j in JOINTS]) if sim4.now() > t_end - STAND_LOOK_S else None)
    cmd = np.abs(np.mean(look, axis=0))
    swing = np.ptp(np.asarray(look), axis=0)          # how far the command moves while standing (max - min)
    tw = hold_of_for(sim4)('arm', POSE['dock'], ts4.carried_kg())
    rec['stand'], rec['swing'] = cmd, swing
    if plan is None:
        st_txt = 'the maker\'s model states no hold at rest (its effort limits %s N m are for turning)' % fmt(EFFORT[ks], '%g')
    else:
        f_h = cmd[ks] / stated(plan, dn, 'hold_nm')
        rec['f_hold'] = f_h
        st_txt = '%s of the HOLD column%s' % (fmt(f_h), ('; NOT MET: ' + '; '.join('%s stands at %.2f times its hold' % (nm(DJ[i]), f_h[i])
                                                                                 for i in range(len(dn)) if f_h[i] > 1)) if np.any(f_h > 1) else '')
    check('%s, 4. STANDING at the dock with the 1 kg part (no head: it is in the rack; %.1f s, the mean of the last %.1f s; selftest choices): %s '
          'are commanded %s N m (moving %s N m from least to most meanwhile; the twin, on the same model, says %s N m), %s'
          % (who, STAND_S, STAND_LOOK_S, jl.lower(), fmt(cmd[ks]), fmt(swing[ks]), fmt([abs(tw[j]) for j in DJ]), st_txt),
          len(look) > 0 and np.all(np.abs(cmd[ks] - np.abs([tw[j] for j in DJ])) < 0.5 + 0.05 * np.abs([tw[j] for j in DJ])),
          (cmd, tw))

    # 5. a board restart at joint 2, standing
    RS = restart_standing(13, plan, JOINTS[1])
    rec['restart'] = RS
    base = RES['baseline'].get('restart')
    check('%s, 5. JOINT 2\'S BOARD RESTARTS standing at the dock with the 1 kg part (undriven %.3f ms): the joint gives way '
          '%.5f rad and the tool point drops %.3f mm in 2 s (%.3f mm by the time the board is up)%s'
          % (who, RS['up'] * 1e3, RS['fell'], RS['drop'] * 1e3, RS['down_drop'] * 1e3,
             '' if plan is None else '; the maker\'s model: %.3f mm (%.3f mm by then), so %.2f times it. Only the plan\'s inertia, '
             'peak and riding masses are on the model: what its gear and motor add in friction, or hold while undriven, is not '
             'stated; the maker\'s damping and dry friction are kept'
             % (base['drop'] * 1e3, base['down_drop'] * 1e3, RS['drop'] / base['drop'] if base['drop'] else float('nan'))),
          abs(RS['up'] - RESTART_S) < 1e-9 and RS['down_drop'] is not None and 0 <= RS['down_drop'] <= RS['drop'] + 1e-12,
          RS)

# ---- PLAN B7 WITH ACCELERATION FEEDFORWARD. The finding above: with the heavy drives the loops ask more than the move
# followed exactly would (THE LOOP'S RATIO). The classical cure: the loop adds J x the setpoint's acceleration to its
# output (joint_design_ff), J stated by rule, not tuned: the LARGEST inertia about the joint from inertia_range (the figure
# the gains use), and as a second variant the SMALLEST, to show the sensitivity. B7 only, the same task (1.5 s smooth).
P7, BASE7 = PLANS['B7'], RES['B7']
FF_LOOK = 5                      # selftest choice: the periods looked at after a jump of the setpoint or a restart
LP_TAU_S = 0.05                  # selftest choice: the ONE cure tried for a coarse setpoint (a lowpass of 5 periods of 10 ms)
FF = {}


def period_watch(store, joints=None):
    """-> each(s): per joint, once per loop period, (period number, pid, ff, tot) of the controller running."""
    last = {}

    def each(s):
        for k, j in enumerate(JOINTS):
            if joints is not None and j not in joints:
                continue
            lp = s.arm.loops[j]
            if lp.source == 'none' or not lp.enable or lp.periods == last.get(j):
                continue
            last[j] = lp.periods
            v = lp._active().values
            store.setdefault(j, []).append((lp.periods, v.get('pid', 0.0), v.get('ff', 0.0), v.get('tot', 0.0)))
    return each


for var in ('max', 'min'):
    vtxt = 'J the %s inertia about each joint' % ('LARGEST' if var == 'max' else 'SMALLEST')
    who = 'PLAN B7 WITH ACCELERATION FEEDFORWARD (%s)' % vtxt
    rec = FF.setdefault(var, {})
    # the run, from the dock with the 1 kg part, as check 3
    kick = {}
    ts, sim, info = prepared(5, P7, var, each=period_watch(kick))
    rec['J'] = [info[j]['J_ff'] for j in JOINTS]
    per = {}
    ts_box = [ts]
    w_ = period_watch(per)
    RUN, m_, blew = plan_run(ts, sim, PLAN, extra=lambda: w_(ts_box[0]))
    tau, err = m_['tau'], m_['err']
    pk, rms = np.abs(tau).max(axis=0), np.sqrt((tau ** 2).mean(axis=0))
    lim_ = np.array([abs(float(sim.m.actuator_forcerange[sim.act[j]][1])) for j in JOINTS])
    at_lim = (np.abs(tau) >= lim_ * (1 - 1e-6)).sum(axis=0) * sim.m.opt.timestep
    eff = stated(P7, ALL, 'peak_nm')
    ffpk = np.array([max(abs(r[2]) for r in per[j]) for j in JOINTS])
    clip = np.array([sum(1 for r in per[j] if abs(r[3]) > eff[k] * (1 + 1e-9) and abs(r[1]) < eff[k] * (1 - 1e-9)) for k, j in enumerate(JOINTS)])
    kick5 = np.array([max([abs(r[2]) for r in kick[j][:FF_LOOK]] or [0.0]) for j in JOINTS])
    at_top = {j: max(per[j], key=lambda r: abs(r[3])) for j in JOINTS[:3]}       # the period of the largest pid + ff (joints 1..3)
    rec.update(pk=pk, rms=rms, at_lim=at_lim, err=err.max(axis=0), loop_over=pk / BASE7['ideal'], ffpk=ffpk, clip=clip, kick=kick5,
               complete=RUN['outcome']['complete'], time_s=RUN['time_s'])
    f_pk, f_rms = pk / eff, rms / stated(P7, ALL, 'rated_nm')
    bad = ['%s asks %.2f times its peak' % (nm(JOINTS[i]), f_pk[i]) for i in range(7) if f_pk[i] >= 1 - 1e-6] + \
          ['%s RMS %.2f times its rated' % (nm(JOINTS[i]), f_rms[i]) for i in range(7) if f_rms[i] > 1]
    better = rec['loop_over'] < BASE7['loop_over'] - 1e-9
    stopped = '; '.join('"%s" %s' % (k, v[:80]) for k, v in RUN['outcome'].get('stopped', {}).items())
    check('%s, THE RUN (7 steps, moves %.1f s %s, from the dock with the 1 kg part; feedforward J %s kg m2): %s in %.2f s%s. '
          'Joints 1..7 ask peak %s N m, %s of the peak column (without: %s)%s; RMS %s of the rated column (without: %s); at the '
          'torque limit for %s s (without: %s). THE LOOP\'S RATIO, run peak over exact-following peak: %s (without: %s): %s. '
          'Worst following error %s rad, %.4f at most (without: %.4f). The feedforward term peaks at %s N m against the exact '
          'inverse-dynamics peak %s N m. Periods in which the final limit clipped pid + ff while the PID was inside its own '
          'limits (its integral then runs on): %s. In the period of the largest pid + ff, joints 1/2/3 have pid %s and ff %s N m. At the start, the dock\'s pose COMMANDED AT ONCE (a jump of the setpoint) '
          'gives the feedforward %s N m at most in its first %d periods%s'
          % (who, TASK_S, TASK_PROFILE, fmt(rec['J'], '%.3g'), 'COMPLETES' if RUN['outcome']['complete'] else 'NOT MET: DOES NOT COMPLETE',
             RUN['time_s'], (' (stopped: %s)' % stopped) if stopped else '', fmt(pk), fmt(f_pk), fmt(BASE7['pk'] / eff),
             ('; NOT MET: ' + '; '.join(bad)) if bad else '', fmt(f_rms), fmt(BASE7['rms'] / stated(P7, ALL, 'rated_nm')),
             fmt(at_lim, '%.3f'), fmt(BASE7['at_lim'], '%.3f'), fmt(rec['loop_over']), fmt(BASE7['loop_over']),
             'lower at every joint' if better.all() else 'NOT LOWER at %s' % ', '.join(nm(JOINTS[i]) for i in range(7) if not better[i]),
             fmt(rec['err'], '%.4f'), rec['err'].max(), BASE7['err'].max(), fmt(ffpk), fmt(BASE7['ideal']), fmt(clip, '%d'),
             fmt([at_top[j][1] for j in JOINTS[:3]], '%+.1f'), fmt([at_top[j][2] for j in JOINTS[:3]], '%+.1f'),
             fmt(kick5, '%.3g'), FF_LOOK, ' (A KICK: a FINDING; it is cut to the drive\'s peak by the limit)' if np.any(kick5 > eff) else ''),
          len(tau) > 0 and blew is None and all(len(per[j]) > 0 for j in JOINTS)
          and all(pk[k] <= lim_[k] + 1e-9 for k in range(7)) and np.abs(m_['act'] - tau).max() < 1e-9, (RUN['outcome'], blew))

    # standing at the dock: the term must be 0 when the setpoint stands still
    stand = {}
    ts4, sim4, _i = prepared(11, P7, var)
    look = []
    t_end = sim4.now() + STAND_S
    sw_ = period_watch(stand)

    def each4(s):
        sw_(s)
        if sim4.now() > t_end - STAND_LOOK_S:
            look.append([s.arm.loops[j].output for j in JOINTS])
    stand.clear()
    ts4.run(t_end, each4)
    cmd = np.abs(np.mean(look, axis=0))
    ff_st = np.array([max(abs(r[2]) for r in stand[j]) for j in JOINTS])
    rec['stand'], rec['ff_stand'] = cmd, ff_st
    check('%s, STANDING at the dock with the 1 kg part (%.1f s, the mean of the last %.1f s): joints 1..7 are commanded %s N m '
          '(without the feedforward: %s), %s of the HOLD column; the feedforward term while standing is at most %s N m'
          % (who, STAND_S, STAND_LOOK_S, fmt(cmd), fmt(BASE7['stand']), fmt(cmd / stated(P7, ALL, 'hold_nm')), fmt(ff_st, '%.2g')),
          len(look) > 0 and np.all(ff_st <= 1e-6), ff_st)

    # joint 2's board restarts while standing: the block's two states start at 0 on the core (TimedLoop.restart / hold)
    rst = {}
    RS = restart_standing(13, P7, JOINTS[1], var, each=period_watch(rst, [JOINTS[1]]))
    k5 = [r[2] for r in rst.get(JOINTS[1], [])[:FF_LOOK]]
    rec['restart'], rec['restart_ff'] = RS, k5
    check('%s, JOINT 2\'S BOARD RESTARTS standing at the dock (undriven %.3f ms; it comes up on its core, the same design, its '
          'states at 0): the feedforward term in its first %d periods is %s N m (joint 2\'s peak is %g N m)%s; the tool point '
          'drops %.3f mm in 2 s (without the feedforward: %.3f mm)'
          % (who, RS['up'] * 1e3, FF_LOOK, fmt(k5, '%.4g'), eff[1],
             ': A KICK, a FINDING (the states hold 0, not the setpoint, so the first second difference is J q / Ts^2)' if k5 and max(abs(v) for v in k5) > 1.0 else '',
             RS['drop'] * 1e3, BASE7['restart']['drop'] * 1e3),
          len(k5) == FF_LOOK and abs(RS['up'] - RESTART_S) < 1e-9, (k5, RS))

# ---- the same feedforward ON THE BOARD'S NUMBER FORMAT (offline, no MuJoCo): the design compiled at the profile's fraction
# bits (control_fixed), its image checked at the profile's capacities (control_vm), and the integer model fed the
# setpoint of the dock-to-rack move sampled at the loop's period, the measurement equal to it (the PID's error 0), so
# what comes out is the feedforward alone. Against the move's exact J x acceleration.
FRAC, CAPS_ = KEPT['implementation']['frac_bits'], KEPT['implementation']['caps']
_s7 = Sim(P7)
_R7 = _s7.inertia_range()
_set7 = set_for(P7)
_d7, _i7 = designs(_s7, _set7, _R7, 'fx', 'max')
BOARD = {}
STAND_N = 300        # selftest choice: periods standing before the move, so the block's start from 0 (a kick) has died out of the lowpass
for k, j in enumerate(JOINTS):
    jj, inf = _set7['joints'][k], _i7[j]
    Ts, J = inf['period_s'], inf['J_ff']
    qa, qb = POSE['dock'][j], POSE['rack'][j]
    n_mv = int(round(TASK_S / Ts))
    seq = [qa] * STAND_N + [qa + (3 * (i / n_mv) ** 2 - 2 * (i / n_mv) ** 3) * (qb - qa) for i in range(1, n_mv + 1)] + [qb] * 20
    exact = [0.0] * STAND_N + [J * (6 - 12 * (i / n_mv)) * (qb - qa) / TASK_S ** 2 for i in range(1, n_mv + 1)] + [0.0] * 20
    row_ = dict(J=J, Ts=Ts, count_nm=J * 2.0 ** -FRAC / Ts ** 2)
    for tag_, tau_ in (('plain', None), ('lowpass', LP_TAU_S)):
        dsg = _d7[j] if tau_ is None else joint_design_ff('%s-fx-lp' % j[-6:], lower_rad=jj['lower_rad'], upper_rad=jj['upper_rad'], effort=jj['effort_nm'],
                                                         period_s=Ts, J=J, tau_s=tau_, **{kk: v for kk, v in inf.items() if kk in ('kp', 'ki', 'kd')})
        try:
            prog = FX.compile_design(dsg, FRAC)
            code, words = VM.check(VM.image(prog), CAPS_)
        except ValueError as e:
            row_[tag_] = dict(refused=str(e))
            continue
        fc, fl = FX.FixedController(prog), CS.Controller(dsg)
        got, flt = [], []
        for q in seq:
            fc.step({'sp': q, 'y': q})
            fl.step({'sp': q, 'y': q})
            got.append(fc.values['ffl' if tau_ else 'ff'] * prog['lsb'])
            flt.append(fl.values['ffl' if tau_ else 'ff'])
        mv = slice(STAND_N + 2, STAND_N + n_mv)   # the move, past its first two periods (the second difference starts half way)
        e_fx = max(abs(a - b) for a, b in zip(got[mv], exact[mv]))
        e_fl = max(abs(a - b) for a, b in zip(flt[mv], exact[mv]))
        row_[tag_] = dict(vm=words, overflow=fc.overflow, peak=max(abs(v) for v in got[mv]), err_fx=e_fx, err_fl=e_fl,
                          first=max(abs(v) for v in got[:FF_LOOK]))
    BOARD[j] = row_
exact_pk = [max(abs(BOARD[j]['J'] * 6 * (POSE['rack'][j] - POSE['dock'][j]) / TASK_S ** 2), 0.0) for j in JOINTS]
desc = lambda r: ('REFUSED: %s' % r['refused'][:80]) if 'refused' in r else ('%s%s, peak %.3g, off the exact by %.3g (float: %.3g)'
                                                                            % (r['vm'], ', OVERFLOW' if r['overflow'] else '', r['peak'], r['err_fx'], r['err_fl']))
spiky = [j for j in JOINTS if 'refused' not in BOARD[j]['plain'] and BOARD[j]['plain']['err_fx'] > 0.5 * exact_pk[JOINTS.index(j)]]
cured = [j for j in spiky if 'refused' not in BOARD[j]['lowpass'] and BOARD[j]['lowpass']['err_fx'] <= 0.5 * exact_pk[JOINTS.index(j)]]
check('PLAN B7 WITH ACCELERATION FEEDFORWARD ON THE BOARD\'S NUMBER FORMAT (%d fraction bits and the capacities of the profile '
      '%s; J the largest; the dock-to-rack move sampled at each loop\'s period, the PID\'s error held at 0): one count of the '
      'setpoint (2^-%d rad) is worth %s N m of feedforward at joints 1..7 (J / Ts^2 x one count). The exact peak J x '
      'acceleration is %s N m. Per joint, the interpreter\'s check and the integer model\'s feedforward: %s. %s. With a '
      'lowpass of %g s after the block (the one cure tried, a selftest choice): %s. %s'
      % (FRAC, KEPT['name'], FRAC, fmt([BOARD[j]['count_nm'] for j in JOINTS], '%.3g'), fmt(exact_pk, '%.3g'),
         '; '.join('%s %s' % (nm(j), desc(BOARD[j]['plain'])) for j in JOINTS),
         ('TOO COARSE: at %s the integer feedforward is off the exact by more than half its peak' % ', '.join(nm(j) for j in spiky)) if spiky else
         'Every joint within half its exact peak',
         LP_TAU_S, '; '.join('%s %s' % (nm(j), desc(BOARD[j]['lowpass'])) for j in JOINTS),
         ('it CURES %s' % ', '.join(nm(j) for j in cured) if cured else 'it CURES NONE') + (' and NOT %s' % ', '.join(nm(j) for j in spiky if j not in cured) if set(spiky) - set(cured) else '')
         if spiky else ''),
      all(('refused' in BOARD[j][t]) or BOARD[j][t]['err_fl'] < 0.05 * max(exact_pk[JOINTS.index(j)], 1e-9) + 1e-6 for j in JOINTS for t in ('plain',)),
      BOARD)

print('     feedforward table, joints 1..7: peak / peak column | the loop\'s ratio | worst following error rad | at the torque limit s')
for tag_, r in (('without', dict(pk=BASE7['pk'], loop_over=BASE7['loop_over'], err=BASE7['err'], at_lim=BASE7['at_lim'])), ('J largest', FF['max']), ('J smallest', FF['min'])):
    print('       %-10s %s | %s | %s | %s' % (tag_, fmt(r['pk'] / stated(P7, ALL, 'peak_nm')), fmt(r['loop_over']), fmt(r['err'], '%.4f'), fmt(r['at_lim'], '%.3f')))

# ---- THE MOVE'S ACCELERATION STATED BY THE HOST (HostFFLoop): the host knows the profile, so with each setpoint it states
# J x the setpoint's acceleration as a torque and the loop adds it to its output. Nothing is differentiated on the board.
# J by rule: the LARGEST inertia about the joint (inertia_range), and as a second variant the mass matrix's diagonal at
# the pose the arm is at. Plans B7 and B, the same task (1.5 s smooth); a move HALTED half way as the robustness case.
HOST = {}
HALT_AFTER_S = 2.0                  # selftest choice: how long the arm is watched after the halt


def host_watch(store):
    """-> each(s): per joint, once per loop period that ran, (period number, the time it began, the host's ff then)."""
    last = {}

    def each(s):
        for j in JOINTS:
            lp = s.arm.loops[j]
            if lp.source == 'none' or not lp.enable or lp.periods == last.get(j):
                continue
            last[j] = lp.periods
            store.setdefault(j, []).append((lp.periods, s.arm.now(), getattr(lp, 'ff_seen', 0.0)))
    return each


def halt_trial(seed, plan, host):
    """From the dock with the 1 kg part, the dock-to-rack move (TASK_S, TASK_PROFILE) halted at half its time by the
    ToolStepper's own halt (the move ended, the arm held where it IS: ArmScene.unwind). -> what follows the halt."""
    ts_, sim_, _i = prepared(seed, plan, host=host)
    t0 = sim_.now()
    why = ts_.arm.move(POSE['rack'], TASK_S, TASK_PROFILE)
    ts_.run(t0 + TASK_S / 2)
    did = AT.ToolStepper(ts_, **ARGS).halt()
    th = sim_.now()
    seen, per = dict(tau=[], err=[]), {}
    hw = host_watch(per)

    def each(s):
        hw(s)
        seen['tau'].append([abs(float(sim_.d.qfrc_actuator[sim_.arm.dadr[k]])) for k in range(len(JOINTS))])
        seen['err'].append([abs(s.arm.loops[j].setpoint - sim_.read(j)) for j in JOINTS])
    ts_.run(th + HALT_AFTER_S, each)
    after = np.array([max([abs(r[2]) for r in per.get(j, []) if r[1] > th + 1e-12] or [0.0]) for j in JOINTS])
    return dict(why=why, did=did, tau=np.max(seen['tau'], axis=0), err=np.max(seen['err'], axis=0), ff_after=after,
                ff_first=[next((r[2] for r in per.get(j, [])), None) for j in JOINTS])


for ptag in ('B7', 'B'):
    plan = PLANS[ptag]
    base = RES[ptag]
    dn = plan['driven']
    ks = [n - 1 for n in dn]
    DJ = [JOINTS[k] for k in ks]
    jl = 'Joints %s' % '/'.join(map(str, dn))
    eff, rat = stated(plan, dn, 'peak_nm'), stated(plan, dn, 'rated_nm')
    halt0 = halt_trial(17, plan, None)
    for mode in ('max', 'pose'):
        who = 'PLAN %s WITH THE MOVE\'S ACCELERATION STATED BY THE HOST (J %s)' % (
            ptag, 'the LARGEST inertia about each joint' if mode == 'max' else 'the mass matrix\'s diagonal AT THE POSE the arm is at')
        rec = HOST.setdefault((ptag, mode), {})
        per = {}
        ts, sim, _i = prepared(5, plan, host=mode)
        ts_box = [ts]
        hw_ = host_watch(per)
        RUN, m_, blew = plan_run(ts, sim, PLAN, extra=lambda: hw_(ts_box[0]))
        tau, err = m_['tau'], m_['err']
        pk, rms = np.abs(tau).max(axis=0), np.sqrt((tau ** 2).mean(axis=0))
        lim_ = np.array([abs(float(sim.m.actuator_forcerange[sim.act[j]][1])) for j in JOINTS])
        at_lim = (np.abs(tau) >= lim_ * (1 - 1e-6)).sum(axis=0) * sim.m.opt.timestep
        ffmax = np.array([max(abs(r[2]) for r in per[j]) for j in JOINTS])
        loop_over = pk[ks] / base['ideal'][ks]
        rec.update(pk=pk, rms=rms, at_lim=at_lim, err=err.max(axis=0), loop_over=loop_over, ffmax=ffmax, complete=RUN['outcome']['complete'])
        f_pk = pk[ks] / eff
        bad = ['%s asks %.2f times its peak' % (nm(DJ[i]), f_pk[i]) for i in range(len(ks)) if f_pk[i] >= 1 - 1e-6]
        lower = loop_over < base['loop_over'] - 1e-9
        diff_txt = (' and %s with the differencing design' % fmt(FF['max']['loop_over'])) if ptag == 'B7' else ''
        diff_err = (', %.4f with the differencing design' % FF['max']['err'].max()) if ptag == 'B7' else ''
        stopped = '; '.join('"%s" %s' % (k, v[:80]) for k, v in RUN['outcome'].get('stopped', {}).items())
        check('%s, THE RUN (7 steps, moves %.1f s %s, from the dock with the 1 kg part): %s in %.2f s%s. %s ask peak %s N m, %s of '
              'the peak column (without: %s)%s; RMS %s of the rated column (without: %s); at the torque limit for %s s (without: %s). '
              'THE LOOP\'S RATIO, run peak over exact-following peak: %s (without: %s%s): %s. Worst following error %s rad, %.4f at '
              'most over all seven joints (without: %.4f%s). The stated torque reached %s N m at most (%s of the peak column)'
              % (who, TASK_S, TASK_PROFILE, 'COMPLETES' if RUN['outcome']['complete'] else 'NOT MET: DOES NOT COMPLETE', RUN['time_s'],
                 (' (stopped: %s)' % stopped) if stopped else '', jl, fmt(pk[ks]), fmt(f_pk), fmt(base['pk'][ks] / eff),
                 ('; NOT MET: ' + '; '.join(bad)) if bad else '', fmt(rms[ks] / rat), fmt(base['rms'][ks] / rat), fmt(at_lim[ks], '%.3f'),
                 fmt(base['at_lim'][ks], '%.3f'), fmt(loop_over), fmt(base['loop_over']), diff_txt,
                 'LOWER at every joint' if lower.all() else 'NOT LOWER at %s' % ', '.join(nm(DJ[i]) for i in range(len(ks)) if not lower[i]),
                 fmt(rec['err'][ks], '%.4f'), rec['err'].max(), base['err'].max(), diff_err, fmt(ffmax[ks]), fmt(ffmax[ks] / eff)),
              len(tau) > 0 and blew is None and all(pk[k] <= lim_[k] + 1e-9 for k in range(7)) and np.abs(m_['act'] - tau).max() < 1e-9
              and all(len(per[j]) > 0 for j in JOINTS), (RUN['outcome'], blew))

        # standing at the dock: no move, so the stated torque is exactly 0
        stand = {}
        ts4, sim4, _i = prepared(11, plan, host=mode)
        look = []
        t_end = sim4.now() + STAND_S
        sw_ = host_watch(stand)

        def each4(s):
            sw_(s)
            if sim4.now() > t_end - STAND_LOOK_S:
                look.append([s.arm.loops[j].output for j in JOINTS])
        ts4.run(t_end, each4)
        cmd = np.abs(np.mean(look, axis=0))
        ff_st = max(abs(r[2]) for j in JOINTS for r in stand[j])
        check('%s, STANDING at the dock with the 1 kg part (%.1f s, the mean of the last %.1f s): %s are commanded %s N m (without: %s); '
              'the stated torque while standing is %g N m at every joint'
              % (who, STAND_S, STAND_LOOK_S, jl.lower(), fmt(cmd[ks]), fmt(base['stand'][ks]), ff_st),
              len(look) > 0 and ff_st == 0.0 and np.all(np.abs(cmd[ks] - base['stand'][ks]) < 1e-9 + 0.05 * np.abs(base['stand'][ks]) + 0.1), (cmd, ff_st))

        # joint 2's board restarts standing
        rst = {}
        RS = restart_standing(13, plan, JOINTS[1], host=mode, each=host_watch(rst))
        ff_r = max([abs(r[2]) for r in rst.get(JOINTS[1], [])] or [0.0])
        check('%s, JOINT 2\'S BOARD RESTARTS standing at the dock (undriven %.3f ms): the stated torque after it is up is %g N m; the '
              'tool point drops %.3f mm in 2 s (without: %.3f mm)%s'
              % (who, RS['up'] * 1e3, ff_r, RS['drop'] * 1e3, base['restart']['drop'] * 1e3,
                 '' if abs(RS['drop'] - base['restart']['drop']) < 1e-9 else ' (NOT the same: a FINDING)'),
              len(rst.get(JOINTS[1], [])) > 0 and ff_r == 0.0, (ff_r, RS))

        # a move HALTED half way
        H = halt_trial(17, plan, mode)
        rec['halt'] = H
        check('%s, A MOVE HALTED HALF WAY (dock to rack, %.1f s %s, the ToolStepper\'s halt at %.2f s: %s): in the periods begun after '
              'the halt the stated torque is %s N m; in the %.1f s after, %s ask at most %s N m (without the stated torque: %s), %s of the '
              'peak column, and stand at most %s rad from their setpoints (without: %s)'
              % (who, TASK_S, TASK_PROFILE, TASK_S / 2, '; '.join(H['did']) or 'nothing to do', fmt(H['ff_after'][ks], '%g'), HALT_AFTER_S, jl.lower(),
                 fmt(H['tau'][ks]), fmt(halt0['tau'][ks]), fmt(H['tau'][ks] / eff), fmt(H['err'][ks], '%.4f'), fmt(halt0['err'][ks], '%.4f')),
              H['why'] == 'applied' and halt0['why'] == 'applied' and np.all(H['ff_after'] == 0.0), (H, halt0))

print('     host-stated table (plan B7), joints 1..7: peak / peak column | the loop\'s ratio | worst following error rad | largest stated torque N m (share of peak)')
_e7 = stated(P7, ALL, 'peak_nm')
for tag_, r in (('without', dict(pk=BASE7['pk'], loop_over=BASE7['loop_over'], err=BASE7['err'], ffmax=None)),
                ('differencing', dict(FF['max'], ffmax=FF['max']['ffpk'])), ('host J max', HOST[('B7', 'max')]), ('host J pose', HOST[('B7', 'pose')])):
    print('       %-12s %s | %s | %s | %s' % (tag_, fmt(r['pk'] / _e7), fmt(r['loop_over']), fmt(r['err'], '%.4f'),
                                            '-' if r['ffmax'] is None else ' / '.join('%.1f (%.2f)' % (v, v / e) for v, e in zip(r['ffmax'], _e7))))

# ---- the table (not a check): every joint 1..7 in every configuration; '-' where the plan states nothing for the joint
print('     table: joints 1 / 2 / 3 / 4 / 5 / 6 / 7 (baseline = the maker\'s model, same task; A2 = A with joint 2\'s unit riding)')
for tag, plan in CONFIGS:
    r = RES[tag]
    if 'pk' not in r:
        print('       %-8s %s' % (tag, r.get('stopped', '')))
        continue
    frac = lambda vals, col: '-' if plan is None else ' / '.join(('%.2f' % (vals[n - 1] / plan['joints'][n][col])) if n in plan['joints'] else '-' for n in ALL)
    print('       %-8s inertia max %s kg m2 | kp %s | period %s ms | moves %.2f s: complete %s %.2f s | exact-follow peak %s N m | peak %s N m '
          '(of peak col %s) | rms %s N m (of rated col %s) | speed %s rad/s (of limit %s) | at limit %s s | err %s rad | armature share at peak %s | '
          'stand %s N m (of hold %s) | power peak %.0f W mean %.0f W | restart drop %.3f mm'
          % (tag, fmt([r['R'][j][1] for j in JOINTS], '%.3f'), fmt([r['info'][j]['kp'] for j in JOINTS], '%.4g'),
             fmt([r['info'][j]['period_s'] * 1e3 for j in JOINTS], '%g'), r['move_s'], r['complete'], r['run']['time_s'], fmt(r['ideal']),
             fmt(r['pk']), frac(r['pk'], 'peak_nm'), fmt(r['rms']), frac(r['rms'], 'rated_nm'), fmt(r['wpk']), frac(r['wpk'], 'speed_rad_s'),
             fmt(r['at_lim'], '%.3f'), fmt(r['err'], '%.4f'), fmt(r['share'], '%+.2f'), fmt(r['stand']), frac(r['stand'], 'hold_nm'),
             r['pw'][0], r['pw'][1], r['restart']['drop'] * 1e3))
print('     run time %.0f s' % (time.time() - T_START))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
