"""
@module robot_mounts.custom.tool_scene

A tool changer on an arm scene: controlspace's ArmScene (one timed loop per joint, held to the arm's sample set)
together with tool_heads.Changer (which head is where, and the only order things may happen in), and one more timed
loop per head that has an engine: the spindle's.

What it adds to the two:
  - a station is a POSE of the arm (station_pose, stated by the caller): a head is put down, taken or seated only
    with the arm there, within a stated tolerance, and not in the middle of a move;
  - the arm does not move away while a station and the coupling both hold a head;
  - what the arm carries follows the changer: after every change the world is told the masses that ride on the
    coupling's link (tool_heads.carried), so the joints' loops meet the step in load a head is;
  - the spindle's loop runs through the same timing as a joint's (controlspace TimedLoop), its drive is kept inside
    the torque asked for the job, and the world is told where its reaction goes: the arm, a station, or nowhere.

It moves nothing itself: the world (MuJoCo, or a selftest's few lines) does, through the functions it is given.
Not modelled: the approach into a seat (contact), the time a lock takes, a head's own inertia on the arm.
"""
import copy
import json
from types import SimpleNamespace

from controlspace.custom import control_sim as CS
from robot_mounts.custom import tool_heads as TH


def spindle_design(name, kp, ki, speed_rad_s, torque_nm, period_s):
    """A speed loop for one spindle as a no-code design: setpoint and measurement in rad/s, a PI, the output in N m at
    the bit inside +- torque_nm. Node names: sp, y, drive."""
    nodes = [('sp', 'setpoint', dict(lo=-speed_rad_s, hi=speed_rad_s, unit='rad/s'), []), ('y', 'measurement', dict(unit='rad/s'), []),
             ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
             ('pid', 'pid', dict(kp=kp, ki=ki, kd=0.0, out_min=-torque_nm, out_max=torque_nm), ['err']),
             ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])]
    rows = [SimpleNamespace(name=n, design_name=name, kind=k, params_json=json.dumps(p), inputs_json=json.dumps(i)) for n, k, p, i in nodes]
    return CS.design_specs(SimpleNamespace(objectTables={'ControlDesign': {name: SimpleNamespace(name=name, period_s=period_s)},
                                                         'ControlNode': {r.name: r for r in rows}}), name)


