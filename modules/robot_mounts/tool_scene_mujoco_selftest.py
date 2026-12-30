"""Selftest: a swappable driver head on a real arm model in MuJoCo: the OpenArm v2 right arm on its pedestal with the
maker's torque motors (the model of controlspace.control_arm_scene_mujoco_selftest), seven timed loops, and the tool
scene on top. Needs mujoco and the downloaded model, which is NOT in this repository:

    ARM_MODEL_ROOT=<dir holding openarm_mujoco>  PYTHONPATH=.:.. python3 -m robot_mounts.tool_scene_mujoco_selftest

What is the model's and what is this selftest's choice:
  the arm, its motors, its sample set                       the maker's model (materialsScience.arm_models)
  the head: 0.31 kg, 5 N m at the bit                       the shelving plan's benchmark compact driver ("Tools at jigs":
                                                            0.31 kg; 5 N m is a third-party figure for one such driver)
  where the head sits                                       a choice: its centre of mass at the hand's tool point. The maker's
                                                            model does not separate the hand from the wrist link, so the hand
                                                            stays on and the head is taken AT the hand; no coupling part is added
  the spindle's inertia and friction, the screw, the dock   choices of this selftest
The head is its weight at one point (no inertia of its own), like the payload of the arm scene's selftest."""
import inspect
import json
import os
import sys
from types import SimpleNamespace

import mujoco
import numpy as np

import controlspace
from controlspace.custom import control_arm_scene as AS
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from materialsScience import arm_models, arm_path, arm_samples
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import tool_heads as TH
from robot_mounts.custom import tool_scene as TS
from robot_mounts.custom import tool_task as TT

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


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


class Sim:
    """The model with torque motors. What rides on the hand's link is put there as weights at their places; the
    spindle is one inertia beside the model, and its reaction is a torque on the hand's link when the arm takes it."""

    def __init__(self):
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
        self.damping = {j: float(m.dof_damping[self.arm.dadr[k]]) for k, j in enumerate(JOINTS)}
        self.loads, self.axis_link, self.react = [], None, 0.0
        self.payload_kg = 0.0           # a part held at the tool point besides the head (0.0: none)
        self.sw = self.sa = self.su = 0.0
        self.screw = False
        self.wall, self.wall_n = None, 0.0      # (unit direction, how far along it the thing begins (m), N per m): it presses back on the tool point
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
        self.wall_n = 0.0
        if self.wall is not None:
            n_, at_, k_ = self.wall
            deep = float(n_ @ d.site_xpos[self.arm.site]) - at_
            if deep > 0:
                self.wall_n = k_ * deep
                mujoco.mj_applyFT(m, d, -self.wall_n * n_, np.zeros(3), d.site_xpos[self.arm.site], self.body, d.qfrc_applied)
        mujoco.mj_step(m, d)
        res = min(SP['screw_nm_per_rad'] * max(self.sa, 0.0), abs(self.su)) if self.screw else 0.0
        self.sw += m.opt.timestep * (self.su - res - SP['b'] * self.sw) / SP['J']
        self.sa += m.opt.timestep * self.sw

    def inertia_range(self):
        d = mujoco.MjData(self.m)
        rows = []
        for q in [[0.0] * len(JOINTS)] + SET['poses']:
            d.qpos[:] = self.m.qpos0
            for j, v in zip(JOINTS, q):
                d.qpos[self.qadr[j]] = v
            mujoco.mj_forward(self.m, d)
            row = []
            for k in range(len(JOINTS)):
                e, res = np.zeros(self.m.nv), np.zeros(self.m.nv)
                e[self.arm.dadr[k]] = 1.0
                mujoco.mj_mulM(self.m, d, res, e)
                row.append(float(res[self.arm.dadr[k]]))
            rows.append(row)
        return {j: (min(r[k] for r in rows), max(r[k] for r in rows)) for k, j in enumerate(JOINTS)}

    def about_axis(self, pose, nm):
        """What a torque of nm about the spindle axis puts on each joint at a pose (N m, joint order)."""
        d = mujoco.MjData(self.m)
        d.qpos[:] = self.m.qpos0
        for j in JOINTS:
            d.qpos[self.qadr[j]] = pose[j]
        mujoco.mj_forward(self.m, d)
        q = np.zeros(self.m.nv)
        mujoco.mj_applyFT(self.m, d, np.zeros(3), nm * (d.xmat[self.body].reshape(3, 3) @ self.axis_link), d.xpos[self.body], self.body, q)
        return q[self.arm.dadr]


_R = {}


def designs(sim, tag):
    R = _R.setdefault('r', sim.inertia_range())
    out = {}
    for j in SET['joints']:
        n = j['name']
        g = AS.gains(R[n][1], sim.damping[n], OMEGA)
        period = next(p for p in PERIODS if AS.derivative_ratio(g['kd'], R[n][0], p) <= 1.0)
        out[n] = AS.joint_design('%s-%s' % (n[-6:], tag), lower_rad=j['lower_rad'], upper_rad=j['upper_rad'], effort=j['effort_nm'],
                                 period_s=period, **{k: v for k, v in g.items() if k != 'form'})
    return out


# ---- the rows: the head taken at the hand's tool point; the spindle along the line from the wrist to that point
probe = Sim()
z = np.asarray(probe.tcp) / np.linalg.norm(probe.tcp)
x = np.cross(z, [1.0, 0.0, 0.0] if abs(z[0]) < 0.9 else [0.0, 1.0, 0.0])
x /= np.linalg.norm(x)
M = SimpleNamespace(objectTables={c.__name__: {} for c in B.ROBOT_MOUNTS_CLASSES})


def row(cls, **k):
    d = {p.name: p.default for p in inspect.signature(getattr(cls.__init__, '__wrapped__', cls.__init__)).parameters.values()
         if p.name not in ('self', 'manager')}
    assert not set(k) - set(d), set(k) - set(d)
    d.update(k)
    M.objectTables[cls.__name__][d['name']] = SimpleNamespace(**d)


SRC = 'selftest choice (see the head of this file)'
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
UNITS = {'its own motor': dict(mass_kg=0.0)}        # the benchmark's 0.31 kg is the whole driver, motor included
CAR = TH.carried(CP, HEAD, UNITS['its own motor'])
probe.axis_link = np.asarray(CP['frame'][2])

# ---- can the arm carry it: the sample set made again with the head on
plain = arm_samples.from_mujoco(probe.arm, KEY, SET['poses'], SET['payload_kg'], {}, False)
loads = [dict(what=ld['what'], body=CAR['on_link'], at_m=ld['on_link_m'], mass_kg=ld['mass_kg']) for ld in CAR['loads']]
with_head = arm_samples.from_mujoco(probe.arm, KEY, SET['poses'], SET['payload_kg'], {}, False, carried=loads)
only_head = arm_samples.from_mujoco(probe.arm, KEY, SET['poses'], 0.0, {}, False, carried=loads)
use = lambda s: np.abs(np.asarray(s['torques'])) / EFFORT
u0, u1, u2 = use(plain).max(axis=0), use(with_head).max(axis=0), use(only_head).max(axis=0)
check('CAN THE ARM CARRY THE HEAD. The sample set made again from the same model with the %.2f kg driver at the hand (its '
      'weight added at its place): without the head the torques are the kept set\'s (largest difference %.1e N m). Largest '
      'share of each joint\'s effort over the %d poses, with the %g kg payload: %s without the head, %s with it; the head '
      'and no payload: %s. No joint passes its effort'
      % (HEAD_KG, np.abs(np.asarray(plain['torques']) - np.asarray(SET['torques'])).max(), len(SET['poses']), SET['payload_kg'],
         ' / '.join('%.2f' % v for v in u0), ' / '.join('%.2f' % v for v in u1), ' / '.join('%.2f' % v for v in u2)),
      np.abs(np.asarray(plain['torques']) - np.asarray(SET['torques'])).max() < 1e-4 and u1.max() < 1.0 and np.all(u1 >= u0 - 1e-9)
      and len(with_head['carried']) == len(loads) and abs(CAR['total_kg'] - HEAD_KG) < 1e-12, (u0, u1, u2))

