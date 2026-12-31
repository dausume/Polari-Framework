"""
@module controlspace.custom.control_arm_scene

AN ARM IN A SIMPLIFIED SIMULATION, held to what the real arm can do (cs-16): one timed loop per joint
(control_timed.TimedLoop: plain controllers with the profiled board's delays, drawn again for every simulation) and one
sample set of the arm (materialsScience.arm_samples: its joints' travel and effort, the poses it reaches, the load at
each). The scene is what an orchestrator in training talks to:

  - command(pose)   a target for every joint, REFUSED AS A WHOLE if any angle is outside that joint's travel in the sample
                    set, if a joint is missing, or if a loop refuses its setpoint: an arm is not sent half way to a pose
  - move(pose, seconds)   the same target approached on a straight line in joint space over a stated time; if a joint
                    stops taking setpoints on the way (its board restarting), the whole move stops where it is
  - step()          every loop reads its joint and drives it, then the world takes one step
  - swap(joint, design, via) / restart(joint)   the board actions, with their profiled times
  - nearest(pose)   the sample nearest to a pose and the load the sample set states there (what the drives should be
                    holding, to compare with what they do hold)

The scene does not know the engine: the caller hands it four functions (the time, a joint's angle, a drive's command, one
step of the world), so the same scene runs on MuJoCo and on a selftest's own two lines of physics.

WHAT CONSTRAINS IT. Poses: the sample set's joint travel (its poses are samples, not a list of the only allowed ones; a
target between samples is allowed). Effort: each loop's drive_full must not exceed the sample set's effort for its joint.
Time: each loop's own timing profile. NOT constrained here: collisions between samples, speed (the sample sets carry
no speed limit yet: velocity_rad_s is null), the path between two poses.

@consumers controlspace selftests (control_arm_scene_selftest, control_arm_scene_mujoco_selftest)
"""
import json
from types import SimpleNamespace

from controlspace.custom import control_sim as CS


def gains(inertia, damping, omega):
    """PID gains by formula for one joint taken alone as an inertia J (N m s^2 / rad) with viscous damping b
    (N m s / rad; 0.0 for none), for closed-loop poles at -omega (rad/s). -> dict(kp, ki, kd, form).
      form 'inertia' (3 J omega >= b): J s^3 + (b + kd) s^2 + kp s + ki = J (s + omega)^3, so
          kd = 3 J omega - b, kp = 3 J omega^2, ki = J omega^3   (all three poles at -omega)
      form 'damping' (3 J omega < b: the joint's own damping already exceeds what the derivative would add): no
          derivative; taking the joint as its damping alone, b s^2 + kp s + ki = b (s + omega)^2, so
          kp = 2 b omega, ki = b omega^2   (two poles at -omega; the third, near -b / J, is left where it is, and
          the form is only as good as b / J is larger than omega)
    A starting point by formula, not a tuning: dry friction, the other joints' motion, the sampling and the board's
    delay are not in it. Gains made for an inertia J stay stable (in continuous time) on any smaller one, since
    (b + kd) kp > J' ki holds for every J' <= 9 J; so an arm is given the gains of its LARGEST inertia about the joint,
    and derivative_ratio says whether the period is short enough for its smallest."""
    if not inertia > 0 or not omega > 0 or damping is None or damping < 0:
        raise ValueError('gains: a positive inertia, a damping (0.0 for none) and a positive omega')
    if 3.0 * inertia * omega >= damping:
        return dict(kp=3.0 * inertia * omega ** 2, ki=inertia * omega ** 3, kd=3.0 * inertia * omega - damping, form='inertia')
    return dict(kp=2.0 * damping * omega, ki=damping * omega ** 2, kd=0.0, form='damping')


