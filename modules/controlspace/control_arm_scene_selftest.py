"""Selftest of controlspace.custom.control_arm_scene (cs-16): an arm of timed loops held to a sample set. Pure Python:
the "world" is two joints, each a bare inertia with damping under a constant load (the MuJoCo version, on a real arm
model, is control_arm_scene_mujoco_selftest).

    PYTHONPATH=.:.. python3 -m controlspace.control_arm_scene_selftest
"""
import os
import sys

from controlspace.custom import control_arm_scene as AS
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM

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


KEPT = TM.load_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
PID_STEP = 'pid, 16 fraction bits'
DT, PERIOD, OMEGA = 0.001, 0.01, 12.0
# a made-up two-joint arm: inertia (N m s^2 / rad), damping (N m s / rad), the constant load on the joint (N m)
PHYS = dict(a=dict(J=0.4, b=1.0, load=-6.0), b=dict(J=0.05, b=0.5, load=1.5))
SET = dict(arm='two-joint (made up for this selftest)', payload_kg=0.0, torque_meaning='load torque about the joint axis; holding = minus this',
           joints=[dict(name='a', lower_rad=-1.0, upper_rad=2.0, effort_nm=20.0, velocity_rad_s=None),
                   dict(name='b', lower_rad=-0.5, upper_rad=0.5, effort_nm=5.0, velocity_rad_s=None)],
           poses=[[0.0, 0.0], [1.0, 0.25], [1.5, -0.4]], torques=[[-6.0, 1.5]] * 3)


def design(j, name, omega=OMEGA):
    sp = next(x for x in SET['joints'] if x['name'] == j)
    return AS.joint_design(name, lower_rad=sp['lower_rad'], upper_rad=sp['upper_rad'], effort=sp['effort_nm'], period_s=PERIOD,
                           **{k: v for k, v in AS.gains(PHYS[j]['J'], PHYS[j]['b'], omega).items() if k != 'form'})


class World:
    def __init__(self):
        self.t, self.k = 0.0, 0
        self.q, self.w, self.u = {j: 0.0 for j in PHYS}, {j: 0.0 for j in PHYS}, {j: 0.0 for j in PHYS}
        self.stuck = {}                 # joint -> True: it does not move (a jam)

    def step(self):
        for j, p in PHYS.items():
            if self.stuck.get(j):
                self.w[j] = 0.0
                continue
            self.w[j] += DT * (self.u[j] + p['load'] - p['b'] * self.w[j]) / p['J']
            self.q[j] += DT * self.w[j]
        self.k += 1
        self.t = self.k * DT


def scene(seed, sample_set=SET, full=None):
    w = World()
    loops = {j: TD.TimedLoop(KEPT, design(j, j + '-first'), design(j, j + '-core'), 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'),
                             10, seed * 100 + i, (full or {}).get(j, next(x for x in SET['joints'] if x['name'] == j)['effort_nm']))
             for i, j in enumerate(sorted(PHYS))}
    return AS.ArmScene(sample_set, loops, lambda: w.t, lambda j: w.q[j], lambda j, v: w.u.__setitem__(j, v), w.step), w


g, gd = AS.gains(0.4, 1.0, 12.0), AS.gains(0.004, 0.9, 12.0)
check('gains by formula for one joint with its poles at -omega. J = 0.4, b = 1.0, omega = 12: the inertia form, kd = 3 J omega '
      '- b = %.1f, kp = 3 J omega^2 = %.1f, ki = J omega^3 = %.1f. J = 0.004, b = 0.9 (a wrist: its own damping is more than '
      'the derivative would add): the damping form, no derivative, kp = 2 b omega = %.1f, ki = b omega^2 = %.1f. A joint\'s '
      'design carries its travel as the setpoint\'s limits and its effort as the output\'s. The period must suit the LIGHTEST '
      'configuration: a derivative gain of 15.9 on an inertia of 0.024 takes away 6.6 times the joint\'s speed in a 10 ms '
      'period (it grows) and 0.66 of it in a 1 ms period' % (g['kd'], g['kp'], g['ki'], gd['kp'], gd['ki']),
      g == dict(kp=3 * 0.4 * 144.0, ki=0.4 * 1728.0, kd=3 * 0.4 * 12.0 - 1.0, form='inertia')
      and gd == dict(kp=2 * 0.9 * 12.0, ki=0.9 * 144.0, kd=0.0, form='damping') and 'positive' in bad(lambda: AS.gains(0.0, 0.0, 1.0))
      and 'damping' in bad(lambda: AS.gains(1.0, None, 1.0))
      and abs(AS.derivative_ratio(15.9, 0.024, 0.01) - 6.625) < 1e-9 and abs(AS.derivative_ratio(15.9, 0.024, 0.001) - 0.6625) < 1e-9
      and 'smallest inertia' in bad(lambda: AS.derivative_ratio(1.0, 0.0, 0.01))
      and design('b', 'x')['specs']['sp']['params'] == dict(lo=-0.5, hi=0.5, unit='rad') and design('b', 'x')['specs']['pid']['params']['out_max'] == 5.0)