# ---- a wire feed on link 6 by its own coupling, beside the head at the hand (joint 7 is not crossed)
LINK6 = mujoco.mj_id2name(probe.m, mujoco.mjtObj.mjOBJ_BODY, int(probe.m.body_parentid[probe.body]))
row(B.RoboticToolCoupling, name='feed', arm_ref=KEY, on_link=LINK6, face_json=json.dumps(dict(at_m=[0.0, 0.0, -0.045], axis=[0, 0, -1], x_axis=[1, 0, 0])),
    arm_half_mass_kg=0.10, head_half_mass_kg=0.05, seat='balls on grooves', lock_kind='screw-lock', lock_holds_without_power='yes',
    lock_torque_nm='not stated', lock_axial_n='not stated', lock_moment_nm='not stated', repeat_m='not stated',
    lines_json=json.dumps([dict(name='w', kind='passage')]), source=SRC)
SF = lambda zz: json.dumps(dict(at_m=[0, 0, zz], axis=[0, 0, 1], x_axis=[1, 0, 0]))
row(B.RoboticToolHead, name='guide', coupling_ref='feed', kind='other', mass_kg=0.08, com_json='[0, 0, 0.02]', engine_place='none',
    always_fitted='yes', operation='guide', stack_face_json=SF(0.04), passage_json='{}', source=SRC)
row(B.RoboticToolHead, name='strip', coupling_ref='feed', kind='other', mass_kg=0.06, com_json='[0, 0, 0.01]', engine_place='none',
    stacks_on_ref='guide', operation='strip', stack_face_json=SF(0.03), source=SRC)
row(B.RoboticToolHead, name='cut', coupling_ref='feed', kind='other', mass_kg=0.07, com_json='[0, 0, 0.01]', engine_place='none',
    stacks_on_ref='strip', operation='cut', source=SRC)
FEED = TH.carried_stack(TH.read_coupling(M, 'feed'), [TH.read_head(M, n) for n in ('guide', 'strip', 'cut')])
both = arm_samples.from_mujoco(probe.arm, KEY, SET['poses'], SET['payload_kg'], {}, False, carried=TH.sampler_loads(CAR, FEED))
u3 = use(both).max(axis=0)
check('THE DRIVER AT THE HAND AND A WIRE FEED ON LINK 6 TOGETHER (the feed on its own coupling on %s, so the wire does not '
      'cross joint 7 and the hand stays free): a made-up stack of guide, stripper and cutter, %.2f kg with its coupling '
      'halves (no feed head is designed: the masses are this selftest\'s), at the place where the wire route of '
      'mech_pulleys ends on that link, 45 mm past joint 6 (its guide setback, not a designed place). With the %g kg payload '
      'as well, the largest share of each joint\'s effort over the %d poses is %s; no joint passes its effort'
      % (LINK6, FEED['total_kg'], SET['payload_kg'], len(SET['poses']), ' / '.join('%.2f' % v for v in u3)),
      LINK6.endswith('link6') and abs(FEED['total_kg'] - 0.46) < 1e-12 and u3.max() < 1.0 and u3[0] > u1[0] and u3[1] > u1[1]
      and {c['body'] for c in both['carried']} == {probe.link, LINK6}, (u3, LINK6))

# ---- the poses of the two stations: two samples of the set (the one that loads the shoulder most, and the one after)
order = sorted(range(len(SET['poses'])), key=lambda i: -abs(SET['torques'][i][1]))
POSE = dict(rack=dict(zip(JOINTS, SET['poses'][order[0]])), dock=dict(zip(JOINTS, SET['poses'][order[1]])))
on_joints = probe.about_axis(POSE['dock'], BIT_NM * 1.25)
hold = -probe.arm.holding_torque(np.array([POSE['dock'][j] for j in JOINTS]), 0.0, loads)
left = EFFORT - np.abs(hold)
share = np.abs(on_joints) / left
check('WHO CAN TAKE THE SPINDLE\'S TORQUE. %.1f N m at the bit x 1.25 = %.2f N m about the spindle axis puts %s N m on the '
      'joints at the dock\'s pose; what each has left after holding the arm and the head is %s N m. Worst joint: %s at %.0f %% '
      'of what it has left. %s' % (BIT_NM, BIT_NM * 1.25, ' / '.join('%+.2f' % v for v in on_joints), ' / '.join('%.1f' % v for v in left),
                                   JOINTS[int(share.argmax())][-6:], share.max() * 100,
                                   'The arm could take it at this pose' if share.max() < 1 else 'The arm cannot take it: the dock must'),
      abs(np.linalg.norm(on_joints)) > 0.1 and np.all(left > 0), (on_joints, left))
ARM_CAN = bool(share.max() < 1.0)