def derivative_ratio(kd, inertia_min, period_s):
    """kd T / J: how much of the joint's speed the derivative term takes away in ONE control period on the lightest
    configuration the joint meets (inertia_min). Taken alone the speed is multiplied by (1 - ratio) each period: up
    to 1 it dies away without changing sign, between 1 and 2 it rings, beyond 2 it grows. An arm whose inertia about a
    joint changes with its pose (a shoulder: stretched out or folded) needs gains for the largest inertia and a period
    short enough for the smallest. A necessary check on the period, not a proof of the loop."""
    if not inertia_min > 0 or not period_s > 0 or kd < 0:
        raise ValueError('derivative_ratio: kd >= 0, a positive smallest inertia and a positive period')
    return kd * period_s / inertia_min


def joint_design(name, kp, ki, kd, lower_rad, upper_rad, effort, period_s):
    """A position loop for one joint as a no-code design: setpoint (the joint's travel) and measurement in rad, a PID, the
    output in N m inside +- effort. Node names: sp, y, drive."""
    nodes = [('sp', 'setpoint', dict(lo=lower_rad, hi=upper_rad, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
             ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
             ('pid', 'pid', dict(kp=kp, ki=ki, kd=kd, out_min=-effort, out_max=effort), ['err']),
             ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])]
    rows = [SimpleNamespace(name=n, design_name=name, kind=k, params_json=json.dumps(p), inputs_json=json.dumps(i)) for n, k, p, i in nodes]
    return CS.design_specs(SimpleNamespace(objectTables={'ControlDesign': {name: SimpleNamespace(name=name, period_s=period_s)},
                                                         'ControlNode': {r.name: r for r in rows}}), name)


