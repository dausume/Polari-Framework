"""Selftest: a STATED DRIVE PLAN put on the OpenArm v2 model in MuJoCo, and the driver/dock task run on it. The model as
the maker built it has light drives (armature 0.002 to 0.03 kg m2); the drive units econ sized for joints 1, 2, 4 and 6
reflect 2 to 68 kg m2 to the joint. This selftest sets each plan's figures on those four joints, designs the position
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

How a plan is put on the model (joints 1, 2, 4, 6 only):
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
Joints 3, 5, 7 keep the maker's armature, effort and (unstated) speed limit in every run.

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
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from materialsScience import arm_models
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import tool_heads as TH
from robot_mounts.custom import tool_scene as TS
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
DRIVEN = (1, 2, 4, 6)                       # the joints the plans state (joint numbers, 1-based)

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


class Sim:
    """Copied from tool_scene_mujoco_selftest.py (the model with torque motors; loads as forces), without the wall
    (not used here). New: `plan` puts a drive plan on joints 1, 2, 4, 6 (armature, control and force range)."""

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


def designs(sim, sset, R, tag):
    """The loop design rule of tool_scene_mujoco_selftest.designs(), unchanged: AS.gains for the LARGEST inertia about
    the joint with the model's damping and poles at -OMEGA; the longest period in PERIODS whose derivative ratio on the
    SMALLEST inertia is at most 1. Here the inertia range and the sample set (its effort) are passed in. A joint for
    which no period passes gets None (the rule gives no loop) and is reported, not patched."""
    out, info = {}, {}
    for j in sset['joints']:
        n = j['name']
        g = AS.gains(R[n][1], sim.damping[n], OMEGA)
        period = next((p for p in PERIODS if AS.derivative_ratio(g['kd'], R[n][0], p) <= 1.0), None)
        info[n] = dict(g, period_s=period, ratio=None if period is None else AS.derivative_ratio(g['kd'], R[n][0], period))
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


def scene(seed, plan):
    """Copied from tool_scene_mujoco_selftest.scene() (free run refused: None), with the plan's model, sample set and
    loops. -> (ts, sim, design info), or (None, sim, info) when the rule gives no loop for some joint."""
    sim = Sim(plan)
    sim.axis_link = np.asarray(CP['frame'][2])
    sset = set_for(plan)
    R = sim.inertia_range()
    first, info = designs(sim, sset, R, 'first')
    core, _i = designs(sim, sset, R, 'core')
    if any(v is None for v in first.values()):
        return None, sim, info
    loops = {j['name']: TD.TimedLoop(KEPT, first[j['name']], core[j['name']], 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'),
                                     10, seed * 100 + i, j['effort_nm']) for i, j in enumerate(sset['joints'])}
    arm = AS.ArmScene(sset, loops, sim.now, sim.read, sim.drive, sim.step)
    sd = TS.spindle_design('spin', 2 * SP['J'] * SP['w'] - SP['b'], SP['J'] * SP['w'] ** 2, 60.0, BIT_NM, SP['period'])
    sl = TD.TimedLoop(KEPT, sd, sd, 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'), 10, seed * 100 + 9, BIT_NM)
    ch = TH.Changer(CP, [HEAD], STATIONS, {'rack': 'driver'}, free_run_torque_nm=None)
    ts = TS.ToolScene(arm, ch, UNITS, POSE, 0.003, sim.set_carried,
                      dict(driver=dict(loop=sl, read=lambda: sim.sw, drive=lambda v: setattr(sim, 'su', v), reaction=sim.reaction)))
    arm.enable(True)
    return ts, sim, info


def prepared(seed, plan):
    """Copied from tool_scene_mujoco_selftest.prepared(): at rest at the dock's pose, the 1 kg part held."""
    ts_, sim_, info = scene(seed, plan)
    if ts_ is None:
        return None, sim_, info
    for j_ in JOINTS:
        sim_.d.qpos[sim_.qadr[j_]] = POSE['dock'][j_]
    mujoco.mj_forward(sim_.m, sim_.d)
    ts_.arm.command(POSE['dock'])
    sim_.payload_kg = 1.0
    ts_.run(1.0)
    sim_.screw = True
    return ts_, sim_, info