class ToolScene:
    def __init__(self, arm_scene, changer, units, station_pose, pose_tol_rad, set_carried, spindles):
        """arm_scene: controlspace ArmScene. changer: tool_heads.Changer.
        units: {drive unit name: {'mass_kg': ...}}, the figures of the drive units that ride in heads, given by hand.
        station_pose: {station name: {joint: rad}}, the arm's pose with the coupling's face at that station.
        pose_tol_rad: how close every joint must be to that pose for the arm to count as there.
        set_carried(loads): tells the world what now rides on the coupling's link (tool_heads.carried()['loads']).
        spindles: {head name: dict(loop=TimedLoop (or a board: tool_spindle_board), read=fn() -> rad/s, drive=fn(N m at the bit),
                                   reaction=fn(taken_by, N m))} for every head that has an engine; reaction's
                   taken_by is 'arm', a station's name, or None when the spindle is stopped."""
        self.arm, self.changer, self.units = arm_scene, changer, units
        if not pose_tol_rad > 0:
            raise ValueError('ToolScene: state pose_tol_rad (above 0)')
        self.tol = pose_tol_rad
        for s, p in station_pose.items():
            if s not in changer.stations:
                raise ValueError("station_pose: no station '%s'" % s)
            why = arm_scene.refusal(p)
            if why:
                raise ValueError("station '%s': %s" % (s, why))
        self.station_pose = station_pose
        engines = sorted(h for h, d in changer.heads.items() if d['engine_place'] != 'none')
        if sorted(spindles) != engines:
            raise ValueError('one spindle for every head that has an engine, and no other: %s' % ', '.join(sorted(set(spindles) ^ set(engines))))
        self.spindles = spindles
        self.loads = {}
        for h in [None] + sorted(changer.heads):
            head = changer.heads[h] if h else None
            c = TH.carried(changer.coupling, head, units.get(head['drive_unit']) if head and head['drive_unit'] else None)
            if c['unknown']:
                raise ValueError('what the arm carries with %s is not known: %s' % ("head '%s'" % h if h else 'no head', '; '.join(c['unknown'])))
            self.loads[h] = c
        self.set_carried = set_carried
        self.limit = 0.0                 # the torque of the job under way, N m at the bit
        self.worked_at = {}             # head with its engine at a station -> the dock it was first worked at
        self.unstopped = {}             # head -> what its board answered to a stop it did not take (asked again every step)
        self._tell()

    def _tell(self):
        self.riding = self.changer.rides_on_arm()
        stack = self.changer.stack_now() if self.riding else []
        if len(stack) > 1:                      # heads in series: the whole stack's masses, each from the face before it
            c = TH.carried_stack(self.changer.coupling, [self.changer.heads[h] for h in stack], self.units)
            if c['unknown']:
                raise ValueError('what the arm carries with %s is not known: %s' % (' + '.join(stack), '; '.join(c['unknown'])))
            self.now_carried = c
        else:
            self.now_carried = self.loads[self.riding]
        self.set_carried(self.now_carried['loads'])

    def _top(self, station, fn):
        why = self.at(station)
        if why:
            return dict(ok=False, why=why)
        r = fn(station)
        self._tell()
        return r

    def top_off(self, station):
        """Leave the outermost head of the stack in a station, with the arm there."""
        return self._top(station, self.changer.top_off)

    def top_on(self, station):
        """Fit the head waiting in a station onto the outermost head on the arm, with the arm there."""
        return self._top(station, self.changer.top_on)

    def carried_kg(self):
        return self.now_carried['total_kg']

    # ---- where the arm is
    def at(self, station):
        """'' when the arm is at this station's pose and at rest in its move, else why not."""
        if station not in self.station_pose:
            return "no pose is stated for station '%s'" % station
        if self.arm.ramp:
            return 'the arm is in a move'
        q, p = self.arm.pose(), self.station_pose[station]
        off = max(abs(q[j] - p[j]) for j in p)
        return '' if off <= self.tol else "the arm is %.4g rad from station '%s' (tolerance %g)" % (off, station, self.tol)

    def _may_leave(self, pose):
        """'' when the arm may go from where it is (to `pose` first), else why not. Leaving a station it is at is told to
        the changer."""
        c = self.changer
        if c.mated is not None:
            h = c.seated[c.mated]
            if h is not None and c.on_arm == h and (c.station_locked[c.mated] or c.running == h):
                return "station '%s' holds the head the arm is locked onto" % c.mated
            why = self.arm.refusal(pose)
            if why:
                return why
            r = c.leave()
            if not r['ok']:
                return r['why']
            self._tell()
        return ''

    def move(self, pose, seconds, profile='line'):
        """ArmScene.move, refused while a station and the coupling both hold a head."""
        return self._may_leave(pose) or self.arm.move(pose, seconds, profile)

    def follow(self, poses, seconds, profile='line'):
        """ArmScene.follow (a list of poses, as along a tool path), under the same rule."""
        return self._may_leave(poses[0]) or self.arm.follow(poses, seconds, profile)


    def _there(self, station, fn):
        why = self.at(station)
        if why:
            return dict(ok=False, why=why, done=[])
        was = self.changer.mated
        if was == station:                              # back at a station it never left in the changer's eyes
            self.changer.mated = None
        r = fn()
        if not r['ok'] and was == station:              # refused: nothing changed, so the arm is still held there (found by
            self.changer.mated = was                    # random plans, seed 1440: work asked twice left the arm free to leave)
        self._tell()
        return r

    # ---- the changer's sequences, each only with the arm at the station
    def put_down(self, station):
        return self._there(station, lambda: self.changer.put_down(station))

    def take(self, station):
        return self._there(station, lambda: self.changer.take(station))

    def work(self, dock, torque_nm, speed_rad_s, let_go):
        """Seat the head on the arm in the dock and run its spindle toward speed_rad_s with at most torque_nm at the
        bit. let_go: the arm lets go while it runs (it may then move away)."""
        head = self.changer.on_arm
        if head not in self.spindles:
            return dict(ok=False, why='no head with an engine is on the arm', done=[])
        if isinstance(torque_nm, bool) or not isinstance(torque_nm, (int, float)) or not 0 < torque_nm < float('inf'):
            return dict(ok=False, why='the torque at the bit is a limit above 0 (%r was given); the direction is the speed\'s sign' % (torque_nm,), done=[])
        # One spindle loop a head. A head whose engine is fixed to a station is turned by THAT station's motor, so its
        # loop belongs to one dock: the one its board states, the one its spindle entry states (`dock`), or, with
        # neither stated, the first dock it is worked at. Work at another dock would turn the motor of a dock the head
        # is not in.
        lp_ = self.spindles[head]['loop']
        on_board = getattr(getattr(lp_, 'board', None), 'b', {}).get('dock') or (getattr(lp_, 'b', None) or {}).get('dock')
        at = on_board or self.spindles[head].get('dock')
        fixed = self.changer.heads[head]['engine_place'] == 'at-station'
        if at is None and fixed:
            at = self.worked_at.get(head)
            said = "was first run at dock '%s' (which dock its engine is at is not stated)" % at
        else:
            said = ("is driven by the board at dock '%s'" if on_board else "is driven at dock '%s'") % at
        if at is not None and at != dock:
            return dict(ok=False, why="the spindle of head '%s' %s, not at '%s'" % (head, said, dock), done=[])
        r = self._there(dock, lambda: self.changer.work(dock, torque_nm, let_go))
        if r['ok'] and fixed:
            self.worked_at.setdefault(head, dock)
        if r['ok']:
            r = dict(r, spindle=self._start(head, torque_nm, speed_rad_s))
        return r

    def free_run(self, torque_nm, speed_rad_s):
        """Run the spindle of the head on the arm with no station: the arm takes the torque (the changer allows it
        only up to the torque it was told the arm and coupling hold)."""
        head = self.changer.on_arm
        r = self.changer.start(head, torque_nm) if head else dict(ok=False, why='no head is on the arm')
        if r['ok']:
            r = dict(r, spindle=self._start(head, torque_nm, speed_rad_s))
        return r

    def _start(self, head, torque_nm, speed_rad_s):
        lp = self.spindles[head]['loop']
        if not 0 < torque_nm < float('inf'):                # the changer refuses it before this; never a clamp turned inside out
            raise ValueError('the torque at the bit is a limit above 0')
        self.limit = float(torque_nm)
        a = lp.command(enable=True)
        b = lp.command(setpoint=speed_rad_s)
        if 'applied' != a or 'applied' != b:
            self.changer.stop()
            lp.command(enable=False)             # the loop is not left on with nothing asked of it
            self.limit = 0.0
            return 'refused by the spindle\'s loop (enable %s, setpoint %s): stopped' % (a, b)
        return 'applied'

    def _halt(self):
        head = self.changer.running
        r = self.changer.stop()
        if r['ok']:
            sp = self.spindles[head]
            took = sp['loop'].command(enable=False)
            if took != 'applied':                   # the stop did not arrive or was not taken: asked again every step, and said
                self.unstopped[head] = took
            sp['drive'](0.0)
            sp['reaction'](None, 0.0)
            self.limit = 0.0
        return r

    def stop(self):
        return self._halt()

    def finish(self, dock):
        """Stop the spindle; with the arm back at the dock take the head (if it had let go), release the dock."""
        why = self.at(dock)
        if why:
            return dict(ok=False, why=why, done=[])
        c = self.changer
        done = []
        if c.running is not None:
            done.append(self._halt()['did'])
        if c.mated is None:
            r = c.arrive(dock)
            if not r['ok']:
                return dict(ok=False, why=r['why'], done=done)
            done.append(r['did'])
        steps = ([(c.lock_coupling, ())] if c.on_arm is None else []) + [(c.unlock_station, (dock,)), (c.leave, ())]
        r = c._run(steps)
        self._tell()
        return dict(r, done=done + r['done'])

    def paper(self):
        """This scene as it stands now, on paper (see paper() below) -> (the paper scene, [what is not checked])."""
        return paper(self)

    def faults(self):
        """What the spindles' boards report as wrong now -> [sentence] (a loop that is not a board reports nothing)."""
        out = []
        for h in sorted(self.spindles):
            f = getattr(self.spindles[h]['loop'], 'fault', None)
            why = f() if f else ''
            if why and why not in out:
                out.append(why)
        for h, took in sorted(self.unstopped.items()):
            out.append("the spindle of head '%s' did not take its stop (%s): it is asked again every step" % (h, took))
        return out

    # ---- time
    def spindle_now(self):
        """The running spindle: dict(head, speed_rad_s, torque_nm, at_limit, taken_by), or None."""
        h = self.changer.running
        if h is None:
            return None
        return dict(head=h, speed_rad_s=self.spindles[h]['read'](), torque_nm=self._out, at_limit=abs(self._out) >= self.limit - 1e-12,
                    taken_by=self.changer.torque_taken_by())

    _out = 0.0

    def step(self):
        for h_ in list(self.unstopped):             # a stop that was not taken is asked again until it is
            took = self.spindles[h_]['loop'].command(enable=False)
            if took == 'applied':
                del self.unstopped[h_]
            else:
                self.unstopped[h_] = took
        h = self.changer.running
        if h is not None:
            sp = self.spindles[h]
            out = sp['loop'].advance(self.arm.now(), sp['read']())
            self._out = max(-self.limit, min(self.limit, out))
            sp['drive'](self._out)
            sp['reaction'](self.changer.torque_taken_by(), self._out)
        for k, sp in self.spindles.items():         # a board's time passes while its spindle is stopped: the 'off' still on its
            if k != h and hasattr(sp['loop'], 'idle'):      # line reaches it. The scene cut the drive at the stop; the board follows.
                sp['loop'].idle(self.arm.now(), sp['read']())
        self.arm.step()

    def run(self, until, each=None):
        while self.arm.now() < until - 1e-12:
            self.step()
            if each:
                each(self)