sc, w = scene(1)
sc.enable()
sc.run(1.5)
hold0 = (dict(w.q), sc.drives())
r_move = sc.move(dict(a=1.0, b=0.25), 1.5)
sc.run(4.5)
near = sc.nearest(sc.pose())
check('the arm holds where it is turned on (%.5f and %.5f rad after 1.5 s under loads of -6 and 1.5 N m), then MOVES to a pose '
      'over 1.5 s on a straight line in joint space and is there 1.5 s later (%.5f and %.5f rad, asked 1.0 and 0.25); its drives '
      'hold minus the load the sample set states at the nearest sample (%.3f and %.3f N m against %.1f and %.1f; sample %d, %.5f '
      'rad away)' % (hold0[0]['a'], hold0[0]['b'], w.q['a'], w.q['b'], sc.drives()['a'], sc.drives()['b'], -near['load']['a'], -near['load']['b'],
                     near['index'], near['distance_rad']),
      r_move == 'applied' and max(abs(v) for v in hold0[0].values()) < 2e-3 and abs(w.q['a'] - 1.0) < 2e-3 and abs(w.q['b'] - 0.25) < 2e-3
      and near['index'] == 1 and near['distance_rad'] < 2e-3 and all(abs(sc.drives()[j] + near['load'][j]) < 0.02 for j in 'ab') and sc.ramp is None,
      (hold0, w.q, sc.drives(), near))

before = dict(w.q), {j: sc.loops[j].setpoint for j in 'ab'}
refusals = [sc.command(dict(a=1.0, b=0.6)), sc.command(dict(a=1.0)), sc.command(dict(a=1.0, b=0.0, c=0.0)), sc.move(dict(a=2.5, b=0.0), 1.0)]
check('a pose is taken whole or not at all: b outside its travel (%r), a joint missing, a joint the arm does not have, a move '
      'to a pose outside the travel: each refused with the reason, and no setpoint changed'
      % refusals[0], all(r != 'applied' for r in refusals) and 'b 0.6 rad (travel -0.5 to 0.5)' in refusals[0] and 'missing: b' in refusals[1]
      and 'unknown: c' in refusals[2] and {j: sc.loops[j].setpoint for j in 'ab'} == before[1] and sc.ramp is None, refusals)

# a swap on one joint while the other moves
plan = sc.swap('a', design('a', 'a-second', 15.0), 'load', load_of='general')
sc.move(dict(a=1.0, b=-0.4), 1.0)
tr = []
sc.run(w.t + 3.0, lambda s_: tr.append((w.t, w.q['a'], w.q['b'], s_.loops['a'].source)))
swap_dev = max(abs(x[1] - 1.0) for x in tr)
check('a controller is swapped on joint a (%.1f ms from asked to running) WHILE joint b moves 0.65 rad: a stays within %.5f rad '
      'of its place through the swap (its load handed on, cs-15) and b arrives (%.5f rad, asked -0.4). The move went on because '
      'a\'s board went on taking setpoints (the same one each time)'
      % ((plan[3][0] - plan[0][0]) * 1e3, swap_dev, w.q['b']),
      swap_dev < 2e-3 and abs(w.q['b'] + 0.4) < 2e-3 and sc.loops['a'].design['name'] == 'a-second' and sc.stopped == ''
      and {x[3] for x in tr} == {TD.PROGRAM, TD.CORE}, (swap_dev, w.q, sc.stopped))

