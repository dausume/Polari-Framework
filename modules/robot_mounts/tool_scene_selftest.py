"""Selftest of robot_mounts.custom.tool_scene: a tool changer on an arm scene of timed loops. Pure Python: the "world"
is two joints (each a bare inertia with damping under a load) and one spindle; the MuJoCo version, on a real arm
model, is tool_scene_mujoco_selftest. Every number is a selftest choice, not a fact of any arm, head or dock.

    PYTHONPATH=.:.. python3 -m robot_mounts.tool_scene_selftest
"""
import json
import os
import sys
from types import SimpleNamespace

import controlspace
from controlspace.custom import control_arm_scene as AS
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import tool_heads as TH
from robot_mounts.custom import tool_scene as TS
from robot_mounts.custom import tool_task as TT

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    return ''


KEPT = TM.load_file(os.path.join(os.path.dirname(os.path.abspath(controlspace.__file__)), 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
PID_STEP = 'pid, 16 fraction bits'
DT, PERIOD, OMEGA, G = 0.001, 0.01, 12.0, 9.81
# the arm: inertia, damping, the load with nothing carried (N m), and the lever a carried kilogram has on the joint (m)
PHYS = dict(a=dict(J=0.4, b=1.0, load=-6.0, lever=0.5), b=dict(J=0.05, b=0.5, load=1.5, lever=0.1))
SET = dict(arm='two-joint (made up for this selftest)', payload_kg=0.0, torque_meaning='load torque about the joint axis; holding = minus this',
           joints=[dict(name='a', lower_rad=-1.0, upper_rad=2.0, effort_nm=20.0, velocity_rad_s=None),
                   dict(name='b', lower_rad=-0.5, upper_rad=0.5, effort_nm=5.0, velocity_rad_s=None)],
           poses=[[0.0, 0.0], [1.0, 0.25], [1.5, -0.4]], torques=[[-6.0, 1.5]] * 3)
# the spindle: inertia at the bit, friction; the screw resists with a torque that grows with the angle turned
SP = dict(J=2e-4, b=1e-3, w=40.0, period=0.005, screw_nm_per_rad=0.05)
POSE = dict(rack_g=dict(a=0.2, b=0.1), rack_d=dict(a=0.5, b=-0.2), dock=dict(a=1.2, b=0.3), away=dict(a=0.8, b=0.0))


class World:
    def __init__(self):
        self.t, self.k = 0.0, 0
        self.q, self.w, self.u = {j: 0.0 for j in PHYS}, {j: 0.0 for j in PHYS}, {j: 0.0 for j in PHYS}
        self.kg = 0.0
        self.sw, self.sa, self.su, self.screw = 0.0, 0.0, 0.0, False
        self.on_arm_nm = 0.0            # the spindle's reaction on joint b (the spindle axis is taken along b's axis)
        self.taken = []

    def set_carried(self, loads):
        self.kg = sum(ld['mass_kg'] for ld in loads)

    def reaction(self, by, nm):
        self.on_arm_nm = -nm if by == 'arm' else 0.0
        if by is not None and (not self.taken or self.taken[-1] != by):
            self.taken.append(by)

    def step(self):
        for j, p in PHYS.items():
            ext = self.on_arm_nm if j == 'b' else 0.0
            self.w[j] += DT * (self.u[j] + p['load'] - self.kg * G * p['lever'] + ext - p['b'] * self.w[j]) / p['J']
            self.q[j] += DT * self.w[j]
        res = min(SP['screw_nm_per_rad'] * max(self.sa, 0.0), abs(self.su)) if self.screw else 0.0
        self.sw += DT * (self.su - res - SP['b'] * self.sw) / SP['J']
        self.sa += DT * self.sw
        self.k += 1
        self.t = self.k * DT


def jdesign(j, name):
    sp = next(x for x in SET['joints'] if x['name'] == j)
    return AS.joint_design(name, lower_rad=sp['lower_rad'], upper_rad=sp['upper_rad'], effort=sp['effort_nm'], period_s=PERIOD,
                           **{k: v for k, v in AS.gains(PHYS[j]['J'], PHYS[j]['b'], OMEGA).items() if k != 'form'})


M = SimpleNamespace(objectTables={c.__name__: {} for c in B.ROBOT_MOUNTS_CLASSES})


def row(cls, **k):
    M.objectTables[cls.__name__][k['name']] = SimpleNamespace(**k)


row(B.RoboticToolCoupling, name='cp', arm_ref='two-joint', on_link='b',
    face_json=json.dumps(dict(at_m=[0.1, 0, 0], axis=[1, 0, 0], x_axis=[0, 1, 0])), arm_half_mass_kg=0.1, head_half_mass_kg=0.05,
    seat='balls on grooves', lock_kind='spring-ball-lock', lock_holds_without_power='yes', lock_torque_nm='2.0',
    lock_axial_n='not stated', lock_moment_nm='not stated', repeat_m='not stated', lines_json='[]', source='selftest')
row(B.RoboticToolHead, name='grip', coupling_ref='cp', kind='gripper', mass_kg=0.3, com_json='[0, 0, 0.05]', tool_point_json='[]',
    spindle_axis_json='[]', engine_place='none', drive_unit_ref='', engine_at_json='[]', spindle_ratio=None, spindle_efficiency='',
    electrical_json='{}', spindle_torque_nm='', spindle_speed_rad_s='', source='selftest')
row(B.RoboticToolHead, name='drv', coupling_ref='cp', kind='driver', mass_kg=0.2, com_json='[0, 0, 0.04]', tool_point_json='[0, 0, 0.1]',
    spindle_axis_json='[0, 0, 1]', engine_place='at-station', drive_unit_ref='', engine_at_json='[]', spindle_ratio=1.0,
    spindle_efficiency='not stated', electrical_json='{}', spindle_torque_nm='not stated', spindle_speed_rad_s='not stated', source='selftest')
for n in ('rack_g', 'rack_d'):
    row(B.RoboticToolStation, name=n, kind='rack-pocket', cell_ref='', jig_ref='', coupling_ref='cp', lock_kind='detent',
        lock_holds_without_power='yes', hold_torque_nm='not stated', hold_axial_n='not stated', hold_moment_nm='not stated',
        senses_seated='yes', drive_unit_ref='', feeds_head='no', source='selftest')
row(B.RoboticToolStation, name='dock', kind='jig-dock', cell_ref='', jig_ref='jig', coupling_ref='cp', lock_kind='vice',
    lock_holds_without_power='yes', hold_torque_nm='1.0', hold_axial_n='not stated', hold_moment_nm='not stated',
    senses_seated='yes', drive_unit_ref='unit-d', feeds_head='no', source='selftest')
CP = TH.read_coupling(M, 'cp')
HEADS = [TH.read_head(M, 'grip'), TH.read_head(M, 'drv')]
STATIONS = [TH.read_station(M, n) for n in ('rack_g', 'rack_d', 'dock')]
# the same driver with its engine in the head (a 0.25 kg drive unit), on a coupling that passes power
CP_FED = dict(CP, lines=[dict(name='p', kind='power')], feeds_power=True)
DRV_IN = dict(HEADS[1], engine_place='in-head', drive_unit='unit-s', engine_at_m=[0.0, 0.0, 0.06])
KP, KI = 2 * SP['J'] * SP['w'] - SP['b'], SP['J'] * SP['w'] ** 2          # both poles of the speed loop at -w


def scene(seed, free=None, on_arm='grip', in_head=False, board=None):
    w = World()
    loops = {j: TD.TimedLoop(KEPT, jdesign(j, j + '-first'), jdesign(j, j + '-core'), 'sp', 'y', 'drive', (PID_STEP, 'interpreted'),
                             (PID_STEP, 'compiled'), 10, seed * 100 + i, next(x for x in SET['joints'] if x['name'] == j)['effort_nm'])
             for i, j in enumerate(sorted(PHYS))}
    arm = AS.ArmScene(SET, loops, lambda: w.t, lambda j: w.q[j], lambda j, v: w.u.__setitem__(j, v), w.step)
    sd = TS.spindle_design('spin', KP, KI, 60.0, 1.0, SP['period'])
    sl = TD.TimedLoop(KEPT, sd, sd, 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'), 10, seed * 100 + 9, 1.0)
    seated = {s: h for s, h in dict(rack_g='grip', rack_d='drv').items() if h != on_arm}
    ch = TH.Changer(CP_FED if in_head else CP, [HEADS[0], DRV_IN] if in_head else HEADS, STATIONS, seated, on_arm=on_arm, free_run_torque_nm=free)
    ts = TS.ToolScene(arm, ch, {'unit-s': dict(mass_kg=0.25)}, {k: v for k, v in POSE.items() if k != 'away'}, 0.002, w.set_carried,
                      dict(drv=dict(loop=board or sl, read=lambda: w.sw, drive=lambda v: setattr(w, 'su', v), reaction=w.reaction)))
    arm.enable(True)
    return ts, w


def go(ts, name, seconds=1.0, settle=1.0):
    r = ts.move(POSE[name], seconds)
    if r != 'applied':
        return r
    ts.run(ts.arm.now() + seconds + settle)
    return r


# ---- a swap: gripper down, driver up
ts, w = scene(1)
ts.run(1.0)
k0, u0 = ts.carried_kg(), dict(ts.arm.drives())
n1 = ts.put_down('rack_g')
go(ts, 'rack_g')
trace = []
r1 = ts.put_down('rack_g')
k1 = ts.carried_kg()
ts.run(ts.arm.now() + 1.0, lambda s: trace.append(abs(w.q['a'] - POSE['rack_g']['a'])))
u1 = dict(ts.arm.drives())
n2 = ts.take('rack_d')
go(ts, 'rack_d')
r2 = ts.take('rack_d')
ts.run(ts.arm.now() + 1.0)
u2 = dict(ts.arm.drives())
check('a swap on the arm scene: putting the gripper down is refused while the arm is not at its pocket (%s), and done '
      'once it is; the arm then carries %.2f kg in place of %.2f, the first joint\'s drive falls by the weight\'s torque '
      '(%.3f N m against m g lever = %.3f), and the joint moves at most %.4f rad while its loop takes up the change; the '
      'driver is taken at its own pocket and the arm carries %.2f kg'
      % (n1['why'], k1, k0, u0['a'] - u1['a'], 0.35 * G * 0.5, max(trace), ts.carried_kg()),
      n1['ok'] is False and 'rad from station' in n1['why'] and r1['ok'] and abs(k0 - 0.45) < 1e-12 and abs(k1 - 0.10) < 1e-12
      and abs((u0['a'] - u1['a']) - 0.35 * G * 0.5) < 0.02 and max(trace) < 0.02 and trace[-1] < 1e-4
      and n2['ok'] is False and r2['ok'] and abs(ts.carried_kg() - 0.35) < 1e-12 and abs((u2['a'] - u1['a']) - 0.25 * G * 0.5) < 0.02
      and ts.changer.on_arm == 'drv' and ts.changer.seated == dict(rack_g='grip', rack_d=None, dock=None), (n1, r1, r2, u0, u1, u2))

# ---- a job at the dock, the arm lets go and moves away while the spindle runs
go(ts, 'dock')
w.screw = True
wk = ts.work('dock', 0.6, 30.0, let_go=True)
qb = []
ts.run(ts.arm.now() + 0.3, lambda s: qb.append(abs(w.on_arm_nm)))
fast = ts.spindle_now()
mv = go(ts, 'away', 0.5, 2.5)
done = ts.spindle_now()
n3 = ts.finish('dock')
go(ts, 'dock')
fin = ts.finish('dock')
check('a job at the dock with the arm letting go: the spindle turns (%.1f rad/s after 0.3 s toward 30), the dock takes the '
      'torque and none of it reaches the arm\'s joints (%.1g N m); the arm, carrying only the coupling\'s half '
      '(%.2f kg), moves away while the screw is driven; the screw seats, the spindle stops at the job\'s torque limit '
      '(%.2f N m of 0.6, %.3f rad/s); finishing is refused while the arm is away and done when it is back: the head is '
      'on the arm again and the dock is empty'
      % (fast['speed_rad_s'], max(qb), 0.10, done['torque_nm'], done['speed_rad_s']),
      wk['ok'] and wk['spindle'] == 'applied' and fast['speed_rad_s'] > 5.0 and fast['taken_by'] == 'dock' and max(qb) == 0.0
      and mv == 'applied' and w.taken == ['dock'] and done['at_limit'] and abs(done['torque_nm'] - 0.6) < 1e-9
      and abs(done['speed_rad_s']) < 0.05 and n3['ok'] is False and fin['ok']
      and fin['done'] == ['drv stopped', 'at dock', 'coupling locked onto drv', 'station dock unlocked', 'left dock']
      and ts.changer.on_arm == 'drv' and w.su == 0.0 and abs(ts.carried_kg() - 0.35) < 1e-12, (wk, fast, done, n3, fin))

# ---- the arm stays on the head: it may not move away
ts, w = scene(2, on_arm='drv')
go(ts, 'dock')
wk2 = ts.work('dock', 0.6, 30.0, let_go=False)
n4 = ts.move(POSE['away'], 1.0)
ts.run(ts.arm.now() + 0.2)
check('with the arm staying on the head, a move away is refused while the dock holds the head; the dock still takes the '
      'torque; a torque above what the dock holds (0.9 N m x 1.25 > 1.0) does not start',
      wk2['ok'] and "holds the head the arm is locked onto" in n4 and ts.spindle_now()['taken_by'] == 'dock'
      and abs(w.q['a'] - POSE['dock']['a']) < 0.02
      and scene(2, on_arm='drv')[0].work('dock', 0.9, 30.0, let_go=True)['why'].startswith('the arm is'), (wk2, n4))
twice = ts.work('dock', 0.6, 30.0, let_go=False)             # asked again while it runs (random plans, seed 1440)
check('work asked a second time while the spindle runs is refused ("%s") and changes nothing: the arm is still held at the dock '
      '(before 2026-12-29 the refusal left it free to move away with the head locked in the dock), and a move away is still refused'
      % twice['why'], twice['ok'] is False and ts.changer.mated == 'dock' and ts.changer.running == 'drv'
      and 'holds the head the arm is locked onto' in ts.move(POSE['away'], 1.0), (twice, ts.changer.mated))
ts3, w3 = scene(2, on_arm='drv')
go(ts3, 'dock')
n5 = ts3.work('dock', 0.9, 30.0, let_go=True)
check('the same refusal with the arm at the dock: the dock would have to hold 1.125 N m and holds 1.0, so the spindle '
      'does not start, and NOTHING of the sequence is done: a sequence is done whole or not at all, so the head is still on the '
      'arm, the dock is neither holding nor locked, and what would have been done before the refusal is told (before '
      '2026-12-29 the head was left seated and locked with the arm free of it)',
      n5['ok'] is False and '1.125' in n5['why'] and ts3.changer.running is None and not ts3.changer.station_locked['dock']
      and ts3.changer.on_arm == 'drv' and ts3.changer.seated['dock'] is None and ts3.changer.mated is None and n5['done'] == []
      and n5['refused_after'] == ['at dock', 'station dock locked', 'coupling unlocked'] and ts3.move(POSE['away'], 1.0) == 'applied', n5)
# a torque that is not a limit above 0 (an independent review, 2026-12-30: -5 N m passed every "holds at least" test and the
# clamp max(-limit, min(limit, out)) became a full drive, the spindle at 4592 rad/s for 10 asked)
ts4, w4 = scene(4, on_arm='drv')                            # seed: selftest choice
go(ts4, 'dock')
NOT_LIMITS = (-5.0, 0.0, float('nan'), float('inf'), True)  # selftest choice: negative, zero, no number, no end, a bool
n7 = {}
for tq in NOT_LIMITS:
    try:
        r_ = ts4.work('dock', tq, 10.0, let_go=False)                         # 10 rad/s asked: selftest choice
        n7[repr(tq)] = r_.get('why') or 'TAKEN (spindle %s)' % r_.get('spindle')
    except ValueError as exc:                                                # the scene's own guard, the changer let it by
        n7[repr(tq)] = 'raised by the scene, the changer having let it by: %s' % exc
n7_free = ts4.free_run(NOT_LIMITS[0], 10.0)
n7_free = dict(n7_free, why=n7_free.get('why') or 'TAKEN (spindle %s)' % n7_free.get('spindle'))
su4 = []
ts4.run(ts4.arm.now() + 0.5, lambda s_: su4.append(abs(w4.su)))             # 0.5 s on: selftest choice
check('a torque at the bit that is not a limit above 0 is refused before anything is done: %s asked at the dock and %r in a '
      'free run off it, each answered "%s"; the spindle is never driven (at most %.3g N m over the next %.1f s, %.3g rad/s), nothing is running and the head is still on '
      'the arm with the dock empty'
      % (', '.join(n7), NOT_LIMITS[0], ' / '.join(sorted({v for v in n7.values()} | {n7_free['why']})), max(su4), len(su4) * DT, abs(w4.sw)),
      all(v.startswith('the torque at the bit is a limit above 0') for v in n7.values()) and n7_free['ok'] is False
      and n7_free['why'].startswith('the torque at the bit is a limit above 0') and max(su4) == 0.0 and w4.sw == 0.0
      and ts4.changer.running is None and ts4.changer.on_arm == 'drv' and ts4.changer.seated['dock'] is None and ts4.limit == 0.0,
      (n7, n7_free, max(su4), w4.sw, ts4.changer.running, ts4.changer.seated))

# ---- a free run on the arm
ts, w = scene(3, free=0.5, on_arm='drv', in_head=True)
ts.run(1.0)
kg_in = ts.carried_kg()
n6 = ts.free_run(0.5, 30.0)
dev = []
w.screw = True
fr = ts.free_run(0.3, 30.0)
ts.run(ts.arm.now() + 3.0, lambda s: dev.append(abs(w.q['b'])))
st = ts.spindle_now()
check('a spindle run on the arm with no dock, for a driver whose engine is in the head and fed through the coupling (the '
      'arm then carries %.2f kg, 0.25 more): allowed only up to the torque the arm and coupling were shown to hold (0.5 N m '
      'x 1.25 > 0.5: refused; 0.3: runs); the arm takes the torque, its joint moves %.4f rad at most and is back within '
      '%.1e rad once the screw has seated at %.2f N m' % (kg_in, max(dev), dev[-1], st['torque_nm']),
      abs(kg_in - 0.60) < 1e-12 and n6['ok'] is False and fr['ok'] and max(dev) > 1e-4 and dev[-1] < 1e-3 and st['taken_by'] == 'arm'
      and st['at_limit'] and w.taken == ['arm'], (n6, fr, st))
ts, w = scene(3, free=0.5, on_arm='drv')
fr2 = ts.free_run(0.3, 30.0)
check('the driver whose engine is fixed to the dock cannot run off the dock at all: nothing feeds it there',
      fr2['ok'] is False and 'nothing feeds' in fr2['why'] and ts.changer.running is None, fr2)

# ---- timing draws
def one(seed):
    ts, w = scene(seed, on_arm='drv')
    go(ts, 'dock')
    w.screw = True
    ts.work('dock', 0.6, 30.0, let_go=True)
    ts.run(ts.arm.now() + 2.0)
    return round(w.sa, 9), ts.spindle_now()['at_limit']


A, A2, Bv = one(5), one(5), one(6)
check('the spindle\'s loop is a timed loop like a joint\'s: a run replays exactly from its seed (the screw turned %.6f rad) '
      'and the screw seats under either seed. Its step delay (under half a millisecond in the kept profile) is shorter '
      'than this world\'s 1 ms step, so the draw does not show in the angle here: %s' % (A[0], 'the two seeds agree' if A[0] == Bv[0] else 'the two seeds differ'),
      A == A2 and A[1] and Bv[1] and abs(A[0] - Bv[0]) < 0.5, (A, Bv))

# ---- a task, measured
STEPS = [('move', 'rack_g', 1.0), ('put_down', 'rack_g'), ('move', 'rack_d', 1.0), ('take', 'rack_d'), ('move', 'dock', 1.0),
         ('work', 'dock', 0.6, 30.0, True), ('finish', 'dock'), ('move', 'away', 1.0)]
KW = dict(moving_rad_s=0.01, settle_s=2.0, settled_rad=0.002, work_timeout_s=5.0)


def task(dwell):
    ts, w = scene(7)
    ts.run(1.0)
    w.screw = True
    return TT.run(ts, STEPS, POSE, dwell, **KW), ts


T0, ts0 = task({})
T1, _ = task(dict(lock=0.2, unlock=0.2, seat=0.3))
ja = T0['joints']['a']
mv = [r for r in T0['steps'] if r['step'][0] == 'move']
wk_ = next(r for r in T0['steps'] if r['step'][0] == 'work')
check('a whole task measured (gripper down, driver up, to the dock, drive the screw with the arm let go, take the head '
      'back, move away): every step answered and every move settled; the task took %.2f s, a LOWER BOUND because the '
      'locks and the seating have no stated duration (%d such, named); joint a moved for %.2f s and held for %.2f s, peak '
      '%.2f rad/s, rms drive %.2f N m; the spindle ran %.2f s to a peak of %.1f rad/s and seated the screw'
      % (T0['time_s'], len(T0['not_stated']), ja['moving_s'], ja['holding_s'], ja['peak_speed_rad_s'], ja['rms_torque_nm'],
         T0['spindle']['running_s'], T0['spindle']['peak_speed_rad_s']),
      all((r['answer'] == 'applied') if r['step'][0] == 'move' else r['answer']['ok'] for r in T0['steps']) and all(r['settled'] for r in mv)
      and T0['lower_bound'] and any('lock' in m for m in T0['not_stated']) and wk_['seated'] and ts0.changer.on_arm == 'drv'
      and abs(ja['moving_s'] + ja['holding_s'] - T0['time_s']) < 1e-9
      and 0 < ja['longest_still']['seconds'] <= ja['holding_s'] + 1e-9 and ja['longest_still']['mean_abs_torque_nm'] <= ja['longest_still']['peak_torque_nm'] + 1e-12 and 3.0 < ja['moving_s'] < 6.0 and ja['peak_speed_rad_s'] > 0.3
      and 4.0 < ja['rms_torque_nm'] < 9.0 and abs(sum(r['seconds'] for r in T0['steps']) - T0['time_s']) < 1e-9
      and T0['spindle']['peak_torque_nm'] == 0.6, (T0['time_s'], T0['not_stated'], ja))
n_lock = 8                # put_down, take, work with the arm letting go, finish: a lock and an unlock each
check('with the dwells stated (lock 0.2 s, unlock 0.2 s, seat 0.3 s) nothing is left unstated, the time is no longer a '
      'lower bound, and the task is longer by exactly those holds, 8 x 0.2 + 2 x 0.3 = 2.2 s (%.2f s against %.2f s): the arm '
      'holds while a lock closes, and the spindle starts only after the dock has locked'
      % (T1['time_s'], T0['time_s']),
      not T1['lower_bound'] and T1['not_stated'] == [] and abs(T1['time_s'] - T0['time_s'] - (n_lock * 0.2 + 2 * 0.3)) < 0.02, (T1['time_s'], T0['time_s']))
fa = dict(operations=['guide', 'strip', 'cut'], cut=dict(feed_between_strip_and_cut_m=0.024))
f1 = TT.feed_steps(fa, 0.30, 0.05, dict(strip=0.5, cut=0.2))
f2 = TT.feed_steps(fa, 0.30, None, dict(cut=0.2))
check('one feed of a wire as timed steps: 0.30 m at 0.05 m/s is 6.0 s, strip 0.5 s, feed on 0.024 m (0.48 s), cut 0.2 s: '
      '7.18 s; with the feed drive\'s speed and the strip\'s time not stated the total is unknown and both are named',
      abs(f1['seconds'] - 7.18) < 1e-9 and [r['step'] for r in f1['steps']] == ['feed through the guide', 'strip', 'feed on to the cut place', 'cut']
      and f2['seconds'] is None and len(f2['not_stated']) == 2, (f1, f2))

# ---- a stack on the arm scene: the cutter of a wire feed changed
FACE2 = ([0.0, 0.0, 0.04], [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
GD = dict(HEADS[0], name='guide', mass_kg=0.08, com_m=[0, 0, 0.02], always_fitted=True, operation='guide', stack_face=FACE2, stacks_on=None)
CT = dict(HEADS[0], name='cut', mass_kg=0.07, com_m=[0, 0, 0.01], operation='cut', stacks_on='guide', stack_face=None)
CT2 = dict(CT, name='cut-b', mass_kg=0.11)
w = World()
loops = {j: TD.TimedLoop(KEPT, jdesign(j, j + '-f'), jdesign(j, j + '-c'), 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'),
                         10, i, next(x for x in SET['joints'] if x['name'] == j)['effort_nm']) for i, j in enumerate(sorted(PHYS))}
arm = AS.ArmScene(SET, loops, lambda: w.t, lambda j: w.q[j], lambda j, v: w.u.__setitem__(j, v), w.step)
chs = TH.Changer(CP, [GD, CT, CT2], STATIONS[:2], {'rack_d': 'cut-b'}, on_arm='guide', stacked=['cut'])
tss = TS.ToolScene(arm, chs, {}, {k: POSE[k] for k in ('rack_g', 'rack_d')}, 0.002, w.set_carried, {})
arm.enable(True)
kg0 = tss.carried_kg()
x1 = tss.top_off('rack_g')
go(tss, 'rack_g')
x2 = tss.top_off('rack_g')
kg1 = tss.carried_kg()
go(tss, 'rack_d')
x3 = tss.top_on('rack_d')
check('a stack on the arm scene: the arm carries guide and cutter, %.2f kg with the coupling halves; the cutter is left '
      'in a pocket only with the arm there, and the arm then carries %.2f kg; the other cutter is fitted on at its '
      'pocket and the arm carries %.2f kg, which the world is told (%.2f kg)' % (kg0, kg1, tss.carried_kg(), w.kg),
      abs(kg0 - 0.35) < 1e-12 and x1['ok'] is False and x2['ok'] and abs(kg1 - 0.23) < 1e-12 and x3['ok']
      and abs(tss.carried_kg() - 0.39) < 1e-12 and abs(w.kg - 0.39) < 1e-12 and chs.stack_now() == ['guide', 'cut-b'], (x1, x2, x3))

# ---- refusals at construction
def build(**k):
    w = World()
    loops = {j: TD.TimedLoop(KEPT, jdesign(j, j + '-f'), jdesign(j, j + '-c'), 'sp', 'y', 'drive', (PID_STEP, 'interpreted'),
                             (PID_STEP, 'compiled'), 10, i, next(x for x in SET['joints'] if x['name'] == j)['effort_nm'])
             for i, j in enumerate(sorted(PHYS))}
    arm = AS.ArmScene(SET, loops, lambda: w.t, lambda j: w.q[j], lambda j, v: None, w.step)
    a = dict(heads=HEADS, poses={'dock': POSE['dock']}, spindles={'drv': {}}, tol=0.002)
    a.update(k)
    return TS.ToolScene(arm, TH.Changer(CP, a['heads'], STATIONS, {'rack_g': 'grip', 'rack_d': 'drv'}), {}, a['poses'], a['tol'],
                        w.set_carried, a['spindles'])


check('refused before anything runs: a head whose mass is not stated (what the arm carries would be unknown), a head '
      'with an engine and no spindle loop, a station pose outside the arm\'s travel, no tolerance',
      'the mass of head grip' in bad(lambda: build(heads=[dict(HEADS[0], mass_kg=None), HEADS[1]]))
      and 'one spindle for every head' in bad(lambda: build(spindles={}))
      and 'outside the arm\'s travel' in bad(lambda: build(poses={'dock': dict(a=5.0, b=0.0)}))
      and 'pose_tol_rad' in bad(lambda: build(tol=0)))

# ---- the spindle's loop as the board runs it (rm-head-9), in the same scene and the same task
from controlspace.custom import control_vm_cases as VK  # noqa: E402
from robot_mounts.custom import tool_spindle_board as SB  # noqa: E402


def docked(board):
    ts_, w_ = scene(7, on_arm='drv', board=board)
    ts_.run(0.5)
    go(ts_, 'dock')
    w_.screw = True
    r_ = ts_.work('dock', 0.8, 20.0, True)
    ts_.run(ts_.arm.now() + 4.0)
    return r_, ts_, w_


BUILT = SB.build(HEADS[1], TS.spindle_design('spin', KP, KI, 60.0, 1.0, SP['period']), 'atmega328p', VK.PINS, VK.KNOBS, VK.CAPS,
                 dict(value_at_zero_code=-64.0, value_at_full_scale=64.0, source='selftest: -64 to +64 rad/s over the converter\'s range'),
                 dict(value_at_full_duty=1.0, source='selftest: full duty means 1 N m at the bit'), dict(VK.LINK, loop_name='spindle'), VK.BAUD_OP, VK.STORE)
brd = SB.BoardSpindle(BUILT)
brd.prepare()
rb, tsb, wb_ = docked(brd)
rf, tsf, wf_ = docked(None)
check('the driver\'s spindle run by ITS BOARD (the generated firmware\'s model: speed through the converter, torque through the '
      'PWM duty, commands as frames) does the docked task the idealised loop does: both seat the screw at the 0.8 N m asked of the bit, '
      '%.2f rad in on the board and %.2f rad with the idealised loop, the dock taking the torque and the arm none'
      % (wb_.sa, wf_.sa),
      rb['ok'] and rf['ok'] and abs(wb_.su - 0.8) < 1e-9 and abs(wf_.su - 0.8) < 1e-9 and abs(wb_.sa - wf_.sa) / max(wf_.sa, 1e-9) < 0.03
      and wb_.on_arm_nm == 0.0 and wb_.taken == ['dock'] and brd.report()['output'] >= 0.8, (rb, rf, wb_.sa, wf_.sa, wb_.su, wb_.taken))

# ---- rm-head-10: ONE board at the dock behind two heads' spindles (a driver and a nut runner, both with the engine at the station)
row(B.RoboticToolHead, name='nut', coupling_ref='cp', kind='other', mass_kg=0.25, com_json='[0, 0, 0.04]', tool_point_json='[0, 0, 0.1]',
    spindle_axis_json='[0, 0, 1]', engine_place='at-station', drive_unit_ref='', engine_at_json='[]', spindle_ratio=1.0,
    spindle_efficiency='not stated', electrical_json='{}', spindle_torque_nm='not stated', spindle_speed_rad_s='not stated', source='selftest')
row(B.RoboticToolStation, name='rack_n', kind='rack-pocket', cell_ref='', jig_ref='', coupling_ref='cp', lock_kind='detent',
    lock_holds_without_power='yes', hold_torque_nm='not stated', hold_axial_n='not stated', hold_moment_nm='not stated',
    senses_seated='yes', drive_unit_ref='', feeds_head='no', source='selftest')
NUT, RACK_N = TH.read_head(M, 'nut'), TH.read_station(M, 'rack_n')
POSE2 = dict(POSE, rack_n=dict(a=0.35, b=0.0))
DOCK = SB.build_dock('dock', TS.spindle_design('rest', KP, KI, 0.0, 0.1, SP['period']),
                     [dict(head=HEADS[1], design=TS.spindle_design('spin-drv', KP, KI, 60.0, 1.0, SP['period']), slot=0),
                      dict(head=NUT, design=TS.spindle_design('spin-nut', KP, KI, 20.0, 0.4, SP['period']), slot=1)],
                     'atmega328p', VK.PINS, VK.KNOBS, VK.CAPS,
                     dict(value_at_zero_code=-64.0, value_at_full_scale=64.0, source='selftest: -64 to +64 rad/s over the converter\'s range'),
                     dict(value_at_full_duty=1.0, source='selftest: full duty means 1 N m at the bit'), dict(VK.LINK, loop_name='dock'), VK.BAUD_OP, VK.STORE)


def dock_scene(seed):
    w = World()
    loops = {j: TD.TimedLoop(KEPT, jdesign(j, j + '-first'), jdesign(j, j + '-core'), 'sp', 'y', 'drive', (PID_STEP, 'interpreted'),
                             (PID_STEP, 'compiled'), 10, seed * 100 + i, next(x for x in SET['joints'] if x['name'] == j)['effort_nm'])
             for i, j in enumerate(sorted(PHYS))}
    arm = AS.ArmScene(SET, loops, lambda: w.t, lambda j: w.q[j], lambda j, v: w.u.__setitem__(j, v), w.step)
    db = SB.DockBoard(DOCK)
    db.prepare()
    ch = TH.Changer(CP, HEADS + [NUT], STATIONS + [RACK_N], dict(rack_g='grip', rack_n='nut'), on_arm='drv', free_run_torque_nm=None)
    sp = lambda h: dict(loop=db.loop_for(h), read=lambda: w.sw, drive=lambda v: setattr(w, 'su', v), reaction=w.reaction)
    ts = TS.ToolScene(arm, ch, {}, {k: v for k, v in POSE2.items() if k != 'away'}, 0.002, w.set_carried, dict(drv=sp('drv'), nut=sp('nut')))
    arm.enable(True)
    return ts, w, db


def go2(ts, name):
    r = ts.move(POSE2[name], 1.0)
    ts.run(ts.arm.now() + 2.0)
    return r


tsd, wd, dbd = dock_scene(11)
tsd.run(0.5)
go2(tsd, 'dock')
wd.screw = True
def first_drive(seconds):
    """Run on; -> how long after now the spindle is first driven."""
    t0, seen = tsd.arm.now(), []
    tsd.run(t0 + seconds, lambda s_: seen.append(s_.arm.now()) if wd.su != 0.0 and not seen else None)
    return seen[0] - t0 if seen else None


ra = tsd.work('dock', 0.8, 20.0, False)
lag_switch = first_drive(4.0)                     # the board had no head: the driver's program is switched to first
drv_was, drv_su, drv_sa = dbd.docked, wd.su, wd.sa
fa = tsd.finish('dock')
tsd.run(tsd.arm.now() + 0.2)                     # the 'off' reaches the board over its line while the arm is still there
off_after = dbd.report().get('enable')
steps = [go2(tsd, 'rack_d'), tsd.put_down('rack_d')['ok'], go2(tsd, 'rack_n'), tsd.take('rack_n')['ok'], go2(tsd, 'dock')]
wd.sa, wd.sw = 0.0, 0.0                          # the next fastener
t_sw = dbd.ticks
fast = tsd.work('dock', 0.8, 50.0, False)        # more speed than the nut runner's program allows
fast_docked, fast_running = dbd.docked, tsd.changer.running
stood = dbd.ticks - t_sw                         # how far ahead of the world the board's count stands: the switch
tsd.run(tsd.arm.now() + 2.0)
off_refused = dbd.report().get('enable')
fin = tsd.finish('dock')                         # the dock lets the head go again before the next try
tsd.run(tsd.arm.now() + 1.0)
rn = tsd.work('dock', 0.8, 15.0, False)
lag_on = first_drive(4.0)                         # the nut runner is already the board's head: only the 'on' and the speed go down
view, dview = tsd.spindles['nut']['loop'], tsd.spindles['drv']['loop']
check('ONE board at the dock behind two heads (rm-head-10), in the arm\'s tool scene: the driver works docked and seats its screw at the '
      '0.8 N m asked (%.2f rad in); it is stopped, put in its pocket and the nut runner taken and docked. Turning the nut runner on is what '
      'tells the board which head it has: the driver\'s program is left and the nut runner\'s run from its slot: %d board ticks at the line\'s speed, ON '
      'the world\'s clock (the board stands that long: the driver, switched to from no head in %d ticks, was first driven %.0f ms after it was turned on; '
      'the nut runner turned on again with no switch, %.0f ms). Asked 50 rad/s the board\'s loop refuses (outside that program\'s travel) and the scene stops the spindle and turns the loop off again; '
      'asked 15 it runs, and though the job allows 0.8 N m the bit gets %.3f: the nut runner\'s own limit of 0.4. The dock takes the '
      'torque each time and the arm none'
      % (drv_sa, view.board_ticks[0], dview.board_ticks[0], lag_switch * 1e3, lag_on * 1e3, abs(wd.su)),
      ra['ok'] and ra['spindle'] == 'applied' and drv_was == 'drv' and abs(drv_su - 0.8) < 1e-9 and fa['ok'] and off_after is False
      and steps == ['applied', True, 'applied', True, 'applied'] and 'refused by the spindle' in fast.get('spindle', '') and fast_docked == 'nut'
      and fast_running is None and off_refused is False and fin['ok'] and rn['ok'] and rn['spindle'] == 'applied' and dbd.docked == 'nut' and 0.38 <= abs(wd.su) <= 0.4 + 1e-9
      and wd.on_arm_nm == 0.0 and set(wd.taken) == {'dock'} and len(view.board_ticks) == 1 and stood == view.board_ticks[0] and 20 <= view.board_ticks[0] <= 200 and 0 < lag_on < 0.05
      and abs(lag_switch - lag_on - dview.board_ticks[0] * DT) <= 2 * DT
      and 'not the one docked' in tsd.spindles['drv']['loop'].command(setpoint=5.0),
      (ra, drv_was, drv_su, fa, off_after, steps, fast, fast_docked, fast_running, fin, rn, dbd.docked, wd.su, wd.taken, view.board_ticks, stood, lag_on, lag_switch, dview.board_ticks))

# ---- a SECOND jig-dock, the heads' spindles on the board of the first (an independent review, 2026-12-30: work at the
# second dock ran the first dock's board, whose motor turned with no head in it)
row(B.RoboticToolStation, name='dock2', kind='jig-dock', cell_ref='', jig_ref='jig2', coupling_ref='cp', lock_kind='vice',
    lock_holds_without_power='yes', hold_torque_nm='1.0', hold_axial_n='not stated', hold_moment_nm='not stated',
    senses_seated='yes', drive_unit_ref='unit-d2', feeds_head='no', source='selftest')
POSE3 = dict(POSE2, dock2=dict(a=1.5, b=-0.3))                 # selftest choice, inside the arm's travel
w8 = World()
loops8 = {j: TD.TimedLoop(KEPT, jdesign(j, j + '-first'), jdesign(j, j + '-core'), 'sp', 'y', 'drive', (PID_STEP, 'interpreted'),
                          (PID_STEP, 'compiled'), 10, 1200 + i, next(x for x in SET['joints'] if x['name'] == j)['effort_nm'])   # seeds: selftest choice
          for i, j in enumerate(sorted(PHYS))}
arm8 = AS.ArmScene(SET, loops8, lambda: w8.t, lambda j: w8.q[j], lambda j, v: w8.u.__setitem__(j, v), w8.step)
db8 = SB.DockBoard(DOCK)
db8.prepare()
ch8 = TH.Changer(CP, HEADS + [NUT], STATIONS + [RACK_N, TH.read_station(M, 'dock2')], dict(rack_g='grip', rack_n='nut'), on_arm='drv',
                 free_run_torque_nm=None)
sp8 = lambda h: dict(loop=db8.loop_for(h), read=lambda: w8.sw, drive=lambda v: setattr(w8, 'su', v), reaction=w8.reaction)
ts8 = TS.ToolScene(arm8, ch8, {}, {k: v for k, v in POSE3.items() if k != 'away'}, 0.002, w8.set_carried, dict(drv=sp8('drv'), nut=sp8('nut')))
arm8.enable(True)
ts8.run(0.5)
m8 = ts8.move(POSE3['dock2'], 1.0)
ts8.run(ts8.arm.now() + 2.0)
at8 = ts8.at('dock2')
w8.screw = True
r8 = ts8.work('dock2', 0.8, 20.0, False)                       # the docked task's 0.8 N m and 20 rad/s: selftest choice
r8 = dict(r8, why=r8.get('why') or 'TAKEN (spindle %s)' % r8.get('spindle'))
su8 = []
ts8.run(ts8.arm.now() + 1.0, lambda s_: su8.append(abs(w8.su)))   # 1 s on: selftest choice
check('with a SECOND jig-dock in the cell and the heads\' spindles on the board of the first, work at the second dock is refused '
      '("%s") with the arm %s: the first dock\'s board is not turned on (docked %s, enable %s, duty %d) and the '
      'spindle is never driven over the next %.1f s (at most %.3g N m); nothing of the sequence is done, the driver still on the '
      'arm and the second dock empty'
      % (r8['why'], 'at its pose' if at8 == '' else 'not there: ' + at8, db8.docked, (db8.report() or {}).get('enable'), db8.dev.app.duty, len(su8) * DT, max(su8)),
      m8 == 'applied' and at8 == '' and r8['ok'] is False and "board at dock 'dock', not at 'dock2'" in r8['why'] and r8['done'] == []
      and db8.docked is None and (db8.report() or {}).get('enable') is False and db8.dev.app.duty == 0 and max(su8) == 0.0
      and ch8.running is None and ch8.on_arm == 'drv' and ch8.seated['dock2'] is None and ch8.mated is None,
      (r8, at8, db8.docked, db8.report(), db8.dev.app.duty, max(su8), ch8.running, ch8.seated, ch8.mated))


# ---- review 6, finding 5: a move the guard stopped says so in the task's row
from robot_mounts.custom import tool_scene_cases as SC  # noqa: E402


def guarded_move(jam, pose='away'):
    """The made-up cell (tool_scene_cases), the following-error guard on (0.05 rad for 0.1 s on both joints: selftest
    choice), joint a jammed or not, and one task step: a 1 s move to `pose`. -> (the task's row, the arm's stopped)."""
    ts_, w_, _d = SC.cell(1)
    ts_.run(0.5)
    ts_.arm.guard({'a': 0.05, 'b': 0.05}, 0.1, None)
    if jam:
        w_.stuck['a'] = True
    T_ = TT.run(ts_, [('move', pose, 1.0)], dict(SC.POSE, far=dict(a=9.0, b=0.0)), {}, moving_rad_s=0.01, settle_s=0.5,
                settled_rad=0.002, work_timeout_s=1.0)
    return T_['steps'][0], ts_.arm.stopped


rj, sj = guarded_move(True)
rf, sf = guarded_move(False)
rr, sr = guarded_move(False, 'far')
check('a move the following-error guard STOPPED says so in the task\'s row: joint a jammed, the move is answered %r (what the '
      'arm said when asked) and its row carries stopped = "%s"; the same move with nothing jammed ran to its end, settled=%r, '
      'stopped=%r; a move refused when asked (out of travel, answered "%s") carries stopped=%r'
      % (rj['answer'], (rj.get('stopped') or '')[:72], rf['settled'], rf.get('stopped', 'absent'), rr['answer'][:40], rr.get('stopped', 'absent')),
      rj['answer'] == 'applied' and rj.get('stopped') == sj and sj and 'pushing against something' in rj['stopped'] and not rj['settled']
      and 'stopped' in rf and rf['stopped'] is None and rf['answer'] == 'applied' and rf['settled'] and sf == ''
      and 'stopped' in rr and rr['stopped'] is None and rr['answer'] != 'applied',
      (rj, rf, rr))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