# ---------------------------------------------------------------- the same scene ON PAPER

def travel_of(loop):
    """The speeds a spindle's loop may be asked, (lo, hi) rad/s, read from what the loop is; None when it does not say."""
    board = getattr(loop, 'board', None)
    if board is not None and getattr(loop, 'head', None) in getattr(board, 'by_head', {}):       # a head's view of a dock board
        p = board.by_head[loop.head]
        return p['speed_lo_rad_s'], p['speed_hi_rad_s']
    b = getattr(loop, 'b', None)
    if isinstance(b, dict) and 'speed_lo_rad_s' in b:                                             # a head's own board
        return b['speed_lo_rad_s'], b['speed_hi_rad_s']
    if hasattr(loop, '_limits'):                                                                  # a TimedLoop
        return tuple(loop._limits())
    return None


class _PaperLoop:
    def __init__(self, travel, latched=''):
        self.travel, self.setpoint, self.output, self.on, self.latched = travel, 0.0, 0.0, False, latched

    def fault(self):
        return self.latched

    def command(self, setpoint=None, enable=None):
        if enable and self.latched:
            return 'refused: its board reports a fault now, which is not cleared by asking again (%s)' % self.latched
        if setpoint is not None and self.travel is not None:
            lo, hi = self.travel
            if (lo is not None and setpoint < lo) or (hi is not None and setpoint > hi):
                return 'setpoint %g is outside the travel %g to %g of the design it runs' % (setpoint, lo, hi)
        if enable is not None:
            self.on = bool(enable)
        return 'applied'

    def advance(self, t, measurement):
        return 0.0