# a restart on one joint during a move stops the move
sc.move(dict(a=0.2, b=0.3), 2.0)
sc.run(w.t + 0.5)
up = sc.restart('b')
sc.run(w.t + 2.5)
check('a board that RESTARTS during a move stops the whole move: joint b\'s board restarted 0.5 s into a 2 s move; the move '
      'stopped (%r), joint a stayed where its setpoint then was (%.4f rad, on the way from 1.0 to 0.2) and did not go on alone; '
      'joint b, undriven for %.1f ms, came up holding on its core where it found itself (%.4f rad)'
      % (sc.stopped, w.q['a'], (up - (w.t - 2.5)) * 1e3, w.q['b']),
      "joint 'b' answered rejected-invalid" == sc.stopped and sc.ramp is None and 0.25 < w.q['a'] < 0.95 and abs(w.q['a'] - sc.loops['a'].setpoint) < 2e-3
      and sc.loops['b'].source == TD.CORE and abs(w.q['b'] - sc.loops['b'].setpoint) < 2e-3, (sc.stopped, w.q, sc.loops['a'].setpoint))


def task(seed):
    s_, w_ = scene(seed)
    s_.enable()
    s_.move(dict(a=1.5, b=-0.4), 1.5)
    s_.run(1.0)
    pl = s_.swap('b', design('b', 'b-second', 15.0), 'select')
    s_.run(5.0)
    return pl[3][0] - pl[0][0], dict(w_.q), s_.loops['b'].design['name']


runs = [task(s_) for s_ in range(20)]
check('twenty simulations of one task (move to a pose, swap joint b\'s controller in mid-move), each with its own draw of the '
      'timing: the swap took from %.1f to %.1f ms and every run ended at the pose (worst %.5f rad off) on the new controller; '
      'seed 3 again gives the same end to the last digit'
      % (min(r[0] for r in runs) * 1e3, max(r[0] for r in runs) * 1e3, max(max(abs(r[1]['a'] - 1.5), abs(r[1]['b'] + 0.4)) for r in runs)),
      len({round(r[0], 9) for r in runs}) >= 15 and all(abs(r[1]['a'] - 1.5) < 2e-3 and abs(r[1]['b'] + 0.4) < 2e-3 and r[2] == 'b-second' for r in runs)
      and task(3) == runs[3], [r[1] for r in runs[:3]])

NOEFF = dict(SET, joints=[dict(SET['joints'][0], effort_nm=None), SET['joints'][1]])
check('refused at the start: a loop that drives harder than the sample set allows its joint (%r), a sample set that states no '
      'effort for a joint, a joint without a loop'
      % bad(lambda: scene(1, full=dict(a=25.0)))[:60],
      'the sample set allows 20' in bad(lambda: scene(1, full=dict(a=25.0))) and 'states no effort' in bad(lambda: scene(1, sample_set=NOEFF))
      and 'one loop for every joint' in bad(lambda: AS.ArmScene(SET, {}, None, None, None, None)))

def moved(profile):
    sc_, w_ = scene(4)
    sc_.enable()
    sc_.run(1.0)
    sc_.move(dict(a=1.0, b=0.25), 2.0, profile)
    sp, first = [], None
    prev = sc_.loops['a'].setpoint
    def each(s_):
        nonlocal prev
        sp.append((s_.loops['a'].setpoint - prev) / DT)
        prev = s_.loops['a'].setpoint
    sc_.run(3.5, each)
    return max(sp), sp[1], abs(w_.q['a'] - 1.0), max(abs(u) for u in [sc_.loops['a'].output])


ln, sm = moved('line'), moved('smooth')
check('a move\'s profile: on a line at constant speed the setpoint moves at 0.5 rad/s from its first step; smooth (3 f^2 - 2 f^3) '
      'starts from rest (%.4f rad/s in its first step), peaks at 1.5 times the average (%.3f rad/s) and ends at the same pose; '
      'any other profile is refused' % (sm[1], sm[0]),
      abs(ln[0] - 0.5) < 1e-6 and ln[1] > 0.49 and sm[1] < 0.01 and abs(sm[0] - 0.75) < 1e-3 and sm[2] < 1e-3 and ln[2] < 1e-3
      and 'profile' in bad(lambda: scene(4)[0].move(dict(a=1.0, b=0.25), 2.0, 'jump')), (ln, sm))