# the plan: copied from tool_scene_mujoco_selftest.PLAN, the moves at TASK_S / TASK_PROFILE instead of 3 s smooth
_to = lambda n, where, after: dict(name=n, device='arm', kind='move_to', goal=dict(pose=POSE[where], seconds=TASK_S, profile=TASK_PROFILE), after=after, retry=1)
_at = lambda n, kind, st, after: dict(name=n, device='arm', kind=kind, goal=dict(station=st), after=after)
PLAN = [_to('to the rack', 'rack', []), _at('take the driver', 'take', 'rack', ['to the rack']), _to('to the dock', 'dock', ['take the driver']),
        dict(name='drive the screw', device='arm', kind='work', after=['to the dock'],
             goal=dict(station='dock', torque_nm=BIT_NM, speed_rad_s=SP['speed'], let_go=True, until=dict(seated_within_s=5.0))),
        _at('release', 'finish', 'dock', ['drive the screw']), _to('back to the rack', 'rack', ['release']),
        _at('put the driver back', 'put_down', 'rack', ['back to the rack'])]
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


def plan_run(ts_, sim_):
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
    R = AT.run_plan(PL.Orchestrator(PLAN, 'halt_all'), {'arm': AT.ToolStepper(ts_, **ARGS)}, adv, ts_.arm.now, 120.0)
    return R, {k: np.asarray(v) for k, v in rec.items()}, blew[0]


def restart_standing(seed, plan, joint):
    """The standing part of tool_scene_mujoco_selftest.restart_trial(), copied: at the dock with the 1 kg part, the
    joint's board restarts; how far the joint gives way and the tool point drops in the next 2 s, and how much of the
    drop had happened when the board was up again."""
    ts_, sim_, _i = prepared(seed, plan)
    seen = dict(q=sim_.read(joint), z=float(sim_.d.site_xpos[sim_.arm.site][2]), fell=0.0, drop=0.0, down_drop=None)
    seen['up'] = ts_.arm.restart(joint) - sim_.now()

    def note(_s):
        seen['fell'] = max(seen['fell'], abs(sim_.read(joint) - seen['q']))
        seen['drop'] = max(seen['drop'], seen['z'] - float(sim_.d.site_xpos[sim_.arm.site][2]))
        if seen['down_drop'] is None and joint not in ts_.arm.not_driven():
            seen['down_drop'] = seen['drop']
    ts_.run(sim_.now() + 2.0, note)
    return seen


MOVES = [('dock', 'rack', 0.0), ('rack', 'dock', HEAD_KG), ('dock', 'rack', HEAD_KG)]     # the plan's three moves and the head carried in each
IDEAL_N = 300                               # selftest choice: points along each move for the inverse dynamics


def ideal(sim_):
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
                d.qvel[sim_.arm.dadr[k]] = (6 * f - 6 * f * f) * (qb[k] - qa[k]) / TASK_S
                d.qacc[sim_.arm.dadr[k]] = (6 - 12 * f) * (qb[k] - qa[k]) / TASK_S ** 2
            mujoco.mj_inverse(m, d)
            g = np.zeros(m.nv)
            mujoco.mj_applyFT(m, d, (1.0 + head) * np.asarray(m.opt.gravity), np.zeros(3), d.site_xpos[sim_.arm.site], sim_.body, g)
            pk = np.maximum(pk, np.abs(np.array([d.qfrc_inverse[sim_.arm.dadr[k]] - g[sim_.arm.dadr[k]] for k in range(len(JOINTS))])))
    m.dof_frictionloss[:] = fl
    return pk


