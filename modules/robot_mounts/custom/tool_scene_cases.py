"""A small made-up CELL for selftests that need a whole tool scene (assembly_orchestrator's plan runner among them):
a two-joint arm (each joint a bare inertia with damping under a load), a coupling, three heads (a gripper, a driver
and a nut runner whose engine is at the station), a rack pocket each, and one dock whose board keeps a spindle
program per head. Pure Python. Every number is a selftest choice, not a fact of any arm, head or dock.

    cell(seed, velocity=None, on_arm='drv', encoder=False) -> (ToolScene, World, DockBoard)
"""
import json
import os
from types import SimpleNamespace

import controlspace
from controlspace.custom import control_arm_scene as AS
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from controlspace.custom import control_vm_cases as VK
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import tool_heads as TH
from robot_mounts.custom import tool_scene as TS
from robot_mounts.custom import tool_spindle_board as SB

KEPT = TM.load_file(os.path.join(os.path.dirname(os.path.abspath(controlspace.__file__)), 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
PID_STEP = 'pid, 16 fraction bits'
DT, PERIOD, OMEGA, G = 0.001, 0.01, 12.0, 9.81
PHYS = dict(a=dict(J=0.4, b=1.0, load=-6.0, lever=0.5), b=dict(J=0.05, b=0.5, load=1.5, lever=0.1))
JOINTS = [dict(name='a', lower_rad=-1.0, upper_rad=2.0, effort_nm=20.0, velocity_rad_s=None),
          dict(name='b', lower_rad=-0.5, upper_rad=0.5, effort_nm=5.0, velocity_rad_s=None)]
SP = dict(J=2e-4, b=1e-3, w=40.0, period=0.005, screw_nm_per_rad=0.05)
POSE = dict(rack_g=dict(a=0.2, b=0.1), rack_d=dict(a=0.5, b=-0.2), rack_n=dict(a=0.35, b=0.0), dock=dict(a=1.2, b=0.3), away=dict(a=0.8, b=0.0))
KP, KI = 2 * SP['J'] * SP['w'] - SP['b'], SP['J'] * SP['w'] ** 2


class World:
    def __init__(self):
        self.t, self.k = 0.0, 0
        self.q, self.w, self.u = {j: 0.0 for j in PHYS}, {j: 0.0 for j in PHYS}, {j: 0.0 for j in PHYS}
        self.kg, self.sw, self.sa, self.su, self.screw = 0.0, 0.0, 0.0, 0.0, False
        self.on_arm_nm, self.taken = 0.0, []
        self.stuck = {}                 # joint -> True: it does not move (a jam), for tests of a move that does not arrive
        self.held = lambda: False       # is the arm locked onto a head that a locked station holds? (set by cell())
        self.wall = {}                  # joint -> (at_rad, N m per rad): something in the way beyond that angle, that gives
        self.wall_nm = {j: 0.0 for j in PHYS}       # what it presses back with now

    def set_carried(self, loads):
        self.kg = sum(ld['mass_kg'] for ld in loads)

    def reaction(self, by, nm):
        self.on_arm_nm = -nm if by == 'arm' else 0.0
        if by is not None and (not self.taken or self.taken[-1] != by):
            self.taken.append(by)

    def step(self):
        for j, p in PHYS.items():
            if self.stuck.get(j) or self.held():        # a jam; or the dock's lock, which holds the arm by its head
                self.w[j] = 0.0
                continue
            ext = self.on_arm_nm if j == 'b' else 0.0
            at, k = self.wall.get(j, (None, 0.0))
            self.wall_nm[j] = -k * (self.q[j] - at) if at is not None and self.q[j] > at else 0.0
            ext += self.wall_nm[j]
            self.w[j] += DT * (self.u[j] + p['load'] - self.kg * G * p['lever'] + ext - p['b'] * self.w[j]) / p['J']
            self.q[j] += DT * self.w[j]
        res = min(SP['screw_nm_per_rad'] * max(self.sa, 0.0), abs(self.su)) if self.screw else 0.0
        self.sw += DT * (self.su - res - SP['b'] * self.sw) / SP['J']
        self.sa += DT * self.sw
        self.k += 1
        self.t = self.k * DT


def _rows():
    m = SimpleNamespace(objectTables={c.__name__: {} for c in B.ROBOT_MOUNTS_CLASSES})

    def row(cls, **k):
        m.objectTables[cls.__name__][k['name']] = SimpleNamespace(**k)

    row(B.RoboticToolCoupling, name='cp', arm_ref='two-joint', on_link='b',
        face_json=json.dumps(dict(at_m=[0.1, 0, 0], axis=[1, 0, 0], x_axis=[0, 1, 0])), arm_half_mass_kg=0.1, head_half_mass_kg=0.05,
        seat='balls on grooves', lock_kind='spring-ball-lock', lock_holds_without_power='yes', lock_torque_nm='2.0',
        lock_axial_n='not stated', lock_moment_nm='not stated', repeat_m='not stated', lines_json='[]', source='selftest')
    head = dict(coupling_ref='cp', com_json='[0, 0, 0.04]', tool_point_json='[0, 0, 0.1]', spindle_axis_json='[0, 0, 1]', drive_unit_ref='',
                engine_at_json='[]', spindle_ratio=1.0, spindle_efficiency='not stated', electrical_json='{}', spindle_torque_nm='not stated',
                spindle_speed_rad_s='not stated', source='selftest')
    row(B.RoboticToolHead, name='grip', kind='gripper', mass_kg=0.3, engine_place='none',
        **dict(head, com_json='[0, 0, 0.05]', tool_point_json='[]', spindle_axis_json='[]', spindle_ratio=None, spindle_efficiency='',
               spindle_torque_nm='', spindle_speed_rad_s=''))
    row(B.RoboticToolHead, name='drv', kind='driver', mass_kg=0.2, engine_place='at-station', **head)
    row(B.RoboticToolHead, name='nut', kind='other', mass_kg=0.25, engine_place='at-station', **head)
    for n in ('rack_g', 'rack_d', 'rack_n'):
        row(B.RoboticToolStation, name=n, kind='rack-pocket', cell_ref='', jig_ref='', coupling_ref='cp', lock_kind='detent',
            lock_holds_without_power='yes', hold_torque_nm='not stated', hold_axial_n='not stated', hold_moment_nm='not stated',
            senses_seated='yes', drive_unit_ref='', feeds_head='no', source='selftest')
    row(B.RoboticToolStation, name='dock', kind='jig-dock', cell_ref='', jig_ref='jig', coupling_ref='cp', lock_kind='vice',
        lock_holds_without_power='yes', hold_torque_nm='1.0', hold_axial_n='not stated', hold_moment_nm='not stated',
        senses_seated='yes', drive_unit_ref='unit-d', feeds_head='no', source='selftest')
    return (TH.read_coupling(m, 'cp'), [TH.read_head(m, n) for n in ('grip', 'drv', 'nut')],
            [TH.read_station(m, n) for n in ('rack_g', 'rack_d', 'rack_n', 'dock')])


CP, HEADS, STATIONS = _rows()
def _dock(encoder):
    """The dock's board, its speed from an analogue signal or (encoder=True) from an MT6701 on the spindle, three pins."""
    pins = dict(VK.PINS, enc_cs_pin='PB2', enc_clk_pin='PB5', enc_data_pin='PB4') if encoder else VK.PINS
    if encoder:
        pins = {k: v for k, v in pins.items() if k != 'adc'}
    knobs = {k: v for k, v in VK.KNOBS.items() if not (encoder and k.startswith('adc_'))}
    return SB.build_dock('dock', TS.spindle_design('rest', KP, KI, 0.0, 0.1, SP['period']),
                         [dict(head=HEADS[1], design=TS.spindle_design('spin-drv', KP, KI, 60.0, 1.0, SP['period']), slot=0),
                          dict(head=HEADS[2], design=TS.spindle_design('spin-nut', KP, KI, 20.0, 0.4, SP['period']), slot=1)],
                         'atmega328p', pins, knobs, VK.CAPS,
                         None if encoder else dict(value_at_zero_code=-64.0, value_at_full_scale=64.0,
                                                   source='selftest: -64 to +64 rad/s over the converter\'s range'),
                         dict(value_at_full_duty=1.0, source='selftest: full duty means 1 N m at the bit'), dict(VK.LINK_STOPS, loop_name='dock'),
                         VK.BAUD_OP, VK.STORE,
                         encoder=dict(name='mt6701-ssi', measure='speed', turns_per_output_turn=(1, 1), direction=1, status_bad_mask=0b1000,
                                      bad_frames_max=3, dead_window=64, zero_count=0, source='selftest: an MT6701 on the spindle') if encoder else None)


DOCK, DOCK_ENC = _dock(False), _dock(True)


def _design(j, name, joints):
    sp = next(x for x in joints if x['name'] == j)
    return AS.joint_design(name, lower_rad=sp['lower_rad'], upper_rad=sp['upper_rad'], effort=sp['effort_nm'], period_s=PERIOD,
                           **{k: v for k, v in AS.gains(PHYS[j]['J'], PHYS[j]['b'], OMEGA).items() if k != 'form'})


def cell(seed, velocity=None, on_arm='drv', encoder=False):
    """velocity: {joint: rad/s} stated speed limits (a joint left out states none). on_arm: the head on the arm at the
    start; the others sit in their rack pockets. encoder: the dock's board reads the spindle's speed from an encoder
    (its data line can then be cut: `db.line_dead = True`)."""
    joints = [dict(j, velocity_rad_s=(velocity or {}).get(j['name'])) for j in JOINTS]
    sset = dict(arm='two-joint (made up for selftests)', payload_kg=0.0, torque_meaning='load torque about the joint axis; holding = minus this',
                joints=joints, poses=[[0.0, 0.0], [1.0, 0.25], [1.5, -0.4]], torques=[[-6.0, 1.5]] * 3)
    w = World()
    loops = {j: TD.TimedLoop(KEPT, _design(j, j + '-first', joints), _design(j, j + '-core', joints), 'sp', 'y', 'drive', (PID_STEP, 'interpreted'),
                             (PID_STEP, 'compiled'), 10, seed * 100 + i, next(x for x in joints if x['name'] == j)['effort_nm'])
             for i, j in enumerate(sorted(PHYS))}
    arm = AS.ArmScene(sset, loops, lambda: w.t, lambda j: w.q[j], lambda j, v: w.u.__setitem__(j, v), w.step)
    w.sa = 0.3                              # where the spindle stands at the start (not on an encoder's zero)
    db = SB.DockBoard(DOCK_ENC, angle=lambda: w.sa) if encoder else SB.DockBoard(DOCK)
    db.prepare()
    home = dict(grip='rack_g', drv='rack_d', nut='rack_n')
    ch = TH.Changer(CP, HEADS, STATIONS, {s: h for h, s in home.items() if h != on_arm}, on_arm=on_arm, free_run_torque_nm=None)
    sp = lambda h: dict(loop=db.loop_for(h), read=lambda: w.sw, drive=lambda v: setattr(w, 'su', v), reaction=w.reaction)
    ts = TS.ToolScene(arm, ch, {}, {k: v for k, v in POSE.items() if k != 'away'}, 0.002, w.set_carried, dict(drv=sp('drv'), nut=sp('nut')))
    w.held = lambda: (ch.mated is not None and ch.seated.get(ch.mated) is not None and ch.on_arm == ch.seated[ch.mated]
                      and bool(ch.station_locked.get(ch.mated)))
    arm.enable(True)
    return ts, w, db