sc_, w_ = scene(5)
sc_.enable()
sc_.run(1.0)
ROUTE = [dict(a=0.0, b=0.0), dict(a=0.5, b=0.0), dict(a=0.5, b=0.25), dict(a=1.0, b=0.25)]
seen = []
r_f = sc_.follow(ROUTE, 3.0)
sc_.run(2.0 - 1e-9, lambda s_: None)
mid = (sc_.loops['a'].setpoint, sc_.loops['b'].setpoint)
sc_.run(2.5 - 1e-9)
mid2 = (sc_.loops['a'].setpoint, sc_.loops['b'].setpoint)
sc_.run(6.0)
check('a list of poses is gone through in order, each pair in the same share of the time: three pairs in 3 s, so after 1 s '
      'the setpoints are at the second pose and half a second later half way to the third; the arm ends at the last pose '
      'with no move left. A path that does not start where the arm is commanded, or holds a pose outside the travel, is '
      'refused whole',
      r_f == 'applied' and abs(mid[0] - 0.5) < 2e-3 and abs(mid[1]) < 2e-3 and abs(mid2[0] - 0.5) < 1e-9 and abs(mid2[1] - 0.125) < 2e-3
      and abs(w_.q['a'] - 1.0) < 2e-3 and abs(w_.q['b'] - 0.25) < 2e-3 and sc_.ramp is None
      and 'starts' in sc_.follow(ROUTE, 3.0) and 'pose 1' in sc_.follow([dict(a=1.0, b=0.25), dict(a=9.0, b=0.0)], 1.0), (r_f, mid, mid2))

# joint speed limits: the same arm with joint a stated to turn at 1 rad/s at most, joint b stating none
LIM = dict(SET, joints=[dict(SET['joints'][0], velocity_rad_s=1.0), SET['joints'][1]])
sv, wv = scene(6, LIM)
sv.enable()
sv.run(1.0)
GO = dict(a=1.0, b=0.25)
ask, _why, _unk = sv.speeds([dict(a=0.0, b=0.0), GO], 1.2, 'smooth')
r_fast, r_line, r_smooth_fast = sv.move(GO, 0.8), sv.move(GO, 1.2), None
sv.run(sv.now() + 3.0)
r_back_smooth = sv.move(dict(a=0.0, b=0.0), 1.2, 'smooth')              # 1 rad in 1.2 s smooth peaks at 1.25 rad/s
least = (sv.least_seconds([GO, dict(a=0.0, b=0.0)], 'smooth')[0], sv.least_seconds([GO, dict(a=0.0, b=0.0)], 'line')[0])
r_back = sv.move(dict(a=0.0, b=0.0), least[0], 'smooth')
unk_after = list(sv.speed_not_stated)
sv.run(sv.now() + 4.0)
r_path = sv.follow([dict(a=0.0, b=0.0), dict(a=0.2, b=0.0), dict(a=1.0, b=0.0)], 1.2)     # the second pair is 0.8 rad in 0.6 s
check('a move is held to the speed each joint is STATED to turn at (joint a: 1 rad/s here; joint b states none). 1 rad in 0.8 s '
      'is refused ("%s"), in 1.2 s at constant speed it is taken; the same 1.2 s with the smooth profile peaks at %.2f rad/s and is '
      'refused, and the shortest smooth move the limit allows is %.1f s (%.1f s at constant speed), which is taken. A joint that '
      'turns with no stated limit is not held to one and is named (%s); if it is the only one that turns there is no shortest '
      'time to give. A path is refused by its fastest pair, not its average'
      % (r_fast[:57], ask['a'], least[0], least[1], ', '.join(unk_after)),
      'faster than' in r_fast and 'a 1.25 rad/s (limit 1)' in r_fast and r_line == 'applied' and abs(ask['a'] - 1.25) < 1e-9
      and 'faster than' in r_back_smooth and abs(least[0] - 1.5) < 1e-9 and abs(least[1] - 1.0) < 1e-9 and r_back == 'applied'
      and unk_after == ['b'] and sv.least_seconds([dict(a=0.0, b=0.0), dict(a=0.0, b=0.2)], 'line') == (None, ['b'])
      and sv.least_seconds([GO, dict(a=0.0, b=0.0)], 'line')[1] == ['b']
      and abs(wv.q['a']) < 5e-3 and 'faster than' in r_path and 'a 1.333' in r_path, (r_fast, r_line, r_back_smooth, least, r_back, unk_after, r_path, wv.q))