class ArmScene:
    def __init__(self, sample_set, loops, now, read, drive, step):
        """sample_set: an arm_samples set. loops: {joint name: TimedLoop}, one for EVERY joint of the sample set.
        now() -> the world's time (s); read(joint) -> its angle (rad); drive(joint, value) sets its drive;
        step() advances the world one step."""
        self.set = sample_set
        self.joints = [j['name'] for j in sample_set['joints']]
        self.spec = {j['name']: j for j in sample_set['joints']}
        if sorted(loops) != sorted(self.joints):
            raise ValueError('one loop for every joint of the sample set, and no other: %s' % ', '.join(sorted(set(loops) ^ set(self.joints))))
        for j in self.joints:
            eff = self.spec[j]['effort_nm']
            if eff is None:
                raise ValueError("joint '%s': the sample set states no effort for it" % j)
            if loops[j].drive_full > eff + 1e-12:
                raise ValueError("joint '%s': its loop drives up to %g, the sample set allows %g" % (j, loops[j].drive_full, eff))
        self.loops, self.now, self.read, self.drive, self._step = loops, now, read, drive, step
        self.ramp = None                    # (t0, t1, from pose, to pose) of a move under way
        self.scheduled = {}                 # joint -> dict(scheduler, region, log) (control_regions)
        self.stopped = ''                   # why the last move stopped before its end, or ''
        self.speed_not_stated = []          # the joints of the last move that turned with no stated speed limit
        self.follow_rad, self.follow_for_s, self.load_of = {}, None, None      # guard(): how far a joint may stand from its setpoint, and for how long
        self.fastest = {}               # joint -> the fastest it was SEEN to turn (rad/s), since whoever reads it last emptied it
        self.over_since, self.over_in_move, self.sp_seen, self.trips = {}, {}, {}, []           # joint -> since when it is beyond that (and whether that began in a move); every trip, kept
        self.full_since = {}                           # joint -> since when its drive stands at its limit
        self.guard_not_stated = list(self.joints)      # the joints with no stated following limit (all, until guard())

    # ---- a joint that does not follow
    def guard(self, follow_rad, for_s, load_of):
        """The FOLLOWING-ERROR GUARD, the classical one. follow_rad: {joint: the farthest it may be from its setpoint, rad};
        for_s: for how long before the arm acts (a joint lags its setpoint in every move; a jam is a lag that stays).
        Both are stated by the caller; a joint left out has no guard and is named in `guard_not_stated`.

        A joint beyond its limit for that long TRIPS: a move under way is ended (`stopped` says why, the other joints
        hold the setpoints they had reached), and the joint's setpoint is put where the joint IS. If its drive stood
        at its limit, the joint was being pushed against something: its loop is started again from rest, so the push
        is taken off (a jam then carries the joint; if it lets go, the loop takes the load up again as it would from
        any start). If it was not at its limit, its loop is left as it is: it was lagging, not pushing, and its
        integral part is what holds the load. Every trip is kept in `trips`.

        load_of: fn(joint, pose) -> the torque (N m) that holds the joint still there with what the arm carries, as
        the twin knows it, or None for a joint it cannot say; or None: no such knowledge is stated. With it the two
        cases need not be told apart by the drive's limit: a tripped joint's loop is ALWAYS started again from rest
        carrying that torque (as it carries the steady load over a change of controller), so what its integral part
        had gathered against a jam is taken off whether or not the drive had reached its limit, and the load is
        still held. Without it a jam caught before the drive saturates keeps the push it had gathered."""
        if for_s is None or not for_s > 0:
            raise ValueError('guard: state for_s (above 0)')
        for j, v in follow_rad.items():
            if j not in self.joints:
                raise ValueError("guard: no joint '%s'" % j)
            if v is None or not v > 0:
                raise ValueError("guard: joint '%s': state how far it may be from its setpoint (above 0)" % j)
        self.follow_rad, self.follow_for_s, self.over_since, self.load_of = dict(follow_rad), float(for_s), {}, load_of
        self.guard_not_stated = [j for j in self.joints if j not in self.follow_rad]

    def _restart_at(self, j, y, known, pushing):
        """The joint's setpoint is put where the joint is (y). With the twin's holding torque known, the loop is started
        again carrying it: ONE command, the one a board takes (cs-22: enable on with the load stated). Without it, a
        loop that was pushing is turned off and on (from rest), and one that was not is only given the setpoint."""
        lp, sp = self.loops[j], min(max(y, self.spec[j]['lower_rad']), self.spec[j]['upper_rad'])
        if known is not None:
            lp.command(setpoint=sp, enable=True, load=max(-lp.drive_full, min(lp.drive_full, float(known))))
            return
        if pushing:
            lp.command(enable=False)
        lp.command(setpoint=sp)
        if pushing:
            lp.command(enable=True)

    def unwind(self, after_move, off_rad):
        """Called after a halt. after_move: a move was just ended by it. off_rad: how far from its setpoint a standing
        joint may be and still count as held there by its loop (the caller's settled tolerance).
        A move that was ended holds where the arm IS: every joint's setpoint is put where the joint is (where it was
        last told lies further on, into whatever stopped it). A guarded joint whose holding torque the twin states
        (guard's load_of) is then started again there carrying just that, which takes off whatever it had gathered
        against the thing in its way.
        Standing, a joint is touched only when its loop is NOT holding it where it was told: its drive stands at its
        limit, or it stands further than off_rad from its setpoint (something holds it off, and the loop gathers a push
        against that). Such a joint is started again where it is, carrying what the twin says it holds; with no twin
        figure, a joint at its limit is started from rest (what it carried is not known) and one merely held off only
        has its setpoint put where it is.
        A standing joint AT its setpoint is left alone even if its drive differs from the twin's figure: the difference
        may be a load the twin does not know of, and the loop's integral part is all that holds it.
        -> the joints started again."""
        eased = []
        if self.ramp is not None:
            return eased
        for j in self.joints:
            lp = self.loops[j]
            if not lp.enable or lp.source == 'none' or lp.down_until is not None:
                continue
            known = None if self.load_of is None or j not in self.follow_rad else self.load_of(j, self.pose())
            pushing = abs(lp.output) >= lp.drive_full * (1 - 1e-9)
            off = abs(self.read(j) - lp.setpoint) > off_rad
            if pushing or ((after_move or off) and known is not None):
                self._restart_at(j, self.read(j), known, pushing)
                eased.append(j)
            elif after_move or off:
                lp.command(setpoint=min(max(self.read(j), self.spec[j]['lower_rad']), self.spec[j]['upper_rad']))
        return eased

    def _guard(self, t):
        for j, lim in self.follow_rad.items():
            lp = self.loops[j]
            if not lp.enable:
                self.over_since.pop(j, None)
                self.full_since.pop(j, None)
                continue
            y = self.read(j)
            e = lp.setpoint - y
            if j not in self.sp_seen or self.sp_seen[j][0] != lp.setpoint:
                self.sp_seen[j] = (lp.setpoint, t)                  # the setpoint, and when it last changed
            pushing = abs(lp.output) >= lp.drive_full * (1 - 1e-9)
            # a drive that stands at its limit while the joint does NOT move is pushing on something, however near its
            # setpoint the joint is held. (A drive at its limit in a fast move, the joint turning, is only a fast move:
            # the joint must have stayed within its allowed band of where it was when the drive reached its limit.)
            # It is asked only once the move's own time is over: within it the following error is the guard, and a
            # drive at its limit there is how a fast move begins.
            standing_push = pushing and self.ramp is None
            if standing_push:
                _t_full, y_full = self.full_since.setdefault(j, (t, y))
                if abs(y - y_full) > lim:
                    self.full_since[j] = (t, y)
            else:
                self.full_since.pop(j, None)
            stalled = standing_push and t - self.full_since[j][0] >= self.follow_for_s - 1e-12
            if abs(e) <= lim and not stalled:
                self.over_since.pop(j, None)
                continue
            if j not in self.over_since:
                # whether it fell behind a setpoint that was MOVING (in a move, or told elsewhere within the guard's time):
                # a trip may come just after the move's own time
                self.over_in_move[j] = self.ramp is not None or t - self.sp_seen[j][1] <= self.follow_for_s + 1e-12
            if not stalled and t - self.over_since.setdefault(j, t) < self.follow_for_s - 1e-12:
                continue
            self.full_since.pop(j, None)
            moving = self.ramp is not None
            why = ("joint '%s' stood %.4g rad from its setpoint for %g s (%g rad is allowed)%s" % (
                j, e, self.follow_for_s, lim, ', its drive at its limit: it was pushing against something' if pushing else '')
                   if abs(e) > lim else
                   "joint '%s': its drive stood at its limit for %g s, %.4g rad from its setpoint (inside the %g rad allowed): it is "
                   "pushing against something that holds it there" % (j, self.follow_for_s, e, lim))
            self.trips.append(dict(time_s=t, joint=j, error_rad=e, limit_rad=lim, during='a move' if moving else 'standing', pushing=pushing, why=why))
            if moving:
                self.ramp, self.stopped, self.route = None, why, None
            # The twin's figure is used for a joint that fell behind in a move, or that was pushing. A joint that leaves
            # its setpoint while it STANDS, its drive not at its limit, may be carrying something the twin does not
            # know of: giving it the twin's figure would drop that, trip again and walk the arm down (33 trips in 4 s
            # in a review's case), so its loop is left as it is, as with no twin.
            known = None if self.load_of is None or not (moving or pushing or self.over_in_move.pop(j, False)) else self.load_of(j, self.pose())
            self.trips[-1]['carried_nm'] = known
            self._restart_at(j, y, known, pushing)
            self.over_since.pop(j, None)

    # ---- targets
    def _inside(self, pose):
        """A pose that refusal() passed, each joint put on its travel limit where it stood within refusal's rounding
        allowance beyond it (the loops take no setpoint beyond their limits, by however little)."""
        return {j: max(self.spec[j]['lower_rad'], min(self.spec[j]['upper_rad'], pose[j])) for j in self.joints}

    def refusal(self, pose):
        """Why this pose is not taken, or ''."""
        missing = [j for j in self.joints if j not in pose]
        extra = [j for j in pose if j not in self.spec]
        if missing or extra:
            return 'a pose states every joint of the arm and no other (missing: %s; unknown: %s)' % (', '.join(missing) or '-', ', '.join(extra) or '-')
        out = ['%s %g rad (travel %g to %g)' % (j, pose[j], self.spec[j]['lower_rad'], self.spec[j]['upper_rad'])
               for j in self.joints if not self.spec[j]['lower_rad'] - 1e-9 <= pose[j] <= self.spec[j]['upper_rad'] + 1e-9]
        return 'outside the arm\'s travel: ' + '; '.join(out) if out else ''

    PEAK = dict(line=1.0, smooth=1.5)       # a profile's fastest speed over its average (smooth: 3 f^2 - 2 f^3)

    def speeds(self, poses, seconds, profile):
        """What a move through `poses` over `seconds` asks of each joint at its fastest (rad/s; every neighbour pair
        takes the same share of the time) -> ({joint: rad/s}, refusal or '', [joints that turn and state no limit]).
        This is the SETPOINT's fastest: a joint that lags it and then catches up turns faster for a moment (how much
        is the loop's doing and is stated nowhere yet; 'smooth' keeps it small, 'line' does not)."""
        n = len(poses) - 1
        ask = {j: max(abs(b[j] - a[j]) for a, b in zip(poses, poses[1:])) * n / seconds * self.PEAK[profile] for j in self.joints}
        over = ['%s %.4g rad/s (limit %g)' % (j, ask[j], self.spec[j]['velocity_rad_s']) for j in self.joints
                if self.spec[j].get('velocity_rad_s') is not None and ask[j] > self.spec[j]['velocity_rad_s'] * (1 + 1e-9)]
        unknown = [j for j in self.joints if self.spec[j].get('velocity_rad_s') is None and ask[j] > 0]
        return ask, ('faster than the arm\'s joints are stated to turn: ' + '; '.join(over)) if over else '', unknown

    def over_speed(self):
        """{joint: (the fastest it was seen to turn, its stated limit)} for every joint seen faster than its stated limit
        since `fastest` was last emptied. Seen from one step of the world to the next, so sensor noise shows too."""
        return {j: (v, self.spec[j]['velocity_rad_s']) for j, v in sorted(self.fastest.items())
                if self.spec[j].get('velocity_rad_s') is not None and v > self.spec[j]['velocity_rad_s'] * (1 + 1e-9)}

    def least_seconds(self, poses, profile):
        """The shortest time the STATED joint speeds allow for this move -> (seconds, [joints that turn and state no
        limit]). The time binds only the joints that state a limit: with any joint in the list it is a lower bound, and
        with every turning joint in the list it is None (not stated is not 'as fast as you like')."""
        n, worst, unknown, bound = len(poses) - 1, 0.0, [], False
        for j in self.joints:
            d = max(abs(b[j] - a[j]) for a, b in zip(poses, poses[1:]))
            if d > 0:
                v = self.spec[j].get('velocity_rad_s')
                if v is None:
                    unknown.append(j)
                else:
                    bound, worst = True, max(worst, d * n * self.PEAK[profile] / v)
        return (worst if bound or not unknown else None), unknown

    def _send(self, pose):
        back = {j: self.loops[j].setpoint for j in self.joints}
        for j in self.joints:
            r = self.loops[j].command(setpoint=pose[j])
            if r != 'applied':
                for k in self.joints:                   # an arm is not sent half way: the joints already told are told back
                    if k == j:
                        break
                    self.loops[k].command(setpoint=back[k])
                return "joint '%s' answered %s" % (j, r)
        return ''

    def command(self, pose):
        """A target for every joint, at once. -> 'applied' or the reason it was refused (nothing changed)."""
        why = self.refusal(pose) or self._send(self._inside(pose))
        if not why:
            self.ramp = None
        return why or 'applied'

    def move(self, pose, seconds, profile='line'):
        """The same target, approached on a straight line in joint space over `seconds` from the setpoints as they are.
        profile 'line': at constant speed (the setpoints start and stop moving at once, which asks the loops for a jump
        in speed at both ends). 'smooth': along the same line with the share done s = 3 f^2 - 2 f^3 of the time share f,
        so the speed starts and ends at zero and peaks at 1.5 times the average in the middle.
        Refused when it asks a joint to turn faster than the sample set states it may (velocity_rad_s); a joint that
        states no limit is not held to one and is named in `speed_not_stated`."""
        if profile not in ('line', 'smooth'):
            raise ValueError("move: profile 'line' or 'smooth'")
        if not 0 < seconds < float('inf'):
            raise ValueError('move: a positive time (and not without end)')
        why = self.refusal(pose)
        if why:
            return why
        start = {j: self.loops[j].setpoint for j in self.joints}
        if all(start[j] is not None for j in self.joints):
            _ask, fast, self.speed_not_stated = self.speeds([start, pose], seconds, profile)
            if fast:
                return fast
        t = self.now()
        self.route, self.profile = None, profile     # the profile only now: a refused move leaves the move under way as it is
        self.ramp, self.stopped = (t, t + seconds, {j: self.loops[j].setpoint for j in self.joints}, self._inside(pose)), ''
        return 'applied'

    def follow(self, poses, seconds, profile='line'):
        """Go through a list of poses in order over `seconds`, on straight lines between neighbours, each neighbour pair
        taking the same share of the time (poses equally spaced along a tool path give an even tool speed; `smooth`
        starts and ends the WHOLE path at rest). The first pose must be the setpoints as they are. Every pose is checked
        before anything moves."""
        if not seconds > 0 or len(poses) < 2:
            raise ValueError('follow: at least two poses and a positive time')
        if profile not in ('line', 'smooth'):
            raise ValueError("follow: profile 'line' or 'smooth'")
        for i, p in enumerate(poses):
            why = self.refusal(p)
            if why:
                return 'pose %d: %s' % (i, why)
        off = max(abs(poses[0][j] - self.loops[j].setpoint) for j in self.joints)
        if off > 1e-6:
            return 'the path starts %.4g rad from where the arm is commanded' % off
        _ask, fast, self.speed_not_stated = self.speeds(poses, seconds, profile)
        if fast:
            return fast
        t = self.now()
        self.profile, self.route = profile, [self._inside(p) for p in poses]
        self.ramp, self.stopped = (t, t + seconds, dict(poses[0]), dict(poses[-1])), ''
        return 'applied'

    def enable(self, on=True):
        return {j: self.loops[j].command(enable=on) for j in self.joints}

    # ---- board actions
    def swap(self, joint, design, via, load_of=None):
        return self.loops[joint].swap(self.now(), design, via, load_of)

    def restart(self, joint):
        return self.loops[joint].restart(self.now())

    def not_driven(self):
        """-> {joint: why} for every joint whose loop is NOT holding it now: its board restarted and is not up yet (it
        will be: 'coming up'), it came up with no controller, or its loop is off. {} when every joint is driven."""
        out = {}
        for j in self.joints:
            lp = self.loops[j]
            if lp.down_until is not None:
                out[j] = 'coming up: its board restarted and is up at %.4g s' % lp.down_until
            elif lp.source == 'none':
                out[j] = 'its board is up with no controller running'
            elif not lp.enable:
                out[j] = 'its loop is off'
        return out

    def schedule(self, joint, scheduler, via='select'):
        """Run this joint on a controller per region (control_regions.Scheduler): from now on, each step, the value is
        worked out from the pose the arm is COMMANDED to, and when it leaves the region whose controller is running
        the next region's is swapped in through the core. The joint's loop must be running the design of the region
        the commanded pose is in now. -> that region's name."""
        if joint not in self.loops:
            raise ValueError("schedule: no joint '%s'" % joint)
        v = scheduler.value_of({j: self.loops[j].setpoint for j in self.joints})
        r = scheduler.home(v)
        if r is None:
            raise ValueError("schedule: joint '%s' is at %g, outside every region" % (joint, v))
        if self.loops[joint].design is not scheduler.designs[r]:
            raise ValueError("schedule: joint '%s' is in region '%s' and does not run that region's design" % (joint, r))
        self.scheduled[joint] = dict(scheduler=scheduler, region=r, via=via, log=[(self.now(), r, v)], outside=0)
        return r

    def _reschedule(self, t):
        for j, s in self.scheduled.items():
            lp = self.loops[j]
            if lp.swapping or lp.down_until is not None or lp.source != 'program':
                continue                            # a swap under way finishes first; a board that is down has no region
            v = s['scheduler'].value_of({k: self.loops[k].setpoint for k in self.joints})
            want = s['scheduler'].pick(v, s['region'])
            if want is None:
                s['outside'] += 1                   # outside every region: the running controller stays, and it is counted
            elif want != s['region']:
                lp.swap(t, s['scheduler'].designs[want], s['via'])
                s['region'] = want
                s['log'].append((t, want, v))

    # ---- time
    def step(self):
        t = self.now()
        if self.ramp:
            t0, t1, a, b = self.ramp
            f = min(1.0, (t - t0) / (t1 - t0))
            g = f * f * (3.0 - 2.0 * f) if getattr(self, 'profile', 'line') == 'smooth' else f
            route = getattr(self, 'route', None)
            if route:                       # along the list of poses: which pair, and how far between the two
                x = g * (len(route) - 1)
                k = min(int(x), len(route) - 2)
                a, b, g = route[k], route[k + 1], x - k
            # at the end of a stretch the pose itself, not a + 1.0 * (b - a): that can round past b, and past a travel limit
            why = self._send(dict(b) if g >= 1.0 else {j: a[j] + g * (b[j] - a[j]) for j in self.joints})
            if why:                         # a joint that does not take its setpoint (restarting, off) stops the whole move
                self.ramp, self.stopped, self.route = None, why, None
            elif f >= 1.0:
                self.ramp, self.route = None, None
        if self.scheduled:
            self._reschedule(t)
        if self.follow_rad:
            self._guard(t)
        was = {j: self.read(j) for j in self.joints}
        for j in self.joints:
            self.drive(j, self.loops[j].advance(t, was[j]))
        self._step()
        dt = self.now() - t
        if dt > 0:                          # how fast each joint really turned (the speed check bounds the SETPOINT only)
            for j in self.joints:
                v = abs(self.read(j) - was[j]) / dt
                if v > self.fastest.get(j, 0.0):
                    self.fastest[j] = v

    def run(self, until, each=None):
        while self.now() < until - 1e-12:
            self.step()
            if each:
                each(self)

    # ---- what it is doing
    def pose(self):
        return {j: self.read(j) for j in self.joints}

    def drives(self):
        return {j: self.loops[j].output for j in self.joints}

    def nearest(self, pose):
        """The sample nearest to a pose (largest joint difference, rad) -> dict(index, distance_rad, pose, load) where load
        is the sample set's torque at that sample, per joint, in ITS meaning (see the set's torque_meaning)."""
        q = [pose[j] for j in self.joints]
        d, i = min((max(abs(a - b) for a, b in zip(q, p)), i) for i, p in enumerate(self.set['poses']))
        return dict(index=i, distance_rad=d, pose=dict(zip(self.joints, self.set['poses'][i])), load=dict(zip(self.joints, self.set['torques'][i])))