class _PaperArm:
    """An ArmScene's rules with nothing behind them: a move that would be taken is done at once and its time counted."""

    def __init__(self, real):
        self.real, self.joints, self.spec, self.set = real, real.joints, real.spec, real.set
        self.q = {j: real.loops[j].setpoint for j in real.joints}
        self.loops = {j: SimpleNamespace(setpoint=self.q[j], output=0.0) for j in real.joints}
        self.t, self.ramp, self.stopped, self.speed_not_stated = real.now(), None, '', []
        self.trips, self.guard_not_stated = [], list(getattr(real, 'guard_not_stated', []))

    def now(self):
        return self.t

    def not_driven(self):
        return {}

    def pose(self):
        return dict(self.q)

    def refusal(self, pose):
        return self.real.refusal(pose)

    def _go(self, poses, seconds, profile):
        for i, p in enumerate(poses[1:]):
            why = self.real.refusal(p)
            if why:
                return why if len(poses) == 2 else 'pose %d: %s' % (i + 1, why)
        _ask, fast, unknown = self.real.speeds(poses, seconds, profile)
        if fast:
            return fast
        self.speed_not_stated = unknown
        self.q = dict(poses[-1])
        for j in self.joints:
            self.loops[j].setpoint = self.q[j]
        self.t += seconds
        return 'applied'

    def move(self, pose, seconds, profile='line'):
        if not seconds > 0:
            raise ValueError('move: a positive time')
        return self.real.refusal(pose) or self._go([dict(self.q), pose], seconds, profile)

    def follow(self, poses, seconds, profile='line'):
        off = max(abs(poses[0][j] - self.q[j]) for j in self.joints)
        if off > 1e-6:
            return 'the path starts %.4g rad from where the arm is commanded' % off
        return self._go(poses, seconds, profile)

    def step(self):
        self.t += 1e-3


def paper(ts):
    """`ts` as it stands now, ON PAPER: the same changer state (a copy), the same station poses and tolerances, the
    arm's travel and stated speeds, each spindle's travel, and nothing that moves. A sequence tried on it is refused
    where the real scene would refuse it for a reason that can be known beforehand (the wrong head, a station that is
    full, a dock that does not hold the torque, a pose outside the travel, a move faster than a joint may turn, a
    speed outside a spindle's travel, a spindle whose board reports a fault NOW). What only the world can say is NOT tried: whether the arm settles, whether a
    fastener seats, what a board answers.
    -> (the paper ToolScene, [what could not be read and so is not checked])"""
    unknown = []
    spindles = {}
    for h, sp in ts.spindles.items():
        tr = travel_of(sp['loop'])
        if tr is None:
            unknown.append("the travel of the spindle loop of head '%s'" % h)
        f = getattr(sp['loop'], 'fault', None)
        spindles[h] = dict(loop=_PaperLoop(tr, f() if f else ''), read=lambda: 0.0, drive=lambda v: None, reaction=lambda by, nm: None)
    arm = _PaperArm(ts.arm)
    if any(arm.q[j] is None for j in arm.joints):
        raise ValueError('paper: the arm has not been commanded yet (a joint\'s setpoint is not known)')
    pt = ToolScene(arm, copy.deepcopy(ts.changer), ts.units, ts.station_pose, ts.tol, lambda loads: None, spindles)
    pt.is_paper = True
    return pt, unknown