# ---- a joint that does not follow: the following-error guard
def jammed(guard, seed=21):
    s_, w_ = scene(seed)
    s_.enable(True)
    s_.run(0.5)
    if guard:
        s_.guard(dict(guard), 0.1, None)
    lag = {j: 0.0 for j in s_.joints}
    s_.move(dict(a=1.0, b=0.25), 2.0, 'smooth')
    s_.run(s_.now() + 3.0, lambda _s: [lag.__setitem__(j, max(lag[j], abs(_s.loops[j].setpoint - w_.q[j]))) for j in _s.joints])
    free_lag = dict(lag)
    s_.move(dict(a=0.0, b=0.0), 2.0, 'smooth')
    t0, pushed = s_.now(), [0.0]

    def each(_s):
        if w_.t >= t0 + 0.8:
            w_.stuck['a'] = True
        if abs(w_.u['a']) >= 20.0 * (1 - 1e-9):
            pushed[0] += DT
    s_.run(t0 + 4.0, each)
    return s_, w_, free_lag, pushed[0]


s0, w0, lag0, push0 = jammed(None)
s1, w1, lag1, push1 = jammed(dict(a=0.05, b=0.05))
s2, w2 = scene(22)
s2.enable(True)
s2.run(0.5)
s2.guard(dict(a=0.004), 0.1, None)                            # a limit tighter than the joint's ordinary lag in this move
s2.move(dict(a=1.0, b=0.25), 1.0, 'smooth')
s2.run(s2.now() + 3.0)
tr = s1.trips[0] if s1.trips else {}


def early(load_of, seed=23):
    """The jam LETS GO 0.7 s after it began: how far the joint falls before its loop has the load again."""
    s_, w_ = scene(seed)
    s_.enable(True)
    s_.run(0.5)
    s_.guard(dict(a=0.05, b=0.05), 0.1, load_of)
    s_.move(dict(a=1.0, b=0.25), 2.0, 'smooth')
    t0, seen = s_.now(), dict(at=None, fell=0.0, u=None)

    def each(_s):
        w_.stuck['a'] = t0 + 0.8 <= w_.t < t0 + 1.5
        if w_.t >= t0 + 1.5:
            if seen['at'] is None:
                seen['at'], seen['u'] = w_.q['a'], w_.u['a']
            seen['fell'] = max(seen['fell'], abs(w_.q['a'] - seen['at']))
    s_.run(t0 + 4.0, each)
    return s_, w_, seen