def scene(seed, free):
    sim = Sim()
    sim.axis_link = np.asarray(CP['frame'][2])
    first, core = designs(sim, 'first'), designs(sim, 'core')
    loops = {j['name']: TD.TimedLoop(KEPT, first[j['name']], core[j['name']], 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'),
                                     10, seed * 100 + i, j['effort_nm']) for i, j in enumerate(SET['joints'])}
    arm = AS.ArmScene(SET, loops, sim.now, sim.read, sim.drive, sim.step)
    sd = TS.spindle_design('spin', 2 * SP['J'] * SP['w'] - SP['b'], SP['J'] * SP['w'] ** 2, 60.0, BIT_NM, SP['period'])
    sl = TD.TimedLoop(KEPT, sd, sd, 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'), 10, seed * 100 + 9, BIT_NM)
    ch = TH.Changer(CP, [HEAD], STATIONS, {'rack': 'driver'}, free_run_torque_nm=free)
    ts = TS.ToolScene(arm, ch, UNITS, POSE, 0.003, sim.set_carried,
                      dict(driver=dict(loop=sl, read=lambda: sim.sw, drive=lambda v: setattr(sim, 'su', v), reaction=sim.reaction)))
    arm.enable(True)
    return ts, sim


def off(sim, pose):
    return max(abs(sim.read(j) - pose[j]) for j in JOINTS)


ts, sim = scene(1, BIT_NM * 1.25 if ARM_CAN else None)
ts.run(1.0)
ts.move(POSE['rack'], 3.0)
ts.run(6.0)
d0 = dict(ts.arm.drives())
n1 = ts.take('dock')
tk = ts.take('rack')
dip = []
ts.run(8.0, lambda s: dip.append(off(sim, POSE['rack'])))
d1 = dict(ts.arm.drives())
want = -(np.asarray(only_head['torques'][order[0]]) - np.asarray(arm_samples.from_mujoco(probe.arm, KEY, [SET['poses'][order[0]]], 0.0, {}, False)['torques'][0]))
got = np.array([d1[j] - d0[j] for j in JOINTS])
fr = np.array([float(sim.m.dof_frictionloss[sim.arm.dadr[k]]) for k in range(len(JOINTS))])
check('TAKING THE HEAD. The arm moves empty to the rack\'s pose and takes the driver there (taking it at the dock, where it is '
      'not, is refused): %.2f kg comes onto the hand at once. The arm moves at most %.4f rad and is %.5f rad from the pose '
      '2 s later; each joint\'s drive changes by what the head\'s weight costs there, within the joint\'s dry friction (changes %s '
      'N m, by the model %s)' % (ts.carried_kg(), max(dip), dip[-1], ' / '.join('%+.2f' % v for v in got), ' / '.join('%+.2f' % v for v in want)),
      n1['ok'] is False and tk['ok'] and ts.changer.on_arm == 'driver' and max(dip) < 0.02 and dip[-1] < 2e-3
      and np.all(np.abs(got - want) <= 2 * fr + 0.03), (tk, max(dip), got, want))

# ---- the job at the dock: the dock takes the torque and feeds the head; the arm lets go
ts.move(POSE['dock'], 3.0)
ts.run(ts.arm.now() + 5.0)
sim.screw = True
wk = ts.work('dock', BIT_NM, SP['speed'], let_go=True)
t0, seen = sim.now(), []
ts.run(t0 + 3.0, lambda s: seen.append((abs(sim.react), off(sim, POSE['dock']))))
st = ts.spindle_now()
fin = ts.finish('dock')
check('THE JOB AT THE DOCK, the arm letting go (ruling D-mfc-8): the dock is locked, the coupling lets go, the spindle drives '
      'the screw until it seats at the job\'s %.1f N m (speed then %.3f rad/s); none of that torque reaches the arm (%.1g N m) '
      'and the arm, now without the head\'s weight, stays within %.4f rad of the pose; afterwards the arm takes the head back '
      'and the dock lets go' % (BIT_NM, st['speed_rad_s'], max(s[0] for s in seen), max(s[1] for s in seen)),
      wk['ok'] and wk['spindle'] == 'applied' and st['at_limit'] and abs(st['speed_rad_s']) < 0.05 and st['taken_by'] == 'dock'
      and max(s[0] for s in seen) == 0.0 and max(s[1] for s in seen) < 0.02 and fin['ok'] and ts.changer.on_arm == 'driver', (wk, st, fin))

# ---- the same screw driven with no dock
ts.run(ts.arm.now() + 2.0)
sim.sa = sim.sw = 0.0
fr_ = ts.free_run(BIT_NM, SP['speed'])
if ARM_CAN:
    seen2 = []
    ts.run(ts.arm.now() + 3.0, lambda s: seen2.append((off(sim, POSE['dock']), max(abs(s.arm.loops[j].output) / s.arm.spec[j]['effort_nm'] for j in JOINTS))))
    st2 = ts.spindle_now()
    check('THE SAME SCREW WITH NO DOCK, the arm taking the torque (allowed here because the joints were shown to have room): '
          'the screw seats at %.1f N m, the arm is pushed %.4f rad at most and ends %.5f rad from the pose, and its hardest-'
          'worked joint reaches %.0f %% of its effort' % (st2['torque_nm'], max(s[0] for s in seen2), seen2[-1][0], max(s[1] for s in seen2) * 100),
          fr_['ok'] and st2['taken_by'] == 'arm' and st2['at_limit'] and seen2[-1][0] < 3e-3 and max(s[1] for s in seen2) < 1.0, (fr_, st2))
else:
    check('THE SAME SCREW WITH NO DOCK is refused: nothing was shown to take %.1f N m on the arm' % BIT_NM,
          fr_['ok'] is False and 'nothing is shown' in fr_['why'], fr_)

# ---- the whole task, measured: the figures the physics side builds duty and heat on
ts, sim = scene(3, None)
ts.run(1.0)
sim.screw = True
T = TT.run(ts, [('move', 'rack', 3.0), ('take', 'rack'), ('move', 'dock', 3.0), ('work', 'dock', BIT_NM, SP['speed'], True), ('finish', 'dock'),
                ('move', 'rack', 3.0), ('put_down', 'rack')], POSE, {}, moving_rad_s=0.01, settle_s=3.0, settled_rad=0.003, work_timeout_s=5.0)
tj = [T['joints'][j] for j in JOINTS]
check('THE TASK MEASURED (empty to the rack, take the driver, to the dock, drive the screw with the arm let go, take the head '
      'back, to the rack, put it down), moves of 3 s each: %.2f s, a lower bound (locks and seating have no duration: %d '
      'named). Per joint 1..7: moving %s s; peak speed %s rad/s; rms drive %s N m; peak drive %s N m. Spindle: %.2f s '
      'running, rms %.2f N m, peak %.1f rad/s, %.1f rad turned'
      % (T['time_s'], len(T['not_stated']), ' / '.join('%.2f' % x['moving_s'] for x in tj), ' / '.join('%.2f' % x['peak_speed_rad_s'] for x in tj),
         ' / '.join('%.2f' % x['rms_torque_nm'] for x in tj), ' / '.join('%.2f' % x['peak_torque_nm'] for x in tj),
         T['spindle']['running_s'], T['spindle']['rms_torque_nm'], T['spindle']['peak_speed_rad_s'], T['spindle']['turned_rad']),
      all((r['answer'] == 'applied' and r['settled']) if r['step'][0] == 'move' else r['answer']['ok'] for r in T['steps'])
      and next(r for r in T['steps'] if r['step'][0] == 'work')['seated'] and T['lower_bound'] and ts.changer.seated['rack'] == 'driver'
      and all(x['peak_torque_nm'] <= e + 1e-9 for x, e in zip(tj, EFFORT)), [(r['step'][0], r['answer'], r.get('settled'), r.get('off_rad')) for r in T['steps']])

# ---- the same task as a STEP PLAN of the symbolic orchestrator (assembly_orchestrator ao_plan / ao_tools, ao-6c): screened on paper
# from where the scene stands, then carried out on the arm
from assembly_orchestrator.custom import ao_plan as PL
from assembly_orchestrator.custom import ao_tools as AT
tsp, simp = scene(5, None)
for j_ in JOINTS:
    simp.d.qpos[simp.qadr[j_]] = POSE['dock'][j_]
mujoco.mj_forward(simp.m, simp.d)
tsp.arm.command(POSE['dock'])
simp.payload_kg = 1.0
tsp.run(1.0)
simp.screw = True
_to = lambda n, where, after: dict(name=n, device='arm', kind='move_to', goal=dict(pose=POSE[where], seconds=3.0, profile='smooth'), after=after, retry=1)
_at = lambda n, kind, st, after: dict(name=n, device='arm', kind=kind, goal=dict(station=st), after=after)
PLAN = [_to('to the rack', 'rack', []), _at('take the driver', 'take', 'rack', ['to the rack']), _to('to the dock', 'dock', ['take the driver']),
        dict(name='drive the screw', device='arm', kind='work', after=['to the dock'],
             goal=dict(station='dock', torque_nm=BIT_NM, speed_rad_s=SP['speed'], let_go=True, until=dict(seated_within_s=5.0))),
        _at('release', 'finish', 'dock', ['drive the screw']), _to('back to the rack', 'rack', ['release']),
        _at('put the driver back', 'put_down', 'rack', ['back to the rack'])]
ARGS = dict(dwell={}, settle_s=3.0, settled_rad=min(0.003, tsp.tol), rest_s=0.05, stalled_rad_s=0.01)
SCR = AT.screen(lambda: PL.Orchestrator(PLAN, 'halt_all'), {'arm': TS.paper(tsp)}, ARGS)
WRONG = AT.screen(lambda: PL.Orchestrator([dict(s_, goal=dict(s_['goal'], torque_nm=BIT_NM * 50)) if s_['kind'] == 'work' else s_ for s_ in PLAN], 'halt_all'),
                  {'arm': TS.paper(tsp)}, ARGS)
def hold_of(device, pose, carried_kg):
    """What each joint holds standing at a pose: the model's own gravity terms there, and the weight of what the scene
    says is carried plus the part in the hand, all at the tool point (the head's centre of mass is put there)."""
    d = mujoco.MjData(simp.m)
    d.qpos[:] = simp.m.qpos0
    for j in JOINTS:
        d.qpos[simp.qadr[j]] = pose[j]
    mujoco.mj_forward(simp.m, d)
    f = np.zeros(simp.m.nv)
    kg = carried_kg + simp.payload_kg
    if kg:
        mujoco.mj_applyFT(simp.m, d, kg * np.asarray(simp.m.opt.gravity), np.zeros(3), d.site_xpos[simp.arm.site], simp.body, f)
    return {j: float(d.qfrc_bias[simp.arm.dadr[k]] - f[simp.arm.dadr[k]]) for k, j in enumerate(JOINTS)}


STOOD = AT.screen(lambda: PL.Orchestrator(PLAN, 'halt_all'), {'arm': TS.paper(tsp)}, ARGS, standing=dict(hold_of=hold_of, limit={}))
MEAS = {}
orch = PL.Orchestrator(PLAN, 'halt_all')
RUN = AT.run_plan(orch, {'arm': AT.ToolStepper(tsp, **ARGS)}, tsp.step, tsp.arm.now, 120.0,
                  on_done=lambda s_: MEAS.__setitem__(s_['name'], {j: float(simp.d.ctrl[simp.act[j]]) for j in JOINTS}))
op = RUN['outcome']
check('the task as a STEP PLAN of the symbolic orchestrator, on this arm: 7 steps (to the rack, take the driver, to the dock, drive '
      'the screw with the arm letting go, release, back, put the driver away). Screened on paper from where the scene stands it '
      'passes, its stated times adding to %.0f s (a lower bound: %d things not stated); the same plan asking 50 times the torque '
      'is refused at the work step before anything moves ("%s"). Carried out in MuJoCo it completes in %.2f s, every step '
      'started once, and ends as the paper said: the arm empty and the driver in the rack'
      % (SCR['time_s'], len(SCR['not_stated']), WRONG['refused'].get('drive the screw', '')[:70], RUN['time_s']),
      SCR['ok'] and abs(SCR['time_s'] - 9.0) < 1e-9 and SCR['lower_bound'] and not WRONG['ok'] and 'drive the screw' in WRONG['refused']
      and op['complete'] and set(RUN['tries'].values()) == {1} and RUN['time_s'] > SCR['time_s'] and tsp.changer.on_arm is None
      and tsp.changer.seated['rack'] == 'driver' and SCR['end']['arm']['on_arm'] is None and SCR['end']['arm']['seated']['rack'] == 'driver'
      and SCR['falls'] == {}, (SCR['refused'], SCR['not_stated'], WRONG['refused'], op, RUN['tries'], SCR['falls']))

# what each joint holds standing after each step: the paper's figure against what the loops in fact commanded there
DIFF = {n: max(abs(STOOD['stands'][n]['arm'][j] - MEAS[n][j]) for j in JOINTS) for n in MEAS}
WORST = {n: max(JOINTS, key=lambda j: abs(STOOD['stands'][n]['arm'][j]) / EFFORT[JOINTS.index(j)]) for n in MEAS}
print('     standing after each step (paper N m | commanded N m | the maker\'s effort limit, which is for turning):')
for n in [s_['name'] for s_ in PLAN]:
    j = WORST[n]
    print('       %-20s %s  %7.2f | %7.2f | %5.1f   (largest difference over the joints %.2f)'
          % (n, j, STOOD['stands'][n]['arm'][j], MEAS[n][j], EFFORT[JOINTS.index(j)], DIFF[n]))
rest = [s_['name'] for s_ in PLAN if s_['kind'] in ('move_to', 'work')]            # the arm has stood or moved under this load for a while
swap = [s_['name'] for s_ in PLAN if s_['kind'] in ('take', 'finish', 'put_down')]   # the load changed a moment ago
check('STANDING after each step, on paper against the run: the paper works out what every joint holds where a step leaves the arm, '
      'with what it then carries; the loops\' own commands at the moment each step was done differ from it by at most %.2f N m '
      'over the %d steps that are moves or work. Right after a step that CHANGES the load (take, release, put down) the commands '
      'are still the old load\'s, %.2f to %.2f N m off: the head\'s weight arrives at once and the loops take it up over the '
      'following move (a finding: a load change is a disturbance the loops see late; the paper figure is where they end up). '
      'The most loaded joint stands at %.1f N m (%s after "%s"), '
      '%.0f %% of the maker\'s effort limit, which is a limit for turning: what these drives hold AT REST is not stated, so all '
      '%d joints are named and the standstill check passes nothing by default'
      % (max(DIFF[n] for n in rest), len(rest), min(DIFF[n] for n in swap), max(DIFF[n] for n in swap), max(abs(STOOD['stands'][n]['arm'][WORST[n]]) for n in MEAS),
         WORST[max(MEAS, key=lambda n: abs(STOOD['stands'][n]['arm'][WORST[n]]))], max(MEAS, key=lambda n: abs(STOOD['stands'][n]['arm'][WORST[n]])),
         100 * max(abs(STOOD['stands'][n]['arm'][WORST[n]]) / EFFORT[JOINTS.index(WORST[n])] for n in MEAS),
         len([x for x in STOOD['not_stated'] if 'at rest' in x])),
      len(MEAS) == 7 and max(DIFF[n] for n in rest) < 0.25 and len(swap) == 3 and all(1.0 < DIFF[n] < 2.5 for n in swap) and len([x for x in STOOD['not_stated'] if 'at rest' in x]) == 7 and STOOD['ok'],
      (DIFF, STOOD['not_stated']))


# ---- the FOLLOWING-ERROR GUARD on this arm (ArmScene.guard): the ordinary lag measured, a guard stated from it, a jam
def prepared(seed):
    """A fresh scene made ready as the plan check above made its own: at rest at the dock's pose, the 1 kg part held."""
    ts_, sim_ = scene(seed, None)
    for j_ in JOINTS:
        sim_.d.qpos[sim_.qadr[j_]] = POSE['dock'][j_]
    mujoco.mj_forward(sim_.m, sim_.d)
    ts_.arm.command(POSE['dock'])
    sim_.payload_kg = 1.0
    ts_.run(1.0)
    sim_.screw = True
    return ts_, sim_


def plan_run(ts_, sim_, plan=PLAN, each=None):
    t0 = sim_.now()

    def adv():
        if each:
            each(sim_.now() - t0)
        ts_.step()
    R = AT.run_plan(PL.Orchestrator(plan, 'halt_all'), {'arm': AT.ToolStepper(ts_, **ARGS)}, adv, ts_.arm.now, 120.0)
    return R, t0


def lag_of(ts_, sim_):
    peak = dict.fromkeys(JOINTS, 0.0)

    def each(_t):
        for j in JOINTS:
            peak[j] = max(peak[j], abs(ts_.arm.loops[j].setpoint - sim_.read(j)))
    return plan_run(ts_, sim_, each=each)[0], peak


LR, LAG = lag_of(*prepared(5))
GUARD_X, GUARD_S = 3.0, 0.05            # selftest choices: 3 times the worst ordinary lag of any joint, for 50 ms
LIM = GUARD_X * max(LAG.values())
tsg, simg = prepared(6)
tsg.arm.guard(dict.fromkeys(JOINTS, LIM), GUARD_S, None)
GR, LAG_G = lag_of(tsg, simg)
JK = max(range(len(JOINTS)), key=lambda k: abs(POSE['rack'][JOINTS[k]] - POSE['dock'][JOINTS[k]]))
JJ, JAM_AT, JAM_X = JOINTS[JK], 1.0, 1e6    # the joint that turns most in the first move; jammed 1.0 s into it


def jam_trial(guarded):
    ts_, sim_ = prepared(7)
    if guarded:             # 'twin': the guard is also told what the twin says each joint holds where it stands
        ts_.arm.guard(dict.fromkeys(JOINTS, LIM), GUARD_S,
                      (lambda j, pose: hold_of('arm', pose, ts_.carried_kg())[j]) if guarded == 'twin' else None)
    dof, a = sim_.arm.dadr[JK], sim_.act[JJ]
    pushed = [0]

    def each(t):
        if t >= JAM_AT and sim_.m.dof_damping[dof] < JAM_X * sim_.damping[JJ] * 0.5:
            sim_.m.dof_damping[dof] = JAM_X * sim_.damping[JJ]
        pushed[0] += abs(sim_.d.ctrl[a]) >= EFFORT[JK] * (1 - 1e-9)
    R, t0 = plan_run(ts_, sim_, each=each)
    row_ = [r for r in R['steps'] if r['result'] == 'stopped'][-1]         # the stop that ended the plan (after any retry)
    q0, moved, after, held = {j: sim_.read(j) for j in JOINTS}, [0.0], [0], []

    def watch(_s):
        moved[0] = max(moved[0], max(abs(sim_.read(j) - q0[j]) for j in JOINTS))
        after[0] += abs(sim_.d.ctrl[a]) >= EFFORT[JK] * (1 - 1e-9)
        held.append(abs(sim_.d.ctrl[a]) / EFFORT[JK])
    ts_.run(sim_.now() + 1.0, watch)
    dt = sim_.m.opt.timestep
    return dict(R=R, kind=row_['why'].split(':', 1)[0], why=row_['why'], at_s=row_['start_s'] + row_['seconds'] - t0, pushed_s=pushed[0] * dt,
                after_s=after[0] * dt, moved=moved[0], held=float(np.mean(held)), trips=list(ts_.arm.trips), step=row_['step'],
                tries=R['tries'][row_['step']])


JG, JU, JT = jam_trial(True), jam_trial(False), jam_trial('twin')
check('THE FOLLOWING-ERROR GUARD on this arm. Over the 7-step plan, the largest distance of each joint 1..7 from its setpoint '
      'at any moment is %s rad (the ordinary lag). The guard is this selftest\'s choice from that figure: every joint may stand '
      '%g times the worst of them, %.4f rad, from its setpoint for %g s. The same task with the guard on (another timing draw) '
      'completes with %d trips, its largest lag %.4f rad. The selftest\'s stand-in for a JAM (not a model of one): %s\'s damping '
      'in the model raised %.0e times, %g s into the first move, where that joint turns most (it can then turn at most %.1e rad/s '
      'at its effort). With the guard the plan stops as a %s %.2f s into the plan, at "%s", the joint\'s drive at its limit '
      'for %.2f s (%s, so its loop is %s); in the second after the trip the joints move %.4f rad at most and the jammed joint\'s '
      'drive averages %.0f %% of its effort, at its limit for %.3f s. With no guard it stops as %s %.2f s into the plan, '
      'at "%s" tried %d times, the drive at its limit for %.2f s; the halt that follows then takes the push off (in the second '
      'after: at its limit %.2f s, %.0f %% on average). '
      'With the guard TOLD WHAT THE TWIN SAYS the joint holds there (%.2f N m), the tripped loop is started again carrying just '
      'that: stopped as a %s at %.2f s, and in the second after the joint\'s drive averages %.1f %% of its effort (the load, no '
      'push), the joints moving %.4f rad at most'
      % (' / '.join('%.4f' % LAG[j] for j in JOINTS), GUARD_X, LIM, GUARD_S, len(tsg.arm.trips), max(LAG_G.values()), JJ[-6:], JAM_X, JAM_AT,
         EFFORT[JK] / (JAM_X * probe.damping[JJ]), JG['kind'], JG['at_s'], JG['step'], JG['pushed_s'],
         'tripped before it reached its limit' if not JG['trips'][0]['pushing'] else 'at its limit',
         'left as it was, its integral part still pushing' if not JG['trips'][0]['pushing'] else 'started from rest', JG['moved'], JG['held'] * 100,
         JG['after_s'], JU['kind'], JU['at_s'], JU['step'], JU['tries'], JU['pushed_s'], JU['after_s'], JU['held'] * 100,
         JT['trips'][0]['carried_nm'], JT['kind'], JT['at_s'], JT['held'] * 100, JT['moved']),
      LR['outcome']['complete'] and GR['outcome']['complete'] and not tsg.arm.trips and JG['kind'] == 'fault' and JJ in JG['why']
      and len(JG['trips']) == 1 and JG['trips'][0]['joint'] == JJ and JG['at_s'] < JU['at_s']
      and JG['pushed_s'] < JU['pushed_s'] and JG['after_s'] < 0.05 and JU['kind'] == 'not-settled' and not JU['trips']
      and JT['kind'] == 'fault' and len(JT['trips']) == 1 and JT['after_s'] == 0 and JT['moved'] < 0.02
      and abs(JT['held'] * EFFORT[JK] - abs(JT['trips'][0]['carried_nm'])) < 0.1 * EFFORT[JK],
      (LAG, LAG_G, tsg.arm.trips, JG, JU, JT))

# ---- the plan SEEN THROUGH on this arm (ao_tools.supervise): the screw is not there at first and is put in later
SEAT_S = next(r['seconds'] for r in RUN['steps'] if r['step'] == 'drive the screw')     # the ordinary seating, measured above
QUICK_S = round(2 * SEAT_S, 1)                                                          # a selftest choice: twice that
QPLAN = [dict(s_, goal=dict(s_['goal'], until=dict(seated_within_s=QUICK_S))) if s_['kind'] == 'work' else s_ for s_ in PLAN]
POLICY = dict(refused='give_up', fault='give_up', event='give_up', timeout='give_up', **{'not-seated': 'resume', 'not-settled': 'resume'})
tsv, simv = prepared(8)
simv.screw, put_in, _stop = False, [None], tsv.stop


def stop_v():                           # the spindle stopped after the try that did not seat: somebody puts a new screw in
    if not simv.screw:
        simv.screw, simv.sa, put_in[0] = True, 0.0, simv.now()
    return _stop()


tsv.stop = stop_v
tv0 = simv.now()
V = AT.supervise(QPLAN, 'halt_all', {'arm': tsv}, ARGS, tsv.step, tsv.arm.now, 120.0, POLICY, 3, {'arm': (3.0, 'smooth')})
kinds = [r.get('stop_kinds') for r in V['rounds']]
check('the plan SEEN THROUGH on this arm: the same 7 steps with no screw at the dock at first; the screw must seat within %.1f s '
      '(this selftest\'s choice: twice the %.2f s the work step took above). The policy: not-seated and not-settled are made safe '
      'and resumed, every other kind of stop gives up; at most 3 rounds. Round 1 stops %s; it is made safe by %s; a new screw '
      'is put in %.2f s into the plan, when the spindle is stopped after that try; round %d runs the %d steps left and completes in %.2f s in all, the arm '
      'empty and the driver in the rack'
      % (QUICK_S, SEAT_S, ', '.join(kinds[0] or ['-']), ', '.join(V['rounds'][0].get('safe', {}).get('arm', []) or ['nothing']),
         (put_in[0] or tv0) - tv0, len(V['rounds']), len(V['rounds'][-1]['steps']), V['time_s']),
      QUICK_S < 5.0 and put_in[0] is not None and V['result'] == 'complete' and len(V['rounds']) == 2 and kinds[0] == ['not-seated']
      and V['rounds'][0]['safe']['arm'] == ["safe: arm finish at 'dock'"] and V['rounds'][1]['run']['outcome']['complete']
      and tsv.changer.on_arm is None and tsv.changer.seated['rack'] == 'driver' and tsv.changer.running is None,
      (V['result'], kinds, [r.get('safe') for r in V['rounds']]))

# ---- the twin against the drives on this arm (ao_tools.ForceWatch): the part in the hand is not what the plan says
_wait = lambda n, after: dict(name=n, device='arm', kind='wait', goal=dict(seconds=4.0), after=after)
WPLAN = [_to('to the rack', 'rack', []), _wait('stand at the rack', ['to the rack']), _at('take the driver', 'take', 'rack', ['stand at the rack']),
         _to('to the dock', 'dock', ['take the driver']), _wait('stand at the dock with the driver', ['to the dock'])]
QUIET_S, FOR_S, TOL_X = 1.5, 0.2, 3.0       # selftest choices: looked at after 1.5 s of standing; a difference must last 0.2 s


def watched_run(seed, tol, lose_kg=None):
    ts_, sim_ = prepared(seed)
    fw_ = AT.ForceWatch(ts_, 'arm', hold_of, tol, QUIET_S, FOR_S)
    t0, lost = sim_.now(), [None]

    def adv():
        there = ts_.changer.on_arm is not None and ts_.arm.ramp is None and ts_.at('dock') == ''
        began[0] = (began[0] if began[0] is not None else sim_.now()) if there else None
        if lose_kg is not None and lost[0] is None and began[0] is not None and sim_.now() - began[0] >= 2.0:
            sim_.payload_kg, lost[0] = 1.0 - lose_kg, sim_.now()
        ts_.step()
    orch_, began = PL.Orchestrator(WPLAN, 'halt_all'), [None]
    R = AT.run_plan(orch_, {'arm': AT.ToolStepper(ts_, **ARGS)}, adv, ts_.arm.now, 120.0, events=fw_.poll,
                    on_event=dict(new_object='stop', object_update='stop', camera_moved='pass', force_mismatch='stop', alignment_mismatch='stop'),
                    whose=lambda e: 'arm')
    return R, fw_, lost[0]


WR, WF, _n = watched_run(9, dict(zip(JOINTS, EFFORT)))          # first with the widest watch there is, to MEASURE the ordinary difference
W_TOL = TOL_X * max(WF.worst.values())
WR2, WF2, _n2 = watched_run(10, dict.fromkeys(JOINTS, W_TOL))
WD, WFD, lost_at = watched_run(11, dict.fromkeys(JOINTS, W_TOL), lose_kg=1.0)
WL, WFL, lost_l = watched_run(12, dict.fromkeys(JOINTS, W_TOL), lose_kg=0.25)
ed, el = WD['events'], WL['events']
check('THE TWIN AGAINST THE DRIVES on this arm. Standing at the rack with no head and at the dock with the driver, looked at for %.1f s '
      '(after %.1f s of standing each time), what joints 1..7 command differs from what the twin says they hold by at most %s N m. '
      'The watch is this selftest\'s choice from that: %g times the worst, %.2f N m at every joint, lasting %.1f s. With it the '
      'same standing (another timing draw) raises nothing. The 1 kg part FALLS out of the hand when the arm has stood 2 s at the dock: '
      '%.2f s later %s reports %.2f N m %s than the twin expects and the plan stops (%d joints report in all). A quarter of it '
      '(0.25 kg) lost: %s'
      % (WF.looks * simp.m.opt.timestep, QUIET_S, ' / '.join('%.3f' % WF.worst[j] for j in JOINTS), TOL_X, W_TOL, FOR_S,
         ed[0]['time_s'] - lost_at if ed else float('nan'), ed[0]['subject'][-7:-1] if ed else '?', abs(ed[0]['magnitude']) if ed else float('nan'),
         'less' if ed and abs(ed[0]['magnitude'] + 0) and ed[0]['magnitude'] * hold_of('arm', POSE['dock'], HEAD_KG)[ed[0]['subject'].split("'")[1]] < 0 else 'other',
         len(ed), ('seen %.2f s later, %.2f N m at %s' % (el[0]['time_s'] - lost_l, abs(el[0]['magnitude']), el[0]['subject'][-7:-1])) if el
         else 'NOT seen with this watch (it is inside the %.2f N m allowed)' % W_TOL),
      WR['outcome']['complete'] and not WR['events'] and WF.looks * simp.m.opt.timestep > 4.0 and WR2['outcome']['complete'] and not WR2['events']
      and ed and ed[0]['kind'] == 'force_mismatch' and 0.2 <= ed[0]['time_s'] - lost_at < 2.0
      and WD['outcome']['stopped'].get('stand at the dock with the driver', '').startswith('event: force_mismatch'),
      (WF.worst, W_TOL, WR['outcome'], WR2['events'], ed, el, WD['outcome']))

# ---- a joint's board restarts on this arm: nothing drives the joint until it is up (this arm's model has no brake)
def restart_trial(seed, joint, plan_at=None):
    """Standing at the dock with the 1 kg part (plan_at None), or plan_at seconds into the plan: the joint's board restarts."""
    ts_, sim_ = prepared(seed)
    seen = dict(at=None, q=None, z=None, fell=0.0, drop=0.0, up=None, down_drop=None, down_w=None)

    def note():
        if seen['at'] is None:
            return
        seen['fell'] = max(seen['fell'], abs(sim_.read(joint) - seen['q']))
        seen['drop'] = max(seen['drop'], seen['z'] - float(sim_.d.site_xpos[sim_.arm.site][2]))
        if seen['down_drop'] is None and joint not in ts_.arm.not_driven():     # the moment the board is up again
            seen['down_drop'], seen['down_w'] = seen['drop'], float(sim_.d.qvel[sim_.arm.dadr[JOINTS.index(joint)]])

    def go():
        seen['at'], seen['q'], seen['z'] = sim_.now(), sim_.read(joint), float(sim_.d.site_xpos[sim_.arm.site][2])
        seen['up'] = ts_.arm.restart(joint) - sim_.now()
    if plan_at is None:
        go()
        ts_.run(sim_.now() + 2.0, lambda _s: note())
        return seen, None, ts_
    t0 = sim_.now()

    def adv():
        if seen['at'] is None and sim_.now() - t0 >= plan_at:
            go()
        ts_.step()
        note()
    pol = dict({k: 'give_up' for k in AT.STOP_KINDS}, fault='resume')
    return seen, AT.supervise(PLAN, 'halt_all', {'arm': ts_}, ARGS, adv, ts_.arm.now, 120.0, pol, 3, {'arm': (3.0, 'smooth')}), ts_


J2 = JOINTS[1]
RS, _r, _t = restart_trial(13, J2)
RP, RV, tsr = restart_trial(14, J2, plan_at=1.5)
rk = [r_['run']['outcome']['stopped'] for r_ in RV['rounds'] if 'run' in r_]
check('A JOINT\'S BOARD RESTARTS on this arm (joint 2, the one that carries most; the restart takes %.3f s by the board\'s timing '
      'profile, and nothing drives the joint meanwhile: this model has no brake). Standing at the dock with the 1 kg part: the '
      'joint gives way %.3f rad and the tool point drops %.1f mm before the board\'s own controller, come up holding from rest, '
      'has the load (looked at for 2 s). Of that drop %.1f mm had happened when the board was up again, the joint then turning at '
      '%.2f rad/s: the rest is the controller catching a falling arm from rest, knowing nothing of the load. In a move, 1.5 s into the plan: the step ends at once as a fault ("%s"), the plan waits %.3f s for the '
      'board (the tool point %.1f mm lower by then), goes on from where the arm stands and is %s in %d rounds'
      % (RS['up'], RS['fell'], RS['drop'] * 1e3, RS['down_drop'] * 1e3, abs(RS['down_w']), list(rk[0].values())[0][:62] if rk and rk[0] else '', RV['rounds'][0].get('waited_s', float('nan')),
         RP['down_drop'] * 1e3, RV['result'], len(RV['rounds'])),
      RS['fell'] > 0 and RS['drop'] > 0 and RS['down_drop'] is not None and RS['down_drop'] <= RS['drop'] and rk and list(rk[0].values())[0].startswith("fault: joint '%s'" % J2)
      and 0 < RV['rounds'][0]['waited_s'] <= RP['up'] + 0.01 and RV['result'] == 'complete' and len(RV['rounds']) == 2
      and tsr.changer.on_arm is None, (RS, RP, RV['result'], rk, [r_.get('safe') for r_ in RV['rounds']]))

# ---- something in the way of this arm that gives (ao_tools.ContactWatch): how hard the tool point presses on it
def tool_at(pose):
    d_ = mujoco.MjData(probe.m)
    d_.qpos[:] = probe.m.qpos0
    for j in JOINTS:
        d_.qpos[probe.qadr[j]] = pose[j]
    mujoco.mj_forward(probe.m, d_)
    return np.array(d_.site_xpos[probe.arm.site])


X0, X1 = tool_at(POSE['dock']), tool_at(POSE['rack'])
WALL_DIR = (X1 - X0) / float(np.linalg.norm(X1 - X0))
WALL_AT, WALL_K = float(WALL_DIR @ (X0 + X1)) / 2, 2000.0      # selftest choices: it begins half way to the rack and gives 2000 N a metre
C_QUIET, C_FOR = 0.3, 0.05                                      # selftest choices, as on the made-up cell


def contact_run(seed, tol, wall, twin=False):
    ts_, sim_ = prepared(seed)
    ts_.arm.guard(dict.fromkeys(JOINTS, LIM), GUARD_S, (lambda j, pose: hold_of('arm', pose, ts_.carried_kg())[j]) if twin else None)
    if wall:
        sim_.wall = (WALL_DIR, WALL_AT, WALL_K)
    cw_ = AT.ContactWatch(ts_, 'arm', hold_of, tol, C_QUIET, C_FOR) if tol else None
    seen = dict(peak=0.0, touched=None, deep=0.0)

    def adv():
        ts_.step()
        if sim_.wall_n > 0:
            seen['touched'] = seen['touched'] if seen['touched'] is not None else sim_.now()
            seen['peak'], seen['deep'] = max(seen['peak'], sim_.wall_n), max(seen['deep'], sim_.wall_n / WALL_K)
    R = AT.run_plan(PL.Orchestrator(PLAN[:1], 'halt_all'), {'arm': AT.ToolStepper(ts_, **ARGS)}, adv, ts_.arm.now, 60.0,
                    events=cw_.poll if cw_ else None,
                    on_event=dict(new_object='stop', object_update='stop', camera_moved='pass', force_mismatch='stop', alignment_mismatch='stop'),
                    whose=lambda e: 'arm')
    ts_.run(sim_.now() + 1.0)
    return R, cw_, seen, ts_, sim_


K0, kw0, _s0, _t0, _m0 = contact_run(15, dict(zip(JOINTS, EFFORT)), False)          # the widest watch: this run only MEASURES
K_TOL = {j: 3.0 * max(kw0.worst[j], 0.05) for j in JOINTS}                         # three times the ordinary difference (0.05 N m at least)
K1, kw1, _s1, _t1, _m1 = contact_run(16, K_TOL, False)
K2, _kw2, s2, t2, m2 = contact_run(17, None, True)
K3, kw3, s3, t3, m3 = contact_run(17, K_TOL, True)
K4, kw4, s4, t4, m4 = contact_run(17, K_TOL, True, twin=True)
e3 = K3['events']
check('SOMETHING IN THE WAY of this arm that gives (%.0f N a metre, met half way to the rack; selftest choices). In the ordinary '
      'move the drives of joints 1..7 differ from what holds the arm at the pose it passes by at most %s N m; the contact watch '
      'is three times that at each joint and says nothing in an ordinary move. With the guard alone the arm %s: the tool point '
      'presses %.0f N into the thing, %.0f mm deep (stopped: %s). With the contact watch the move is stopped %.3f s after '
      'touching ("%s"), the most it pressed %.0f N, %.0f mm deep. The halt holds the arm where it IS (where it was last told lies further '
      'in; holding there pressed 10 N before the halt was changed): a second later it presses %.1f N, with what the loops had '
      'gathered. With the guard told what the twin says each joint holds, the loops are started again there carrying just '
      'that: a second later it presses %.1f N'
      % (WALL_K, ' / '.join('%.2f' % kw0.worst[j] for j in JOINTS),
         'arrives' if K2['outcome']['complete'] else 'does not arrive', s2['peak'], s2['deep'] * 1e3,
         '; '.join(K2['outcome']['stopped'].values())[:70] or 'no', (e3[0]['time_s'] - s3['touched']) if e3 and s3['touched'] else float('nan'),
         e3[0]['subject'] if e3 else '', s3['peak'], s3['deep'] * 1e3, m3.wall_n, m4.wall_n),
      K0['outcome']['complete'] and kw0.looks > 500 and K1['outcome']['complete'] and not K1['events']
      and s2['peak'] > 0 and e3 and e3[0]['kind'] == 'force_mismatch' and s3['peak'] < s2['peak']
      and list(K3['outcome']['stopped'].values())[0].startswith('event: force_mismatch') and K4['events'] and m4.wall_n < m3.wall_n,
      (kw0.worst, K_TOL, K1['events'], s2, K2['outcome'], s3, e3[:1]))

# ---- on request: the task at several move times, as figures for the physics side (TOOL_TASK_REPORT=1; not a check)
if os.environ.get('TOOL_TASK_REPORT'):
    def tcp_length(a, b, n=200):
        pts = [probe.arm.fk(np.array([a[j] + (b[j] - a[j]) * k / n for j in JOINTS]))[0] for k in range(n + 1)]
        return float(sum(np.linalg.norm(q - p) for p, q in zip(pts, pts[1:])))
    q_of = lambda pose: np.array([pose[j] for j in JOINTS])
    rep = dict(poses={k: [round(v, 4) for v in q_of(p)] for k, p in POSE.items()}, payload_kg=1.0, head_kg=HEAD_KG,
               hold_nm={k: [round(float(v), 3) for v in probe.arm.holding_torque(q_of(p), 1.0, loads)] for k, p in POSE.items()},
               tcp_path_rack_to_dock_m=round(tcp_length(POSE['rack'], POSE['dock']), 4), runs=[])
    for move_s, prof in [(m_, p_) for p_ in ('smooth', 'line') for m_ in (1.5, 3.0, 6.0)]:
        ts, sim = scene(3, None)
        for j_ in JOINTS:                   # the arm starts at rest AT the dock's pose, not at the model's reference pose
            sim.d.qpos[sim.qadr[j_]] = POSE['dock'][j_]
        mujoco.mj_forward(sim.m, sim.d)
        ts.arm.command(POSE['dock'])
        sim.payload_kg = 1.0
        ts.run(1.0)
        sim.screw = True
        T = TT.run(ts, [('move', 'rack', move_s, prof), ('take', 'rack'), ('move', 'dock', move_s, prof), ('work', 'dock', BIT_NM, SP['speed'], True),
                        ('finish', 'dock'), ('move', 'rack', move_s, prof), ('put_down', 'rack')], POSE, {}, moving_rad_s=0.01, settle_s=3.0,
                   settled_rad=0.003, work_timeout_s=5.0)
        mv = next(r for r in T['steps'] if r['step'][:2] == ('move', 'dock'))
        rep['runs'].append(dict(move_s=move_s, profile=prof, time_s=round(T['time_s'], 3), all_ok=all((r['answer'] == 'applied' and r['settled']) if r['step'][0] == 'move'
                                                                                      else r['answer']['ok'] for r in T['steps']),
                                task={k: [round(T['joints'][j][k], 3) for j in JOINTS] for k in ('moving_s', 'holding_s', 'peak_speed_rad_s', 'rms_torque_nm', 'peak_torque_nm')},
                                longest_still_seconds_mean_peak_from=[None if T['joints'][j]['longest_still'] is None else [round(T['joints'][j]['longest_still'][k_], 3) for k_ in ('seconds', 'mean_abs_torque_nm', 'peak_torque_nm', 'from_s')] for j in JOINTS],
                                rack_to_dock={k: [round(mv['joints'][j][k], 3) for j in JOINTS] for k in ('peak_speed_rad_s', 'peak_speed_after_s', 'rms_torque_nm', 'peak_torque_nm', 'moved_rad')},
                                rack_to_dock_seconds=round(mv['seconds'], 3), spindle={k: round(v, 3) for k, v in T['spindle'].items()}))
    # the long reach: two sample poses where one joint turns a large inertia and does most of the travel
    def inertia_about(q, k):
        d = mujoco.MjData(probe.m)
        d.qpos[:] = probe.m.qpos0
        for j, v in zip(JOINTS, q):
            d.qpos[probe.qadr[j]] = v
        mujoco.mj_forward(probe.m, d)
        e, res = np.zeros(probe.m.nv), np.zeros(probe.m.nv)
        e[probe.arm.dadr[k]] = 1.0
        mujoco.mj_mulM(probe.m, d, res, e)
        return float(res[probe.arm.dadr[k]])
    at_rest = arm_samples._own_pairs(probe.arm, probe.m.qpos0[probe.arm.qadr])

    def free(a, b, n=60):               # no body of the model touches another anywhere along the straight line in joint space
        qa, qb = np.array(SET['poses'][a]), np.array(SET['poses'][b])
        return all(not (arm_samples._own_pairs(probe.arm, qa + (qb - qa) * k / n) - at_rest) for k in range(n + 1))

    def long_reach(k, by='inertia'):
        # by 'inertia': among the poses where joint k turns a large inertia; by 'weight': where weight loads it most
        J1 = [inertia_about(q, k) for q in SET['poses']]
        W_ = [abs(t[k]) for t in SET['torques']]
        heavy = [i for i, v in enumerate(J1) if v >= 0.7 * max(J1)] if by == 'inertia' else [i for i, v in enumerate(W_) if v >= 0.7 * max(W_)]
        score = lambda a, b: 2 * abs(SET['poses'][a][k] - SET['poses'][b][k]) - sum(abs(x - y) for x, y in zip(SET['poses'][a], SET['poses'][b]))
        pairs = sorted(((a, b) for a in heavy for b in heavy if a < b), key=lambda ab: -score(*ab))
        tried = 0
        for ia, ib in pairs:
            tried += 1
            if free(ia, ib):
                break
        else:
            return 'no pair of heavy sample poses has a free straight line between them'
        LP = dict(a=dict(zip(JOINTS, SET['poses'][ia])), b=dict(zip(JOINTS, SET['poses'][ib])))
        long_ = dict(poses={k: [round(v, 4) for v in q_of(p)] for k, p in LP.items()}, joint=k + 1, chosen_by=by, inertia_kg_m2=[round(J1[ia], 4), round(J1[ib], 4)],
                     inertia_max_kg_m2=round(max(J1), 4), candidates=len(heavy), pairs_tried=tried, tcp_path_m=round(tcp_length(LP['a'], LP['b']), 4),
                     hold_nm={k: [round(float(v), 3) for v in probe.arm.holding_torque(q_of(p), 1.0, loads)] for k, p in LP.items()}, runs=[])
        for move_s in (1.5, 3.0, 6.0):
            ts, sim = scene(3, None)
            sim.payload_kg = 1.0
            ts.changer.seated['rack'] = None            # the driver is on the arm for this run: its weight rides, no station is used
            ts.changer.on_arm = 'driver'
            ts._tell()
            for j_ in JOINTS:
                sim.d.qpos[sim.qadr[j_]] = LP['a'][j_]
            mujoco.mj_forward(sim.m, sim.d)
            ts.arm.command(LP['a'])
            ts.run(1.0)
            base = int(sim.d.ncon)
            touched = [0]
            pairs_seen = set()
            orig = sim.step
            def stp(orig=orig, sim=sim, touched=touched, base=base, pairs_seen=pairs_seen):
                orig()
                touched[0] = max(touched[0], int(sim.d.ncon) - base)
                for i_ in range(sim.d.ncon):
                    c_ = sim.d.contact[i_]
                    pairs_seen.add(tuple(sorted((mujoco.mj_id2name(sim.m, mujoco.mjtObj.mjOBJ_BODY, sim.m.geom_bodyid[c_.geom1]) or 'world',
                                                 mujoco.mj_id2name(sim.m, mujoco.mjtObj.mjOBJ_BODY, sim.m.geom_bodyid[c_.geom2]) or 'world'))))
            ts.arm._step = stp
            T = TT.run(ts, [('move', 'b', move_s, 'smooth'), ('move', 'a', move_s, 'smooth')], LP, {}, moving_rad_s=0.01, settle_s=3.0, settled_rad=0.003,
                       work_timeout_s=5.0)
            mv = T['steps'][0]
            long_['runs'].append(dict(move_s=move_s, settled=[r['settled'] for r in T['steps']], seconds=[round(r['seconds'], 3) for r in T['steps']],
                                      carried_kg=ts.carried_kg(), new_contacts=touched[0], off_rad=[r['off_rad'] for r in T['steps']],
                                      touching=sorted('%s / %s' % p_ for p_ in pairs_seen - at_rest),
                                      a_to_b={k: [round(mv['joints'][j][k], 3) for j in JOINTS] for k in ('peak_speed_rad_s', 'peak_speed_after_s', 'rms_torque_nm', 'peak_torque_nm', 'moved_rad')},
                                      both={k: [round(T['joints'][j][k], 3) for j in JOINTS] for k in ('moving_s', 'holding_s', 'rms_torque_nm', 'peak_torque_nm')}))
        return long_
    rep['long_reach'] = long_reach(0)
    rep['long_reach_joint2'] = long_reach(1)
    rep['long_reach_joint2_loaded'] = long_reach(1, 'weight')
    # a wire laid ROUND AN ASSEMBLY (rm-wire-1; Dustin 2026-12-29: the wire is part of the assembly and is held in its
    # place for good). The assembly here is the selftest's made-up box (60 mm square: terminal, clip, bend, clip,
    # terminal), NOT a designed product: it shows the route's mechanism and gives the arm's side of the figures.
    from robot_mounts.custom import wire_route as WR
    OUT = [0.0, 0.0, -1.0]                  # the box's surface faces the tool: outward is against the tool axis
    ROUTE = [WR.point('t1', 'terminal', [0.0, 0.0, 0.0], holds_without_power='yes', outward=OUT),
             WR.point('c1', 'holder', [0.06, 0.0, 0.0], holder_ref='clip-a', holds_without_power='yes', bend_radius_m=0.006, outward=OUT),
             WR.point('b1', 'bend', [0.06, 0.03, 0.0], bend_radius_m=0.006, outward=OUT),
             WR.point('c2', 'holder', [0.03, 0.06, 0.0], holder_ref='clip-b', holds_without_power='yes', bend_radius_m=0.006, outward=OUT),
             WR.point('t2', 'terminal', [0.0, 0.06, 0.0], holds_without_power='yes', outward=OUT)]
    CK = WR.check('test-box (made up)', dict(kind='test wire', diameter_m=0.0012, least_bend_radius_m=0.005, stripped=True), ROUTE, 0.08,
                  'selftest: a made-up longest unheld span')
    STANDOFF = 0.01
    lay = None
    for idx in sorted(range(len(SET['poses'])), key=lambda i: abs(SET['torques'][i][1])):       # from the least loaded pose up
        q0 = np.array(SET['poses'][idx])
        p0, R0 = probe.arm.fk(q0)
        ax = R0 @ probe.arm.axis_local
        u = np.cross(ax, [0.0, 0.0, 1.0] if abs(ax[2]) < 0.9 else [1.0, 0.0, 0.0])
        u /= np.linalg.norm(u)
        v = np.cross(ax, u)
        for flip in (1.0, -1.0):            # the box turned half a turn about the tool axis, if the first way cannot be followed
            rot = np.column_stack([flip * u, flip * v, ax])
            tp = np.array(WR.tool_points(ROUTE, rot.tolist(), (p0 + STANDOFF * ax).tolist(), STANDOFF))
            try:
                q, per, ok_ = q0, [], True
                for st in CK['stretches']:
                    pts, _al = arm_path.polyline(tp[st['first']:st['last'] + 1], 0.002)
                    f = arm_path.follow(probe.arm, q, pts, pos_tol_m=0.0005, axis_tol_rad=0.01, max_joint_step_rad=0.1, iters=200)
                    ok_ = ok_ and all(not (arm_samples._own_pairs(probe.arm, np.array(x)) - at_rest) for x in f['poses'][::5])
                    per.append((f, pts))
                    q = np.array(f['poses'][-1])
            except ValueError:
                continue
            if ok_:
                lay = dict(sample=idx, per=per, origin=(p0 + STANDOFF * ax), rot=rot)
                break
        if lay:
            break
    if lay is None:
        rep['wire_route'] = 'no sample pose was found from which the test route can be followed'
    else:
        turned = np.sum([f['turned_rad'] for f, _p in lay['per']], axis=0)
        all_pts = np.vstack([pts for _f, pts in lay['per']])
        out = dict(what='a wire route on a MADE-UP test assembly (a 60 mm box: terminal, clip, bend, clip, terminal), not a designed product; '
                        'the tool point %g m off its surface, the tool axis kept square to it' % STANDOFF,
                   route=dict(ok=CK['ok'], length_m=round(CK['length_m'], 4), holders=CK['holders'],
                              stretches=[dict(frm=s_['frm'], to=s_['to'], length_m=round(s_['length_m'], 4)) for s_ in CK['stretches']],
                              bends=[dict(at=b_['at'], angle_deg=round(float(np.degrees(b_['angle_rad'])), 1), radius_m=b_['radius_m']) for b_ in CK['bends']]),
                   start_sample=lay['sample'], start_pose=[round(v_, 4) for v_ in lay['per'][0][0]['poses'][0]],
                   assembly_origin_m=[round(float(v_), 4) for v_ in lay['origin']], turned_rad=[round(float(v_), 3) for v_ in turned], runs=[])
        for speed in (0.05, 0.02):
            steps, missing = WR.lay_steps(CK, [[dict(zip(JOINTS, q)) for q in f['poses']] for f, _p in lay['per']], speed, {})
            ts, sim = scene(3, None)
            first = steps[0][1][0]
            for j_ in JOINTS:
                sim.d.qpos[sim.qadr[j_]] = first[j_]
            mujoco.mj_forward(sim.m, sim.d)
            ts.arm.command(first)
            ts.run(1.0)
            rec = []
            T = TT.run(ts, steps, {}, {}, moving_rad_s=0.01, settle_s=3.0, settled_rad=0.003, work_timeout_s=5.0,
                       watch=lambda ts_, st_, sim=sim, rec=rec: rec.append((sim.now(), sim.d.site_xpos[sim.arm.site].copy(), st_[0])))
            on = [(t_, p_) for t_, p_, k_ in rec if k_ == 'path']
            tp_ = np.array([p_ for _t, p_ in on])
            tt_ = np.array([t_ for t_, _p in on])
            sp_ = np.linalg.norm(np.diff(tp_, axis=0), axis=1) / np.maximum(np.diff(tt_), 1e-9)
            dev = max(float(np.min(np.linalg.norm(all_pts - p_, axis=1))) for p_ in tp_[::10])
            out['runs'].append(dict(tool_speed_m_s=speed, time_s=round(T['time_s'], 3), lower_bound=bool(missing), not_stated=missing,
                                    all_settled=all(r_['settled'] for r_ in T['steps']), stretch_seconds=[round(r_['seconds'], 3) for r_ in T['steps']],
                                    tool_speed_peak_m_s=round(float(sp_.max()), 4), tool_off_route_max_m=round(dev, 5),
                                    joints={k_: [round(T['joints'][j][k_], 3) for j in JOINTS] for k_ in ('peak_speed_rad_s', 'rms_torque_nm', 'peak_torque_nm', 'moved_rad')},
                                    longest_still_seconds_mean_peak_from=[None if T['joints'][j]['longest_still'] is None else [round(T['joints'][j]['longest_still'][k_], 3) for k_ in ('seconds', 'mean_abs_torque_nm', 'peak_torque_nm', 'from_s')] for j in JOINTS]))
        rep['wire_route'] = out
    print('REPORT ' + json.dumps(rep))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