# ---- every configuration: the maker's model, plan A, plan B
CONFIGS = [('baseline', None), ('A', PLANS['A']), ('B', PLANS['B'])]
DJ = [JOINTS[n - 1] for n in DRIVEN]
R0 = probe.inertia_range()
RES = {}
fmt = lambda xs, f='%.2f': ' / '.join(f % v for v in xs)
nm = lambda j: 'joint %s' % j[-1]

check('THE PLANS AS STATED (%s), put on joints 1, 2, 4, 6; joints 3, 5, 7 keep the maker\'s drives in every run (not driven, not '
      'stated by the plans). The maker\'s armature on joints 1..7 is %s kg m2, its motors are limited to %s N m and its joints '
      'to %s N m; plan A '
      'sets %s kg m2 and +-%s N m on joints 1/2/4/6, plan B %s kg m2 and +-%s N m. The board\'s restart is %.3f ms by the '
      'timing profile (restart-drive)'
      % (PLAN_SOURCE, fmt(probe.maker_armature.values(), '%.3f'), fmt([r[1] for r in probe.maker_range.values()], '%g'), fmt([r[1] for r in probe.maker_joint_range.values()], '%g'),
         fmt([PLANS['A']['joints'][n]['inertia_kg_m2'] for n in DRIVEN], '%g'), fmt([PLANS['A']['joints'][n]['peak_nm'] for n in DRIVEN], '%g'),
         fmt([PLANS['B']['joints'][n]['inertia_kg_m2'] for n in DRIVEN], '%g'), fmt([PLANS['B']['joints'][n]['peak_nm'] for n in DRIVEN], '%g'),
         RESTART_S * 1e3),
      max(probe.maker_armature.values()) <= 0.03 and RESTART_S > 0
      and all(set(p['joints']) == set(DRIVEN) for p in PLANS.values()), (probe.maker_armature, RESTART_S))