e0, we0, f0 = early(None)
e1, we1, f1 = early(lambda j, pose: -PHYS[j]['load'])       # the twin of this made-up arm: holding = minus the load torque
check('THE FOLLOWING-ERROR GUARD. In an ordinary move no joint is ever more than %.4f rad from its setpoint. Joint a JAMS 0.8 s into '
      'a move. With no guard the arm goes on asking: joint a ends %.2f rad from where it was told and its drive stood at its limit '
      '(20 N m) for %.2f s, the rest of the move and all the time after. With the guard (0.05 rad for 0.1 s, stated; %.0f times '
      'the ordinary lag) the move is ended %.3f s after the jam ("%s"), the push lasted %.3f s, the joint\'s setpoint is where '
      'the joint is and its drive is at %.1f N m; joint b holds where it had got to. A guard set tighter than the ordinary lag '
      'trips in a good move too, and then leaves the loop as it is (it was lagging, not pushing: %s), so the arm does not sag. '
      'A joint with no stated limit is named (%s). Refused: no time, a limit of 0, an unknown joint. THE JAM LETS GO 0.7 s '
      'after it began. The tripped loop had been started from rest, driving %.1f N m where %.1f holds the load: the joint '
      'falls %.3f rad before its loop has the load again. TOLD what the twin says the joint holds there (guard\'s load_of), '
      'the loop is started again carrying just that (%.1f N m, no push on the jam): it falls %.4f rad'
      % (max(lag1.values()), abs(s0.loops['a'].setpoint - w0.q['a']), push0, 0.05 / max(lag1.values()), tr.get('time_s', 0) - (0.5 + 3.0 + 0.8), s1.stopped[:60], push1, w1.u['a'],
         s2.trips[0]['pushing'] if s2.trips else None, ', '.join(s2.guard_not_stated),
         f0['u'], -PHYS['a']['load'], f0['fell'], f1['u'], f1['fell']),
      max(lag1.values()) < 0.01 and not s0.trips and push0 > 3.0 and abs(s0.loops['a'].setpoint - w0.q['a']) > 0.3
      and len(s1.trips) == 1 and tr['joint'] == 'a' and tr['during'] == 'a move' and tr['pushing'] and 'pushing against' in s1.stopped
      and push1 < 0.2 and 0.1 <= tr['time_s'] - 4.3 < 0.25 and abs(s1.loops['a'].setpoint - w1.q['a']) < 1e-9 and abs(w1.u['a']) < 1e-9 and s1.ramp is None
      and abs(w1.q['b'] - s1.loops['b'].setpoint) < 5e-3
      and s2.trips and not s2.trips[0]['pushing'] and abs(w2.q['a'] - s2.loops['a'].setpoint) < 5e-3 and s2.guard_not_stated == ['b']
      and 'for_s' in bad(lambda: s2.guard(dict(a=0.1), None, None)) and 'above 0' in bad(lambda: s2.guard(dict(a=0.0), 0.1, None))
      and 'no joint' in bad(lambda: s2.guard(dict(z=0.1), 0.1, None))
      and len(e0.trips) == 1 and abs(f0['u']) < 0.05 and len(e1.trips) == 1 and abs(f1['u'] + PHYS['a']['load']) < 0.05
      and e1.trips[0]['carried_nm'] == 6.0 and f1['fell'] < 0.1 * f0['fell'], (lag1, push0, push1, s1.trips, s1.stopped, w1.u, s2.trips[:1]))

# ---- a FAST move: the drive saturates while the joint turns, and that is no stall (review finding 6)
FAST_LIM, FAST_FOR = 0.3, 0.1                           # the guard for these moves, rad and s: selftest choices
FAST = (0.45, 0.40)                                     # move times (s) short enough to saturate joint a's drive: selftest choices
STICK = 0.98                                            # rad at which joint a jams near the end of a 1 s move: a selftest choice


def fast(seconds, stick, seed):
    """Joint a 0 -> 1.0 rad (and b to 0.25) at constant speed in `seconds`, guarded; watched until 1 s after the move's time
    (a selftest choice). stick: the angle from which joint a is jammed, or None. -> (the scene, how long a's drive stood at
    its limit in all, the farthest a was from its setpoint, when the move began, a's angle at the end)"""
    s_, w_ = scene(seed)
    s_.enable(True)
    s_.run(0.5)                             # the arm settles first (0.5 s: a selftest choice)
    s_.guard(dict(a=FAST_LIM, b=FAST_LIM), FAST_FOR, None)
    t0, sat, err = s_.now(), [0.0], [0.0]
    s_.move(dict(a=1.0, b=0.25), seconds, 'line')

    def each(_s):
        if stick is not None and w_.q['a'] >= stick:
            w_.stuck['a'] = True
        lp = _s.loops['a']
        sat[0] += DT if abs(lp.output) >= lp.drive_full * (1 - 1e-9) else 0.0
        err[0] = max(err[0], abs(lp.setpoint - w_.q['a']))
    s_.run(t0 + seconds + 1.0, each)
    return s_, sat[0], err[0], t0, w_.q['a']


F = [fast(sec, None, 31) for sec in FAST]               # seed 31: a selftest choice
FJ = fast(1.0, STICK, 31)                               # the 1 s move: a selftest choice
tj = FJ[0].trips[0] if FJ[0].trips else {}
check('a FAST move is not a stall: joint a turned 1 rad in %s s, its drive at its limit for %s s in all (more than the guard\'s %.1f s), '
      'never more than %s rad behind its setpoint (the guard allows %.1f): %s trips, and it arrived (%s rad). The stall trip still '
      'fires where it should: jammed at %.2f rad near the end of a 1 s move, the joint stands %.4f rad from its setpoint with its drive at '
      'its limit, and the guard trips %.3f s after the move began (%s; "%s")'
      % (' and '.join('%.2f' % s_ for s_ in FAST), ' and '.join('%.2f' % f[1] for f in F), FAST_FOR, ' and '.join('%.3f' % f[2] for f in F),
         FAST_LIM, ' and '.join(str(len(f[0].trips)) for f in F), ' and '.join('%.4f' % f[4] for f in F), STICK,
         abs(tj.get('error_rad', float('nan'))), tj.get('time_s', float('nan')) - FJ[3], tj.get('during'), tj.get('why', '')[:58]),
      # 'arrived': within 2e-3 rad, as the checks above (a selftest choice)
      all(f[1] > FAST_FOR and f[2] < FAST_LIM and f[0].trips == [] and f[0].stopped == '' and abs(f[4] - 1.0) < 2e-3 for f in F)
      and len(FJ[0].trips) == 1 and tj['joint'] == 'a' and tj['pushing'] and abs(tj['error_rad']) <= FAST_LIM and tj['during'] == 'standing'
      and tj['time_s'] - FJ[3] >= 1.0 and 'stood at its limit' in tj['why'],
      ([(f[1], f[2], f[0].trips, f[4]) for f in F], FJ[0].trips))


# ---- review 6, finding 3: a REFUSED move leaves the move under way as it is (its profile included)
def refused_mid_move(refuse):
    """Joint a states 1.2 rad/s; a 'line' move 0 -> 1 rad in 1 s is under way when a 'smooth' move is asked and refused.
    -> (answer to the refused ask, profile after it, largest setpoint step in one world step, fastest setpoint speed)."""
    LIM12 = dict(SET, joints=[dict(SET['joints'][0], velocity_rad_s=1.2), SET['joints'][1]])
    s_, w_ = scene(31, LIM12)
    s_.enable()
    s_.run(0.3)
    s_.move(dict(a=1.0, b=0.0), 1.0, 'line')
    sps = []
    for _ in range(250):
        s_.step()
        sps.append((s_.now(), s_.loops['a'].setpoint))
    answer = refuse(s_)
    prof = s_.profile
    for _ in range(900):
        s_.step()
        sps.append((s_.now(), s_.loops['a'].setpoint))
    steps = [(abs(b[1] - a[1]), abs(b[1] - a[1]) / (b[0] - a[0])) for a, b in zip(sps, sps[1:])]
    return answer, prof, max(x[0] for x in steps), max(x[1] for x in steps), sps[-1][1]


REF = [('out of travel', lambda s_: s_.move(dict(a=9.0, b=0.0), 1.0, 'smooth')),
       ('too fast', lambda s_: s_.move(dict(a=0.0, b=0.0), 0.05, 'smooth')),
       ('a bad time', lambda s_: bad(lambda: s_.move(dict(a=0.0, b=0.0), 0.0, 'smooth')))]
RR = [(n, refused_mid_move(f)) for n, f in REF]
check('a move that is REFUSED leaves the move under way as it was: during a constant-speed (line) move of joint a, 0 -> 1 rad in '
      '1 s (1 rad/s; it states 1.2), a smooth move refused for being %s is asked: the profile stays %s, the largest setpoint '
      'change in one 1 ms step is %s rad and the fastest setpoint speed %s rad/s, and the move ends at %s rad (the old fault: '
      'the profile became smooth and the setpoint jumped back 0.093 rad)'
      % (', '.join(n for n, _ in RR), '/'.join(r[1] for _, r in RR), '/'.join('%.4f' % r[2] for _, r in RR),
         '/'.join('%.3f' % r[3] for _, r in RR), '/'.join('%.6f' % r[4] for _, r in RR)),
      # 0.002 rad a step and 1.2 rad/s: the line's own 0.001 rad a step with room for rounding; the stated limit (selftest choices)
      all(r[0] and r[0] != 'applied' and r[1] == 'line' and r[2] < 0.002 and r[3] <= 1.2 and abs(r[4] - 1.0) < 1e-12 for _, r in RR),
      RR)