for tag, plan in CONFIGS:
    who = 'BASELINE (the maker\'s model)' if plan is None else plan['what']
    rec = RES.setdefault(tag, {})
    # 1. inertia and the loops the rule then gives
    ts, sim, info = scene(1, plan)
    R = sim.inertia_range()
    rec['R'], rec['info'] = R, info
    rec['ideal'] = ideal(sim)
    no_loop = [j for j in JOINTS if info[j]['period_s'] is None]
    check('%s, 1. INERTIA AND LOOPS. Joints 1/2/4/6 present %s kg m2 over the %d sample poses (the maker\'s model: %s); the '
          'rule (poles at -%g rad/s for the largest inertia, the longest period with derivative ratio <= 1 on the smallest) '
          'gives kp %s N m/rad, ki %s N m/(rad s), kd %s N m s/rad, periods %s ms (ratios %s). %s'
          % (who, fmt(['%.3f..%.3f' % R[j] for j in DJ], '%s'), len(SET['poses']) + 1, fmt(['%.3f..%.3f' % R0[j] for j in DJ], '%s'), OMEGA,
             fmt([info[j]['kp'] for j in DJ], '%.4g'), fmt([info[j]['ki'] for j in DJ], '%.4g'), fmt([info[j]['kd'] for j in DJ], '%.4g'),
             fmt([info[j]['period_s'] * 1e3 if info[j]['period_s'] else float('nan') for j in DJ], '%g'),
             fmt([info[j]['ratio'] if info[j]['ratio'] is not None else float('nan') for j in DJ], '%.3f'),
             ('THE RULE GIVES NO LOOP for %s: no period passes; this plan stops here' % ', '.join(nm(j) for j in no_loop)) if no_loop else
             'Every joint gets a loop'),
          all(R[j][0] <= R[j][1] for j in JOINTS) and (plan is None or all(
              abs((R[j][0] - R0[j][0]) - (plan['joints'][n]['inertia_kg_m2'] - probe.maker_armature[j])) < 1e-6
              for n, j in zip(DRIVEN, DJ)) and all(
              abs(sim.m.actuator_ctrlrange[sim.act[j]][1] - p_) + abs(sim.m.actuator_forcerange[sim.act[j]][1] - p_)
              + abs(sim.m.jnt_actfrcrange[mujoco.mj_name2id(sim.m, mujoco.mjtObj.mjOBJ_JOINT, j)][1] - p_) < 1e-12
              for j, p_ in ((JOINTS[n - 1], plan['joints'][n]['peak_nm']) for n in DRIVEN))), (R, R0))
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
        speed_txt = ('the maker\'s model states no speed limit: the 1.5 s move is not held to one (%d joints named)'
                     % len({j for v in least.values() for j in v[2]}))
        hold_txt = 'it states no hold at rest: all %d joints named, nothing passed by default' % len([x for x in SCR['not_stated'] if 'at rest' in x])
    else:
        speed_txt = ('the %.1f s %s moves are %s by the stated speeds (the shortest they allow: %s; joints 3, 5, 7 state none and are named)'
                     % (TASK_S, TASK_PROFILE, 'ALLOWED' if worst_move[1][0] <= TASK_S + 1e-9 else 'NOT MET: REFUSED',
                        '; '.join('%s %.3f s, bound by %s' % (k, v[0], nm(v[1])) for k, v in least.items())))
        hold_txt = (('NOT MET: %s' % '; '.join('after "%s" %s' % (s_, nm(j)) for s_, j in hold_bad)) if hold_bad else
                    'every step ends within the HOLD column') + ' (the most each of joints 1/2/4/6 stands at over the steps: %s N m against %s)' % (
            fmt([max(abs(v['arm'][j]) for v in SCR['stands'].values() if v.get('arm')) for j in DJ]),
            fmt([plan['joints'][n]['hold_nm'] for n in DRIVEN], '%g'))
    refused_speed = [s_ for s_, why in SCR['refused'].items() if 'faster than' in why]
    check('%s, 2. ON PAPER: %s; standing, %s. The screen %s (%d steps refused%s)'
          % (who, speed_txt, hold_txt, 'passes' if SCR['ok'] else 'DOES NOT PASS', len(SCR['refused']),
             (': ' + '; '.join('"%s" %s' % (k, v[:90]) for k, v in SCR['refused'].items())) if SCR['refused'] else ''),
          bool(SCR['stands']) and (plan is None or (bool(refused_speed) == (worst_move[1][0] > TASK_S + 1e-9))) and (bool(over) == bool(hold_bad))
          and (SCR['ok'] or bool(SCR['refused']) or bool(over)), (SCR['refused'], over, least))

    # 3. the run
    RUN, m_, blew = plan_run(ts, sim)
    rec['run'] = RUN
    tau, w, acc, err = m_['tau'], m_['w'], m_['a'], m_['err']
    ks = [n - 1 for n in DRIVEN]
    pk = np.abs(tau).max(axis=0)
    rms = np.sqrt((tau ** 2).mean(axis=0))
    wpk = np.abs(w).max(axis=0)
    arm_ = np.array([float(sim.m.dof_armature[sim.arm.dadr[k]]) for k in range(len(JOINTS))])
    ipk = np.abs(tau).argmax(axis=0)
    share_at_pk = np.array([arm_[k] * acc[ipk[k], k] / tau[ipk[k], k] if tau[ipk[k], k] else float('nan') for k in range(len(JOINTS))])
    arm_pk = (np.abs(acc) * arm_).max(axis=0)
    lim_ = np.array([abs(float(sim.m.actuator_forcerange[sim.act[j]][1])) for j in JOINTS])
    at_lim = (np.abs(tau) >= lim_ * (1 - 1e-6)).sum(axis=0) * sim.m.opt.timestep        # seconds each joint's torque stood at its limit
    cols = None if plan is None else {c: np.array([plan['joints'][n][c] for n in DRIVEN]) for c in ('peak_nm', 'rated_nm', 'speed_rad_s')}
    rec.update(at_lim=at_lim, pk=pk, rms=rms, wpk=wpk, err=err.max(axis=0), share=share_at_pk, arm_pk=arm_pk, complete=RUN['outcome']['complete'], blew=blew)
    over_speed = {r_['step']: r_['over_speed'] for r_ in RUN['steps'] if r_.get('over_speed')}
    if plan is None:
        vs = 'the maker\'s limits %s N m (peak %s of them)' % (fmt(EFFORT[ks], '%g'), fmt(pk[ks] / EFFORT[ks]))
        id_txt = '%s N m (%s of the maker\'s limits)' % (fmt(rec['ideal'][ks]), fmt(rec['ideal'][ks] / EFFORT[ks]))
        sp_txt = 'no speed limit stated'
    else:
        f_pk, f_rms, f_w = pk[ks] / cols['peak_nm'], rms[ks] / cols['rated_nm'], wpk[ks] / cols['speed_rad_s']
        bad = ['%s asks %.2f times its peak' % (nm(DJ[i]), f_pk[i]) for i in range(4) if f_pk[i] >= 1 - 1e-6] + \
              ['%s RMS %.2f times its rated' % (nm(DJ[i]), f_rms[i]) for i in range(4) if f_rms[i] > 1] + \
              ['%s turns %.2f times its speed limit' % (nm(DJ[i]), f_w[i]) for i in range(4) if f_w[i] > 1]
        vs = ('PEAK %s of the peak column, RMS %s of the rated column (efficiency %s: not applied)%s'
              % (fmt(f_pk), fmt(f_rms), fmt([plan['joints'][n]['efficiency'] for n in DRIVEN], '%s'),
                 ('; NOT MET: ' + '; '.join(bad)) if bad else ''))
        sp_txt = 'peak speed %s of the speed limit' % fmt(f_w)
        f_id = rec['ideal'][ks] / cols['peak_nm']
        id_txt = '%s N m (%s of the peak column%s)' % (fmt(rec['ideal'][ks]), fmt(f_id), ('; NOT MET: ' + '; '.join(
            '%s %.2f times its peak' % (nm(DJ[i]), f_id[i]) for i in range(4) if f_id[i] > 1)) if np.any(f_id > 1) else '')
    stopped = '; '.join('"%s" %s' % (k, v[:80]) for k, v in RUN['outcome'].get('stopped', {}).items())
    check('%s, 3. THE RUN (7 steps, moves %.1f s %s, from the dock with the 1 kg part): %s in %.2f s%s. Joints 1/2/4/6 ask '
          'peak %s N m, RMS %s N m, at the torque limit for %s s: %s. Peak speed %s rad/s (%s)%s; worst following error %s rad (all 7 joints: %.4f). '
          'ESTIMATE (armature x measured joint acceleration) of the torque spent on the drive\'s own inertia: at each '
          'joint\'s peak-torque moment %s of it; its largest anywhere %s N m. The moves FOLLOWED EXACTLY (inverse dynamics of the '
          'setpoint, dry friction left out) would ask at most %s: what the run asks beyond that is the loops\' doing'
          % (who, TASK_S, TASK_PROFILE, 'COMPLETES' if RUN['outcome']['complete'] else 'NOT MET: DOES NOT COMPLETE', RUN['time_s'],
             (' (stopped: %s)' % stopped) if stopped else '', fmt(pk[ks]), fmt(rms[ks]), fmt(at_lim[ks], '%.3f'), vs, fmt(wpk[ks]), sp_txt,
             ('; seen over a speed limit in %s' % ', '.join(over_speed)) if over_speed else '',
             fmt(err.max(axis=0)[ks], '%.4f'), err.max(), fmt(share_at_pk[ks], '%+.2f'), fmt(arm_pk[ks]), id_txt),
          len(tau) > 0 and blew is None and (plan is not None or RUN['outcome']['complete'])
          and all(pk[k] <= abs(sim.m.actuator_forcerange[sim.act[JOINTS[k]]][1]) + 1e-9 for k in range(len(JOINTS)))
          and np.abs(m_['act'] - tau).max() < 1e-9,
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
        hc = np.array([plan['joints'][n]['hold_nm'] for n in DRIVEN])
        f_h = cmd[ks] / hc
        st_txt = '%s of the HOLD column%s' % (fmt(f_h), ('; NOT MET: ' + '; '.join('%s stands at %.2f times its hold' % (nm(DJ[i]), f_h[i])
                                                                                 for i in range(4) if f_h[i] > 1)) if np.any(f_h > 1) else '')
    check('%s, 4. STANDING at the dock with the 1 kg part (no head: it is in the rack; %.1f s, the mean of the last %.1f s; selftest choices): joints 1/2/4/6 '
          'are commanded %s N m (moving %s N m from least to most meanwhile; the twin says %s N m), %s'
          % (who, STAND_S, STAND_LOOK_S, fmt(cmd[ks]), fmt(swing[ks]), fmt([abs(tw[j]) for j in DJ]), st_txt),
          len(look) > 0 and np.all(np.abs(cmd[ks] - np.abs([tw[j] for j in DJ])) < 0.5 + 0.05 * np.abs([tw[j] for j in DJ])),
          (cmd, tw))

    # 5. a board restart at joint 2, standing
    RS = restart_standing(13, plan, JOINTS[1])
    rec['restart'] = RS
    base = RES['baseline'].get('restart')
    check('%s, 5. JOINT 2\'S BOARD RESTARTS standing at the dock with the 1 kg part (undriven %.3f ms): the joint gives way '
          '%.5f rad and the tool point drops %.3f mm in 2 s (%.3f mm by the time the board is up)%s'
          % (who, RS['up'] * 1e3, RS['fell'], RS['drop'] * 1e3, RS['down_drop'] * 1e3,
             '' if plan is None else '; the maker\'s model: %.3f mm (%.3f mm by then), so %.2f times it. Only the plan\'s inertia '
             'and peak are on the model: what its gear and motor add in friction, or hold while undriven, is not stated; the '
             'maker\'s damping and dry friction are kept'
             % (base['drop'] * 1e3, base['down_drop'] * 1e3, RS['drop'] / base['drop'] if base['drop'] else float('nan'))),
          abs(RS['up'] - RESTART_S) < 1e-9 and RS['down_drop'] is not None and 0 <= RS['down_drop'] <= RS['drop'] + 1e-12,
          RS)

# ---- the table (not a check)
print('     table: joint 1 / 2 / 4 / 6 (baseline = the maker\'s model, same task)')
for tag, _p in CONFIGS:
    r = RES[tag]
    if 'pk' not in r:
        print('       %-8s %s' % (tag, r.get('stopped', '')))
        continue
    ks = [n - 1 for n in DRIVEN]
    print('       %-8s inertia max %s kg m2 | kp %s | period %s ms | complete %s %.2f s | exact-follow peak %s N m | peak %s N m | rms %s N m | speed %s rad/s | '
          'at limit %s s | err %s rad | armature share at peak %s | stand %s N m (swing %s) | restart drop %.3f mm'
          % (tag, fmt([r['R'][j][1] for j in DJ], '%.3f'), fmt([r['info'][j]['kp'] for j in DJ], '%.4g'),
             fmt([r['info'][j]['period_s'] * 1e3 for j in DJ], '%g'), r['complete'], r['run']['time_s'], fmt(r['ideal'][ks]), fmt(r['pk'][ks]), fmt(r['rms'][ks]),
             fmt(r['wpk'][ks]), fmt(r['at_lim'][ks], '%.3f'), fmt(r['err'][ks], '%.4f'), fmt(r['share'][ks], '%+.2f'), fmt(r['stand'][ks]),
             fmt(r['swing'][ks]), r['restart']['drop'] * 1e3))
print('     run time %.0f s' % (time.time() - T_START))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