# ---- review 6, finding 4: a move to exactly a travel limit ends ON the limit
def scene_travel(seed, lo, hi):
    S = dict(SET, joints=[dict(SET['joints'][0], lower_rad=lo, upper_rad=hi), SET['joints'][1]])
    w = World()
    def dz(j, name):
        sp = next(x for x in S['joints'] if x['name'] == j)
        return AS.joint_design(name, lower_rad=sp['lower_rad'], upper_rad=sp['upper_rad'], effort=sp['effort_nm'], period_s=PERIOD,
                               **{k: v for k, v in AS.gains(PHYS[j]['J'], PHYS[j]['b'], OMEGA).items() if k != 'form'})
    loops = {j: TD.TimedLoop(KEPT, dz(j, j + '-first'), dz(j, j + '-core'), 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'),
                             10, seed * 100 + i, next(x for x in S['joints'] if x['name'] == j)['effort_nm'])
             for i, j in enumerate(sorted(PHYS))}
    return AS.ArmScene(S, loops, lambda: w.t, lambda j: w.q[j], lambda j, v: w.u.__setitem__(j, v), w.step), w


import random  # noqa: E402
LO4, HI4 = -2.0, 3.026180978687283          # selftest choice: the reviewer's upper limit, one that a + 1.0 * (b - a) rounds past
STARTS = [random.Random(6 + k).uniform(-1.9, 2.9) for k in range(24)]       # selftest choice: 24 starts, seeds 6 .. 29
past = lambda x, g: x + 1.0 * (g - x) > g if g == HI4 else x + 1.0 * (g - x) < g
KINDS = [('line move to the upper limit', HI4, lambda s_, x, g: s_.move(dict(a=g, b=0.0), 0.5, 'line')),
         ('smooth move to the lower limit', LO4, lambda s_, x, g: s_.move(dict(a=g, b=0.0), 0.5, 'smooth')),
         ('line path to the upper limit', HI4, lambda s_, x, g: s_.follow([dict(a=x, b=0.0), dict(a=g, b=0.0)], 0.5, 'line')),
         ('smooth path to the lower limit', LO4, lambda s_, x, g: s_.follow([dict(a=x, b=0.0), dict(a=g, b=0.0)], 0.5, 'smooth'))]
END4 = {}
for kname, goal, go in KINDS:
    rows = []
    for x in STARTS:
        s_, w_ = scene_travel(41, LO4, HI4)
        s_.enable()
        c0 = s_.command(dict(a=x, b=0.0))
        r_ = go(s_, x, goal)
        s_.run(s_.now() + 0.6)
        rows.append((past(x, goal), c0, r_, s_.ramp, s_.stopped, s_.loops['a'].setpoint == goal))
    END4[kname] = rows
s5, _w5 = scene(2)
s5.enable()
why5, cmd5 = s5.refusal(dict(a=2.0 + 5e-10, b=0.0)), s5.command(dict(a=2.0 + 5e-10, b=0.0))
check('a move to EXACTLY a travel limit ends on it (joint a\'s travel %g .. %r): from %d starts each, %s; of them %s start(s) '
      'where a + 1.0 * (b - a) rounds past the limit (the old fault: one step short, "rejected-invalid"); every one taken, run to '
      'its end with nothing stopped and the last setpoint exactly the limit. A pose 5e-10 rad past travel, inside refusal\'s 1e-9 '
      'allowance, is %s and its setpoint put on the limit (%r)'
      % (LO4, HI4, len(STARTS), ', '.join(END4), '/'.join(str(sum(r[0] for r in v)) for v in END4.values()), cmd5, s5.loops['a'].setpoint),
      all(sum(r[0] for r in v) >= 1 for v in END4.values())
      and all(r[1] == 'applied' and r[2] == 'applied' and r[3] is None and r[4] == '' and r[5] for v in END4.values() for r in v)
      and why5 == '' and cmd5 == 'applied' and s5.loops['a'].setpoint == 2.0,
      {k: [r for r in v if not (r[2] == 'applied' and r[3] is None and r[4] == '' and r[5])][:2] for k, v in END4.items()})

# ---- review 6, finding 6 (the arm's part): a move without end is refused
s6, _w6 = scene(7)
s6.enable()
inf6, nan6 = bad(lambda: s6.move(dict(a=1.0, b=0.0), float('inf'))), bad(lambda: s6.move(dict(a=1.0, b=0.0), float('nan')))
check('a move asked to take for ever is refused: seconds=inf raises ("%s"), as NaN does, and no move is left under way (ramp %r)'
      % (inf6, s6.ramp), 'without end' in inf6 and 'positive time' in nan6 and s6.ramp is None, (inf6, nan6, s6.ramp))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
