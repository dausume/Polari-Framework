"""
@module assembly_orchestrator.custom.ao_tools

ao-6c: the symbolic orchestrator's plan CARRIED OUT ON A TOOL SCENE: an arm with swappable heads, stations and docks
(robot_mounts.custom.tool_scene.ToolScene; taken here by what it does, this module imports nothing of it).

  ToolStepper   a device agent for the tool step kinds of ao_plan (move_to, path, take, put_down, top_on, top_off,
                work, finish, wait): start(step), then poll() after every step of the world -> None while it runs,
                ('done', info) or ('stopped', kind, why). It decides nothing: a step is done when its stated end is
                reached and stopped, with the reason, when it is refused or its stated time runs out.
  run_plan      an ao_plan.Orchestrator carried out by one stepper a device: what is ready is started, a stop is told
                to the orchestrator and what it halts is halted, a step's stated further tries are made.
  screen        the same plan ON PAPER first (ToolScene's paper()): what can be known beforehand is refused before
                anything moves, and the plan's time is counted from its stated times.
  resume        the steps of a plan that are not done, to be screened and run again from where the scene stands.
  make_safe     the steps that bring a stopped scene back to a state it can stay in (a spindle stopped, a dock
                released, the head back on the arm).
  supervise     all of it: screened, run, made safe and resumed under a stated policy, every round kept.
  checkpoint_to, recover   where a plan stands, kept on disk at every step's start and end, and what an
                orchestrator that starts again does with it.
  record, tally a run as plain data to keep, and many runs counted by step: where plans stop and why.

A stop has a KIND, so that what follows it can be stated per kind and not guessed from its words:
  refused       the scene would not start it (its reason is the scene's)
  not-settled   the arm was not within the stated distance of its target after the stated time
  not-seated    the spindle did not stall at the torque asked within the stated time
  fault         the arm's own move ended early, or a spindle's board reports a fault (its reason)
  event         the divergence monitor says the twin is wrong (ao_composite event) and the stated response is stop
  timeout       the whole plan ran past the stated time
Only 'not-settled' is tried again (a step's `retry` further tries): the arm is told the same target once more.
Every other kind needs the scene looked at first, which is make_safe and resume.

Nothing has a default: the settle distance and time, the speed below which a spindle counts as stalled, the dwell of
every lock, are stated by whoever builds the stepper; a dwell left out is NOT STATED, takes no time, and is named.
"""

import json
import os

from assembly_orchestrator.custom import ao_composite as CO
from assembly_orchestrator.custom import ao_plan as PL

STOP_KINDS = ('refused', 'not-settled', 'not-seated', 'fault', 'event', 'timeout')
RETRIED = ('not-settled',)
DWELLS = dict(take=('lock', 'unlock'), put_down=('seat', 'lock', 'unlock'), finish=('lock', 'unlock'), top_on=('lock',), top_off=('unlock',))


class ToolStepper:
    def __init__(self, ts, dwell, settle_s, settled_rad, rest_s, stalled_rad_s):
        """ts: the tool scene (or its paper()). dwell: {'seat' | 'lock' | 'unlock': seconds}, a missing one is not
        stated. settle_s, settled_rad, rest_s: a move is done when every joint has STAYED within settled_rad of its
        target for rest_s (a joint that flies through its target is not there), and stopped ('not-settled') if that
        has not happened settle_s after the move's own time.
        stalled_rad_s: the spindle speed below which, at the torque asked, a fastener counts as seated."""
        for what, v in (('settle_s', settle_s), ('settled_rad', settled_rad), ('rest_s', rest_s), ('stalled_rad_s', stalled_rad_s)):
            if v is None or not v > 0:
                raise ValueError('ToolStepper: state %s (above 0)' % what)
        if not rest_s < settle_s:
            raise ValueError('ToolStepper: rest_s %g is not shorter than settle_s %g: no move could ever count as done' % (rest_s, settle_s))
        if settled_rad > ts.tol:
            raise ValueError('ToolStepper: settled_rad %g is wider than the scene\'s station tolerance %g: a move would count as done '
                             'where a station does not yet count the arm as there' % (settled_rad, ts.tol))
        self.ts, self.dwell, self.settle_s, self.settled_rad, self.rest_s, self.stalled = ts, dict(dwell), settle_s, settled_rad, rest_s, stalled_rad_s
        self.paper = bool(getattr(ts, 'is_paper', False))
        self.not_stated, self.gen, self.step, self.rows, self.no_speed_limit = [], None, None, [], set()

    # ---- one step
    def start(self, step):
        if self.gen is not None:
            raise ValueError("the device is on step '%s'" % self.step['name'])
        self.step, self.t0 = step, self.ts.arm.now()
        self.trips0 = len(getattr(self.ts.arm, 'trips', ()))         # the arm's following-error trips so far (ArmScene.guard)
        if hasattr(self.ts.arm, 'fastest'):
            self.ts.arm.fastest.clear()                               # the fastest each joint is seen to turn is kept by step
        self.gen = self._run(step)

    def poll(self):
        """-> None (running), ('done', info) or ('stopped', kind, why)."""
        if self.gen is None:
            raise ValueError('no step is under way')
        try:
            next(self.gen)
            # a spindle board's fault ends the step that runs the spindle; a move, or the release that makes the scene safe,
            # does not need the spindle and goes on
            wrong = [] if self.paper or self.step['kind'] != 'work' or not hasattr(self.ts, 'faults') else self.ts.faults()
            # a joint that tripped its following-error guard during this step, moving or standing, ends the step whatever it is
            wrong = [t['why'] for t in getattr(self.ts.arm, 'trips', ())[self.trips0:]] + wrong
            # a joint that is not driven (its board restarted, or its loop is off) holds nothing: whatever the step is, it ends
            wrong = ["joint '%s' is not driven (%s)" % (j, w) for j, w in sorted(self.ts.arm.not_driven().items())] + wrong
            if not wrong:
                return None
            self.gen.close()
            r = ('stopped', 'fault', '; '.join(wrong))          # a board's own fault report ends the step at once
        except StopIteration as end:
            r = end.value
        self.rows.append(dict(step=self.step['name'], kind=self.step['kind'], start_s=self.t0, seconds=self.ts.arm.now() - self.t0,
                              result=r[0], why='' if r[0] == 'done' else '%s: %s' % (r[1], r[2])))
        # a joint SEEN to turn faster than it is stated to (the paper's check bounds the setpoint; a joint catching up
        # with it turns faster): said in the step's row, by joint, with both figures. It does not stop the step.
        over = self.ts.arm.over_speed() if hasattr(self.ts.arm, 'over_speed') else {}
        if over:
            self.rows[-1]['over_speed'] = {j: dict(seen_rad_s=v, limit_rad_s=lim) for j, (v, lim) in over.items()}
        self.gen = None
        return r

    def halt(self):
        """The device brought to rest where it is: a running spindle stopped, a move ended (the arm holds its last
        setpoints). The step under way is given up. -> what was done."""
        did = []
        if self.ts.changer.running is not None:
            self.ts.stop()
            did.append('spindle stopped')
        arm, was_moving = self.ts.arm, bool(self.ts.arm.ramp)
        if arm.ramp:
            arm.ramp = None
            if hasattr(arm, 'route'):
                arm.route = None
            did.append('move ended; the arm holds where it is')
        # a move that was ended holds where the arm IS, not where it was last told (which is further on, into whatever
        # stopped it); a joint whose drive stands at its limit is pushing, and the push is taken off (ArmScene.unwind)
        eased = arm.unwind(was_moving, self.settled_rad) if hasattr(arm, 'unwind') else []
        if eased:
            did.append('push taken off %s' % ', '.join(eased))
        if self.gen is not None:
            self.rows.append(dict(step=self.step['name'], kind=self.step['kind'], start_s=self.t0, seconds=arm.now() - self.t0,
                                  result='halted', why=''))
            self.gen = None
        return did

    def _wait(self, seconds):
        if self.paper:
            self.ts.arm.t += seconds
            return
        end = self.ts.arm.now() + seconds
        while self.ts.arm.now() < end - 1e-12:
            yield

    def _dwell(self, kind):
        for k in DWELLS[kind]:
            if self.dwell.get(k) is None:
                self.not_stated.append('%s: how long a %s takes' % (kind, k))
            else:
                yield from self._wait(self.dwell[k])

    def _run(self, step):
        ts, arm, k, g = self.ts, self.ts.arm, step['kind'], step['goal']
        if k in ('move_to', 'path'):
            target = g['pose'] if k == 'move_to' else g['poses'][-1]
            r = ts.move(target, g['seconds'], g['profile']) if k == 'move_to' else ts.follow(g['poses'], g['seconds'], g['profile'])
            if r != 'applied':
                return ('stopped', 'refused', r)
            self.no_speed_limit |= set(arm.speed_not_stated)
            if self.paper:
                return ('done', dict(speed_not_stated=list(arm.speed_not_stated)))
            end = arm.now() + g['seconds']
            while arm.now() < end - 1e-12:
                yield
                if arm.stopped:
                    return ('stopped', 'fault', arm.stopped)
            end, off, there = arm.now() + self.settle_s, None, None
            while True:
                q = arm.pose()
                off = max(abs(q[j] - target[j]) for j in arm.joints)
                there = (there if there is not None else arm.now()) if off <= self.settled_rad and not arm.ramp else None
                if there is not None and arm.now() - there >= self.rest_s - 1e-12:
                    return ('done', dict(off_rad=off, speed_not_stated=list(arm.speed_not_stated)))
                if arm.now() >= end - 1e-12:
                    return ('stopped', 'not-settled', '%.4g rad from its target %g s after the move\'s time (within %g rad asked)'
                            % (off, self.settle_s, self.settled_rad))
                yield
        if k in DWELLS or k == 'work':
            # the arm must be AT the station. It may still be coming to rest (what it carries changes when a dock locks
            # or lets go), so it is given the stated settle time to be there before the scene is asked
            end = arm.now() + self.settle_s
            while not self.paper and ts.at(g['station']) and arm.now() < end - 1e-12:
                yield
            why = '' if self.paper else ts.at(g['station'])
            if why:
                return ('stopped', 'not-settled', '%s, %g s after the step was due' % (why, self.settle_s))
        if k in DWELLS:
            r = getattr(ts, k)(g['station'])
            if not r['ok']:
                return ('stopped', 'refused', r['why'])
            yield from self._dwell(k)
            return ('done', dict(did=r.get('done', [])))
        if k == 'work':
            r = ts.work(g['station'], g['torque_nm'], g['speed_rad_s'], g['let_go'])
            if not r['ok'] or r.get('spindle') != 'applied':
                why = r['why'] if not r['ok'] else r.get('spindle')
                # a start a board refuses because it has a fault is that fault, not a plan that asks the wrong thing
                wrong = ts.faults() if hasattr(ts, 'faults') else []
                return ('stopped', 'fault', '%s (the start was refused: %s)' % ('; '.join(wrong), why)) if wrong else ('stopped', 'refused', why)
            how, seconds = next(iter(g['until'].items()))
            if how == 'for_s':
                yield from self._wait(seconds)
                return ('done', dict(ran_s=seconds))
            if self.paper:
                self.not_stated.append("work at '%s': how long the fastener takes to seat (at most %g s is allowed)" % (g['station'], seconds))
                return ('done', {})
            end = arm.now() + seconds
            while arm.now() < end - 1e-12:
                yield
                sp = ts.spindle_now()
                if sp and sp['at_limit'] and abs(sp['speed_rad_s']) < self.stalled:
                    return ('done', dict(seated_after_s=arm.now() - (end - seconds), torque_nm=sp['torque_nm']))
            sp = ts.spindle_now() or {}
            return ('stopped', 'not-seated', 'after %g s the spindle turns at %.4g rad/s with %.4g N m of the %g asked'
                    % (seconds, sp.get('speed_rad_s', float('nan')), sp.get('torque_nm', float('nan')), g['torque_nm']))
        if k == 'wait':
            yield from self._wait(g['seconds'])
            return ('done', {})
        return ('stopped', 'refused', "a tool scene does not carry out a '%s' step" % k)


def run_plan(orch, steppers, advance, now, max_s, on_done=None, events=None, on_event=None, whose=None, keep=None, fence=None):
    """Carry `orch` (ao_plan.Orchestrator) out. steppers: {device: ToolStepper}; advance(): one step of the world
    (None on paper: nothing waits there); now(): the world's time; max_s: the time after which whatever still runs is
    stopped ('timeout'). on_done(step): called when a step is done.
    events(): the events (ao_composite.event) that arrived since it was last asked; on_event: {event kind: 'stop' or
    'pass'} for EVERY kind of ao_composite.EVENT_KINDS (which events stop a device is found by experiment, so it is
    a table the caller states); whose(event) -> the device it concerns, or None for every device. An event answered
    with stop ends that device's step as 'event' and bars the device: a step started on it afterwards is stopped at
    once with the same reason (the twin is not to be trusted there until somebody has looked).
    fence(): called before ANYTHING is sent to a device (a start, a retry, a halt); it raises when this orchestrator may
    send nothing more (ao_job: another has taken the job over), and nothing is then sent.
    keep(snapshot): called whenever a step starts, is done or stops, with where the plan stands as plain data (see
    checkpoint_to): a step is written as running BEFORE its device is told, and as done only after it is, so that
    an orchestrator that dies leaves behind at worst a step marked running that had not begun.
    -> dict(outcome (the orchestrator's), time_s, tries {step: how many times it was started}, halted_did {device:
            what halting did}, steps [each stepper's rows, in time order], not_stated [..])"""
    if max_s is None or not max_s > 0:
        raise ValueError('run_plan: state max_s (above 0)')
    for s in orch.steps:
        if s['device'] not in steppers:
            raise ValueError("step '%s' is on device '%s', which has no stepper" % (s['name'], s['device']))
    if events is not None:
        missing = sorted(set(CO.EVENT_KINDS) - set(on_event or {}))
        if missing or any(v not in ('stop', 'pass') for v in on_event.values()):
            raise ValueError("run_plan: on_event states 'stop' or 'pass' for every event kind (missing: %s)" % (', '.join(missing) or '-'))
    t0, on, tries, halted, barred, seen = now(), {}, {}, {}, {}, []

    def kept():
        if keep is not None:
            o = orch.outcome()
            keep(dict(time_s=now(), done=o['done'], running=o['running'], stopped=o['stopped'], held=o['held'], tries=dict(tries)))

    def fenced():
        if fence is not None:
            fence()

    def stop(dev, name, kind, why):
        fenced()
        did = steppers[dev].halt()
        if did:
            halted[dev] = did
        on.pop(dev, None)
        for h in orch.stopped(name, '%s: %s' % (kind, why)):
            did = steppers[h['device']].halt()
            if did:
                halted[h['device']] = did
            on.pop(h['device'], None)
        kept()

    while True:
        for ev in (events() if events is not None else ()):
            resp = on_event[ev['kind']]
            seen.append(dict(ev, response=resp))
            if resp == 'stop':
                dev = whose(ev) if whose else None
                for d in ([dev] if dev is not None else sorted(steppers)):
                    barred[d] = "%s on '%s': %s" % (ev['kind'], ev['subject'], ev['evidence'])
                    if d in on:
                        stop(d, on[d]['name'], 'event', barred[d])
        for s in orch.ready():
            if orch.state[s['name']] != 'waiting':              # a step refused a moment ago, in this same pass, has blocked it
                continue
            tries[s['name']] = 1
            no = 'event: ' + barred[s['device']] if s['device'] in barred else ''
            if not no and orch.wrong(s['name']):                # the plan's own mistake: refused before the device is told
                no = 'refused: ' + orch.wrong(s['name'])
            if no:
                fenced()
                for h in orch.refused(s['name'], no):           # refused before it starts: it takes no shared place
                    did = steppers[h['device']].halt()
                    if did:
                        halted[h['device']] = did
                    on.pop(h['device'], None)
                kept()
                continue
            orch.started(s['name'])
            kept()
            fenced()
            steppers[s['device']].start(s)
            on[s['device']] = s
        running = False
        for dev, s in list(on.items()):
            if dev not in on:                   # halted a moment ago, with another device's stop
                continue
            r = steppers[dev].poll()
            if r is None:
                running = True
            elif r[0] == 'done':
                orch.finished(s['name'])
                del on[dev]
                kept()
                if on_done:
                    on_done(s)
            elif r[1] in RETRIED and tries[s['name']] <= s['retry']:
                tries[s['name']] += 1
                orch.log.append((s['name'], 'tried again', '%s: %s' % (r[1], r[2])))
                fenced()
                steppers[dev].start(s)
                running = True
            else:
                stop(dev, s['name'], r[1], r[2])
        if not running:
            if not orch.ready():
                break
            continue
        if now() - t0 > max_s:
            for dev, s in list(on.items()):
                if dev in on:
                    stop(dev, s['name'], 'timeout', 'the plan ran past %g s' % max_s)
            break
        if advance is None:
            raise ValueError('run_plan: a step is waiting on the world and no advance() was given')
        advance()
    rows = sorted((r for st in steppers.values() for r in st.rows), key=lambda r: (r['start_s'], r['step']))
    return dict(outcome=orch.outcome(), time_s=now() - t0, tries=tries, halted_did=halted, steps=rows, events=seen, barred=barred,
                not_stated=sorted({x for st in steppers.values() for x in st.not_stated}))


def screen(make_orch, scenes, stepper_args, standing=None, clear=None):
    """The plan on paper. make_orch(): a fresh ao_plan.Orchestrator of the plan; scenes: {device: (paper tool scene,
    [what paper() could not read])}; stepper_args: ToolStepper's stated numbers (dwell, settle_s, settled_rad,
    stalled_rad_s).
    standing: None, or dict(hold_of=fn(device, pose, carried_kg) -> {joint: N m to hold there}, limit={device: {joint:
    N m its drive holds AT REST with no time limit}}): the standstill check. A drive holds less standing still than
    turning (the physics side: about half, for its reluctance motors), and every step ends with the arm standing for
    a time that is not stated, so each step's end pose is held to the at-rest figure; a joint whose figure is not
    stated is named, not passed.
    clear: None, or dict(reach={device: fn(pose) -> spheres, or None: not in this space}, clearance_m, samples, lever_m,
    stray_rad), every key stated (ao_clear's text says what each is): ao_clear.may_meet over the plan,
    from where the scenes' arms stand now. A pair of steps on two devices that the plan does not order and that could
    come closer than the clearance is listed (`may_meet`) and the plan does not pass.
    -> dict(ok: every step would be started and none refused; refused {step: why}; blocked {step: why};
            stuck {step: the shared place it waits for and can never get};
            time_s: the plan's time from its STATED times (moves, dwells, timed work), lower_bound: True when
            something that takes time is not stated; not_stated [..]; end {device: dict(on_arm, seated, mated,
            running)}: where everything is when the plan is over;
            stands_over {step: [joints that would stand above what their drive holds at rest]} (any makes ok False);
            races [dict(place, a, b)]: shared places two devices may ask for with nothing in the plan saying who is
                  first (ao_plan.races): the paper shows ONE order, the world may take the other;
            may_meet, clear_not_checked: ao_clear's findings with `clear` (None without): either makes ok False;
            ends_open {device: [what the plan leaves under way at its end: a spindle running, a head locked in a
                       working station, a shared place still held]}: told, not refused (a plan may be one part of a job), and never silent;
            stands {step: {device: {joint: N m it holds once that step is done}}} (with standing; '(at the start)' too);
            falls {step: [what is held by nothing if POWER IS LOST once that step is done]} (the changer's own
            power_lost(); empty = nothing falls at any step's end), falls_at_start the same before the first step)"""
    orch = make_orch()
    first_orch, start_pose = orch, {d: dict(ts.arm.pose()) for d, (ts, _u) in scenes.items()}
    steppers = {d: ToolStepper(ts, **stepper_args) for d, (ts, _u) in scenes.items()}
    clock = lambda: max(ts.arm.now() for ts, _u in scenes.values())
    falls = {}

    over, no_limit, stood = {}, set(), {}

    def stands(name, d):
        """Where device d's arm stands now, with what it carries: each joint's holding torque against what its drive
        holds AT REST with no time limit (a dwell not stated is a stand of unknown length)."""
        if standing is None:
            return
        ts = scenes[d][0]
        h = standing['hold_of'](d, ts.arm.pose(), ts.carried_kg())
        stood.setdefault(name, {})[d] = None if h is None else dict(h)
        for j in ts.arm.joints:
            lim = (standing['limit'].get(d) or {}).get(j)
            if h is None or h.get(j) is None:
                no_limit.add("what joint '%s' of '%s' must hold where it stands" % (j, d))
            elif lim is None:
                no_limit.add("what the drive of joint '%s' of '%s' holds at rest" % (j, d))
            elif abs(h[j]) > lim * (1 + 1e-9):
                over.setdefault(name, []).append("joint '%s' of '%s' stands at %.4g N m carrying %.3g kg; its drive holds %.4g at rest"
                                                 % (j, d, abs(h[j]), ts.carried_kg(), lim))

    def held(step):
        lost = scenes[step['device']][0].changer.power_lost()
        if lost:
            falls[step['name']] = lost
        stands(step['name'], step['device'])
    for d in scenes:
        stands('(at the start)', d)
    start = {d: ts.changer.power_lost() for d, (ts, _u) in scenes.items()}
    r = run_plan(orch, steppers, None, clock, 1e12, on_done=held)
    o = r['outcome']
    slow = {j for row in r['steps'] for j in ()}
    for st in steppers.values():
        slow |= set(getattr(st, 'no_speed_limit', ()))
    unknown = sorted(set(r['not_stated']) | no_limit | {u for _ts, us in scenes.values() for u in us}
                     | {"whether joint '%s' may turn as fast as the plan asks (it states no speed limit)" % j for j in slow}
                     | {"how far joint '%s' of '%s' may stand from its setpoint before the arm acts (no following-error guard: a jam is pushed "
                        "against at the drive's limit until the step's time is up)" % (j, d)
                        for d, (ts, _u) in scenes.items() for j in getattr(ts.arm, 'guard_not_stated', ())})
    meet = None
    if clear is not None:               # several arms in one space: what the plan does not order may happen at once (ao_clear)
        from assembly_orchestrator.custom import ao_clear as CL
        meet = CL.may_meet(first_orch.steps, clear['reach'],
                           {d: p for d, p in start_pose.items() if clear['reach'].get(d) is not None},
                           clear['clearance_m'], clear['samples'], clear['lever_m'], clear['stray_rad'])
        meet['not_checked'] += ["device '%s' has a scene and no spheres stated (reach; None says it is not in this space)" % d
                                for d in sorted(set(scenes) - set(clear['reach'])) if not any(d in x for x in meet['not_checked'])]
        meet['ok'] = meet['ok'] and not meet['not_checked']
    open_end = {}
    for d, (ts, _u) in scenes.items():
        c = ts.changer
        left = (["the spindle of head '%s' is still running" % c.running] if c.running is not None else []) + [
            "head '%s' is held locked in '%s', a working station, %s" % (h, s, 'with the arm on it' if c.on_arm == h else 'and the arm has let go')
            for s, h in sorted(c.seated.items()) if h is not None and c.station_locked.get(s) and c.stations[s]['kind'] != 'rack-pocket']
        left += ["the shared place '%s' is still held" % p for p, by in sorted(o['held'].items()) if by == d]
        if left:
            open_end[d] = left
    return dict(ok=o['complete'] and not over and (meet is None or meet['ok']), races=PL.races(first_orch.steps), may_meet=None if meet is None else meet['may_meet'],
                clear_not_checked=None if meet is None else meet['not_checked'], ends_open=open_end, stands_over=over, stands=stood, refused=o['stopped'], blocked=o['blocked'], stuck=o['stuck'], time_s=r['time_s'], lower_bound=bool(r['not_stated']),
                not_stated=unknown, steps=r['steps'], falls=falls, falls_at_start={d: v for d, v in start.items() if v},
                end={d: dict(on_arm=ts.changer.on_arm, seated=dict(ts.changer.seated), mated=ts.changer.mated, running=ts.changer.running)
                     for d, (ts, _u) in scenes.items()})


def resume(steps, outcome):
    """The steps of a plan that are not done, each coming after only what is itself not done -> a list for
    ao_plan.plan (to be screened from where the scene stands before it is run)."""
    done = set(outcome['done'])
    return [dict(s, after=[a for a in s.get('after') or [] if a not in done]) for s in steps if s['name'] not in done]


def make_safe(ts, device, back_seconds, back_profile):
    """The steps that bring a stopped tool scene to a state it can stay in, from what its changer says now:
    a head seated in a locked station while it is the arm's head, or running there, or left in a WORKING station (any
    that is not a rack pocket) with the arm empty, is finished (spindle stopped, the head back on the arm, the station
    released), the arm going back there first if it is away (in back_seconds, stated by the caller). A head in its rack
    pocket is where it belongs and is left. -> a list of steps ([] when there is nothing to do)."""
    c = ts.changer
    head = c.running
    dock = next((s for s, h in c.seated.items() if h is not None and c.station_locked.get(s)
                 and (h == head or h == c.on_arm or (c.on_arm is None and c.stations[s]['kind'] != 'rack-pocket'))), None)
    if dock is None:
        return []
    steps = []
    # the arm let go and is somewhere else; or it is at the station by its head but is not HELD at the station's pose
    # (a board that restarted holds its joint where it came up, not where it was told: the arm gave way there)
    p_ = ts.station_pose.get(dock)
    held_off = p_ is not None and max(abs(ts.arm.loops[j].setpoint - p_[j]) for j in p_) > ts.tol
    locked_on = c.mated == dock and c.on_arm is not None and c.on_arm == c.seated.get(dock)     # the dock holds the arm by its head
    if (c.on_arm is None and c.mated != dock and ts.at(dock)) or (held_off and not locked_on):
        if dock not in ts.station_pose:
            raise ValueError("make_safe: no pose is stated for '%s'" % dock)
        if not back_seconds or not back_seconds > 0 or back_profile not in ('line', 'smooth'):
            raise ValueError("make_safe: the arm is away from '%s'; state back_seconds and back_profile for its way back" % dock)
        steps.append(dict(name="safe: %s back to '%s'" % (device, dock), device=device, kind='move_to',
                          goal=dict(pose=dict(ts.station_pose[dock]), seconds=back_seconds, profile=back_profile)))
    steps.append(dict(name="safe: %s finish at '%s'" % (device, dock), device=device, kind='finish', goal=dict(station=dock),
                      after=[x['name'] for x in steps]))
    return steps


def stand_again(ts, device, steps, done):
    """A done move is only done while the arm still stands where it left it. After a stop the arm may not: a guard
    trip puts a joint's setpoint where the joint is, a board that restarted holds where it came up. The steps left
    would then be refused on paper for ever (the arm is not at the station they need), and nobody would move it.
    steps: the plan; done: the names done, in the order they were done.
    -> [the device's last done move, to be made again] when the arm is not held at that move's end; [] when it is,
    when the device has done no move, or when the arm is at a station by its head and locked there."""
    by = {s['name']: s for s in steps}
    last = next((by[n] for n in reversed(done) if n in by and by[n]['device'] == device and by[n]['kind'] in ('move_to', 'path')), None)
    if last is None:
        return []
    g = last['goal']
    pose = g['pose'] if last['kind'] == 'move_to' else g['poses'][-1]
    if max(abs(ts.arm.loops[j].setpoint - pose[j]) for j in pose) <= ts.tol:
        return []
    return [dict(name="safe: %s again to where '%s' left the arm" % (device, last['name']), device=device, kind='move_to',
                 goal=dict(pose=dict(pose), seconds=g['seconds'], profile=g['profile']))]


def safe_moves_refused(safe, held, scenes, clear):
    """The steps that make a scene safe are not the plan's: no shared place orders them and no screen has seen them. A
    MOVE among them (an arm going back to a station, or to where a done move left it) is therefore refused, for a
    person to look at, when it could meet another arm:
      - a shared place is held by ANOTHER device (the plan kept the two apart by that place; the move knows nothing of it);
      - a clearance check is stated and says the moves could meet another arm, moving or standing (ao_clear).
    safe: {device: [steps]}; held: {place: device}; scenes: {device: tool scene}; clear: as screen's, or None.
    -> '' when the moves may be made, else why not."""
    movers = sorted(d for d, v in safe.items() if any(s['kind'] in ('move_to', 'path') for s in v))
    for d in movers:
        others = sorted('%s (held by %s)' % (p, h) for p, h in held.items() if h != d)
        if others:
            return "'%s' would have to move to be made safe while a shared place is held by another device: %s" % (d, ', '.join(others))
    if movers and clear is not None and len(scenes) > 1:
        from assembly_orchestrator.custom import ao_clear as CL
        todo = [s for v in safe.values() for s in v]
        meet = CL.may_meet(PL.plan(todo), clear['reach'], {d: ts.arm.pose() for d, ts in scenes.items() if clear['reach'].get(d) is not None},
                           clear['clearance_m'], clear['samples'], clear['lever_m'], clear['stray_rad'])
        if not meet['ok']:
            return 'the moves that would make the scene safe could meet another arm: %s' % (meet['may_meet'][:1] or meet['not_checked'][:1])
    return ''


def supervise(steps, on_stop, scenes, stepper_args, advance, now, max_s, policy, max_rounds, back, events=None, on_event=None, whose=None,
              keep=None, standing=None, clear=None, held=None, plan_all=None, done_before=None, fence=None):
    """A plan seen THROUGH: screened, run, and after a stop made safe and resumed, for as long as the stated policy
    says and no longer.

    scenes: {device: tool scene} (each gives its own paper()). advance(), now(), max_s: as run_plan (max_s for each round). on_stop: the plan's.
    policy: {stop kind: 'resume' or 'give_up'} for EVERY kind of STOP_KINDS: what follows a stop of that kind. A round
        with any stop whose kind says give_up ends the plan (after it is made safe).
    max_rounds: how many times the plan (or what is left of it) is run at most.
    back: {device: (seconds, profile)} for the way back of an arm that let go and left (make_safe); a device left out
        states none, and make_safe then refuses if it needs one.
    standing, clear: the paper screen's standstill and clearance checks (screen), applied to every round's screen.
    held: the shared places as an earlier run left them held (recover), for a plan taken up again.
    plan_all, done_before: for a plan taken up again, the whole plan and what was done before (so that the arm can be
        brought back to where a move done BEFORE left it); None for a plan run from its start.
    After a stop, a joint whose board restarted is waited for until it is up again (waited_s); a joint that is then
    still not driven (no controller, loop off) ends the plan as 'not made safe', named in the round's not_driven.
    -> dict(result: 'complete' | 'refused on paper' | 'gave up' | 'rounds used up' | 'not made safe',
            rounds [dict(screen, run, waited_s, safe {device: steps}, safe_run)]: every round kept whole, the failed ones too,
            left [the steps not done at the end], time_s)"""
    missing = [k for k in STOP_KINDS if policy.get(k) not in ('resume', 'give_up')]
    if missing:
        raise ValueError("supervise: the policy states 'resume' or 'give_up' for every kind of stop (missing: %s)" % ', '.join(missing))
    if not isinstance(max_rounds, int) or max_rounds < 1:
        raise ValueError('supervise: max_rounds is a whole number, 1 or more')
    t0, rounds, left, held = now(), [], list(steps), dict(held or {})
    plan_all, done_all = list(plan_all or steps), list(done_before or [])
    while True:
        rnd = dict(steps=[s['name'] for s in left])
        rounds.append(rnd)
        rnd['screen'] = screen(lambda: PL.Orchestrator(left, on_stop, held), {d: ts.paper() for d, ts in scenes.items()}, stepper_args,
                               standing=standing, clear=clear)
        if not rnd['screen']['ok']:
            return dict(result='refused on paper', rounds=rounds, left=left, time_s=now() - t0)
        orch = PL.Orchestrator(left, on_stop, held)
        rnd['run'] = run_plan(orch, {d: ToolStepper(ts, **stepper_args) for d, ts in scenes.items()}, advance, now, max_s,
                              events=events, on_event=on_event, whose=whose, fence=fence,
                              keep=None if keep is None else (lambda snap, before=[s['name'] for s in steps if s['name'] not in rnd['steps']]:
                                                              keep(dict(snap, done=before + snap['done'], round=len(rounds)))))
        o = rnd['run']['outcome']
        if o['complete']:
            return dict(result='complete', rounds=rounds, left=[], time_s=now() - t0)
        kinds = sorted({w.split(':', 1)[0] for w in o['stopped'].values()})
        rnd['stop_kinds'] = kinds
        # a board that restarted is waited for (it says when it is up); a joint that stays undriven is for a person
        t_w = now()
        while any(w.startswith('coming up') for ts in scenes.values() for w in ts.arm.not_driven().values()) and now() - t_w < max_s:
            advance()
        rnd['waited_s'] = now() - t_w
        down = {d: ts.arm.not_driven() for d, ts in sorted(scenes.items()) if ts.arm.not_driven()}
        if down:
            rnd['not_driven'] = down
            return dict(result='not made safe', rounds=rounds, left=resume(left, o), time_s=now() - t0)
        # made safe whatever follows: nothing is left running or half held
        safe = {}
        for d, ts in sorted(scenes.items()):
            sec, prof = back.get(d, (None, None))
            try:
                safe[d] = make_safe(ts, d, sec, prof)
            except ValueError as exc:
                rnd['safe'] = {d: str(exc)}
                return dict(result='not made safe', rounds=rounds, left=resume(left, o), time_s=now() - t0)
        done_all += [n for n in o['done'] if n not in done_all]
        gone = done_all
        for d, ts in sorted(scenes.items()):
            again = stand_again(ts, d, plan_all, gone) if not any(s['kind'] == 'move_to' for s in safe[d]) else []
            safe[d] = safe[d] + [dict(s, after=[x['name'] for x in safe[d]]) for s in again]
        rnd['safe'] = {d: [s['name'] for s in v] for d, v in safe.items()}
        why = safe_moves_refused(safe, o['held'], scenes, clear)
        if why:
            rnd['safe_refused'] = why
            return dict(result='not made safe', rounds=rounds, left=resume(left, o), time_s=now() - t0)
        todo = [s for v in safe.values() for s in v]
        if todo:
            rnd['safe_run'] = run_plan(PL.Orchestrator(todo, 'continue_independent'), {d: ToolStepper(ts, **stepper_args) for d, ts in scenes.items()},
                                       advance, now, max_s, fence=fence)
            if not rnd['safe_run']['outcome']['complete']:
                return dict(result='not made safe', rounds=rounds, left=resume(left, o), time_s=now() - t0)
        left, held = resume(left, o), o['held']
        if any(policy[k] == 'give_up' for k in kinds):
            return dict(result='gave up', rounds=rounds, left=left, time_s=now() - t0)
        if len(rounds) >= max_rounds:
            return dict(result='rounds used up', rounds=rounds, left=left, time_s=now() - t0)


# ---------------------------------------------------------------- the twin against the drives: force_mismatch

class ForceWatch:
    """A source of `force_mismatch` events (ao_composite.EVENT_KINDS) for run_plan's `events`: while an arm STANDS, what
    each joint's loop in fact commands against what the twin says the joint must hold there with what the scene
    believes it carries. They differ when the arm carries something else than the plan says: a part heavier or
    lighter than stated, a head or a part that fell off, something leaning on the arm. Classical: one subtraction a
    joint, no model learned.

    ts: the tool scene (the real one). device: its name in the plan. hold_of(device, pose, carried_kg) -> {joint: N m}
    (the same function the paper screen's standstill check takes). tol_nm: {joint: N m} how far the command may be
    from that; a joint left out is not watched and is named (`not_watched`). quiet_s: how long the arm must have
    stood, with its load unchanged, before it is looked at (the loops take a load change up over some time: right
    after a take or a release the command is still the old load's). for_s: how long a difference must last.
    Not looked at: while the arm moves, while a spindle runs (its reaction is on the arm or the dock, not in hold_of),
    and before quiet_s. An event is said once, and again every quiet_s for as long as the difference lasts."""

    def __init__(self, ts, device, hold_of, tol_nm, quiet_s, for_s):
        for k, v in (('quiet_s', quiet_s), ('for_s', for_s)):
            if v is None or not v > 0:
                raise ValueError('ForceWatch: state %s (above 0)' % k)
        for j, v in tol_nm.items():
            if j not in ts.arm.joints or v is None or not v > 0:
                raise ValueError("ForceWatch: tol_nm for joint '%s': a joint of the arm, above 0" % j)
        self.ts, self.device, self.hold_of, self.tol, self.quiet_s, self.for_s = ts, device, hold_of, dict(tol_nm), quiet_s, for_s
        self.not_watched = [j for j in ts.arm.joints if j not in self.tol]
        self.still_since, self.kg, self.over, self.said_at, self.worst = None, None, {}, {}, {j: 0.0 for j in self.tol}
        self.looks = 0                      # world steps at which the arm was in fact looked at

    def poll(self):
        """Called once a world step (run_plan's `events`). -> the events that arose since the last call."""
        ts, arm = self.ts, self.ts.arm
        t, kg = arm.now(), ts.carried_kg()
        if arm.ramp is not None or ts.changer.running is not None or kg != self.kg:
            self.still_since, self.kg, self.over, self.said_at = (None if arm.ramp is not None or ts.changer.running is not None else t), kg, {}, {}
            return []
        if self.still_since is None:
            self.still_since = t
        if t - self.still_since < self.quiet_s - 1e-12:
            return []
        want, out = self.hold_of(self.device, arm.pose(), kg), []
        self.looks += 1
        for j, tol in self.tol.items():
            if want is None or want.get(j) is None:
                continue
            d = arm.loops[j].output - want[j]
            if abs(d) <= tol:
                self.worst[j] = max(self.worst[j], abs(d))
                self.over.pop(j, None)
                continue
            if t - self.over.setdefault(j, t) >= self.for_s - 1e-12 and t - self.said_at.get(j, -1e30) >= self.quiet_s - 1e-12:
                self.said_at[j] = t                     # said again every quiet_s for as long as it lasts: a plan resumed
                out.append(CO.event('force_mismatch', "%s joint '%s'" % (self.device, j), t,       # over it is stopped again
                                    'standing, its loop commands %.4g N m where the twin says %.4g N m holds what the scene believes it carries '
                                    '(%.3g kg); %.4g N m is allowed between them' % (arm.loops[j].output, want[j], kg, tol), magnitude=d))
        return out


class ContactWatch:
    """A source of `force_mismatch` events while an arm MOVES: the arm has run into something the twin has not seen.
    A loop that meets something in its way does what it is for: it pushes harder, up to its drive's limit, and the
    following-error guard says nothing as long as the thing gives. What shows is the drive: what each joint's loop
    commands against what the twin says the joint HOLDS at the pose it is passing through with what it carries.
    In an ordinary move the two differ by what it takes to speed the arm up and to turn its joints (the twin's
    holding torque knows neither), and tol_nm must be above that: measure it on ordinary moves, state it. Anything
    beyond it, lasting for_s, is taken as contact. Classical: one subtraction a joint.

    ts, device, hold_of: as ForceWatch. tol_nm: {joint: N m}; a joint left out is not watched and is named
    (`not_watched`). quiet_s: not looked at for this long after the arm's load changed. for_s: how long it must last.
    Not looked at while the arm stands (ForceWatch does that) or a spindle runs. `worst` keeps the largest ordinary
    difference seen for each joint, which is what the next tolerance is stated from."""

    def __init__(self, ts, device, hold_of, tol_nm, quiet_s, for_s):
        for k, v in (('quiet_s', quiet_s), ('for_s', for_s)):
            if v is None or not v > 0:
                raise ValueError('ContactWatch: state %s (above 0)' % k)
        for j, v in tol_nm.items():
            if j not in ts.arm.joints or v is None or not v > 0:
                raise ValueError("ContactWatch: tol_nm for joint '%s': a joint of the arm, above 0" % j)
        self.ts, self.device, self.hold_of, self.tol, self.quiet_s, self.for_s = ts, device, hold_of, dict(tol_nm), quiet_s, for_s
        self.not_watched = [j for j in ts.arm.joints if j not in self.tol]
        self.kg, self.kg_since, self.over, self.said, self.worst, self.looks = None, None, {}, set(), {j: 0.0 for j in self.tol}, 0

    def poll(self):
        ts, arm = self.ts, self.ts.arm
        t, kg = arm.now(), ts.carried_kg()
        if kg != self.kg or ts.changer.running is not None:
            self.kg, self.kg_since = kg, t
        if arm.ramp is None:
            self.over, self.said = {}, set()            # the move is over: the next one is looked at afresh
            return []
        if ts.changer.running is not None or t - self.kg_since < self.quiet_s - 1e-12:
            self.over = {}
            return []
        want, out = self.hold_of(self.device, arm.pose(), kg), []
        self.looks += 1
        for j, tol in self.tol.items():
            if want is None or want.get(j) is None:
                continue
            d = arm.loops[j].output - want[j]
            if abs(d) <= tol:
                self.worst[j] = max(self.worst[j], abs(d))
                self.over.pop(j, None)
                continue
            if t - self.over.setdefault(j, t) >= self.for_s - 1e-12 and j not in self.said:
                self.said.add(j)
                out.append(CO.event('force_mismatch', "%s joint '%s'" % (self.device, j), t,
                                    'in a move, its loop commands %.4g N m where %.4g N m holds the arm at the pose it is passing; %.4g N m is '
                                    'allowed between them for the move itself: the arm is pushing on something' % (arm.loops[j].output, want[j], tol),
                                    magnitude=d))
        return out


# ---------------------------------------------------------------- the orchestrator itself may die

def checkpoint_to(path):
    """-> keep(snapshot) for run_plan / supervise: where the plan stands, written to `path` as JSON every time a step
    starts, is done or stops. Written whole to a file beside it and then put in its place in one move, so what is at
    `path` is always one complete snapshot, the latest or the one before, never half of one."""
    def keep(snap):
        tmp = '%s.part' % path
        with open(tmp, 'w') as f:
            json.dump(snap, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    return keep


def recover(steps, snapshot):
    """What an orchestrator that starts again does with the snapshot its predecessor left (checkpoint_to) and the plan.
    -> dict(left: the steps not done, each after only what is itself not done (as resume gives them);
            held: the shared places as they were held;
            interrupted: the steps that were under way (or about to begin): NOT known to be done or not done. The
                         devices are halted and made safe first (ToolStepper.halt, make_safe), and `left`, which holds
                         these steps again, is SCREENED from where the scenes then stand before anything is run: a step
                         that cannot simply be done again is refused there, and that is for a person to look at)."""
    names = {s['name'] for s in steps}
    gone = sorted(set(snapshot['done']) | set(snapshot['running']) | set(snapshot['stopped']))
    if any(n not in names for n in gone):
        raise ValueError('recover: the snapshot is not of this plan (it names %s)' % ', '.join(n for n in gone if n not in names))
    return dict(left=resume(steps, dict(done=snapshot['done'])), held=dict(snapshot['held']), interrupted=list(snapshot['running']))


# ---------------------------------------------------------------- runs kept

def record(label, steps, result, stated):
    """One run of a plan as a record that can be kept and compared (plain data: json.dumps takes it). A run that
    stopped is kept exactly as one that completed: where plans stop, and why, is what the records are for.

    label: what this run was (words). steps: the plan as it was given. result: run_plan's or supervise's answer.
    stated: the numbers the run was made with (the stepper's, the policy, the cell's), as the caller holds them.
    -> dict(label, plan [steps], stated, rounds [dict(outcome, steps rows, tries, events, time_s, stop_kinds)],
            result ('complete' / 'stopped' for a single run; supervise's result otherwise), time_s)"""
    def one(run):
        o = run['outcome']
        return dict(outcome=o, steps=run['steps'], tries=run['tries'], events=run.get('events', []), time_s=run['time_s'],
                    not_stated=run['not_stated'], stop_kinds=sorted({w.split(':', 1)[0] for w in o['stopped'].values()}))
    if 'rounds' in result:
        rounds = [dict(one(r['run']), screen_ok=r['screen']['ok'], safe=r.get('safe'), safe_refused=r.get('safe_refused')) if 'run' in r
                  else dict(screen_ok=r['screen']['ok'], refused=r['screen']['refused'], stuck=r['screen']['stuck'],
                            stands_over=r['screen']['stands_over']) for r in result['rounds']]
        res = result['result']
    else:
        rounds, res = [one(result)], 'complete' if result['outcome']['complete'] else 'stopped'
    return dict(label=label, plan=[dict(s) for s in steps], stated=stated, rounds=rounds, result=res, time_s=result['time_s'])


def tally(records):
    """Many records -> where plans stop: {step: dict(done, stopped {kind: n}, tried_again, seconds [each time it was
    done])} and the results counted. The same step name in different plans is one row. `stopped` counts TRIES (a
    step tried again and stopped again counts twice); `tried_again` counts the tries after the first."""
    by, results = {}, {}
    for rec in records:
        results[rec['result']] = results.get(rec['result'], 0) + 1
        for rnd in rec['rounds']:
            for row in rnd.get('steps', []):
                t = by.setdefault(row['step'], dict(done=0, stopped={}, tried_again=0, seconds=[]))
                if row['result'] == 'done':
                    t['done'] += 1
                    t['seconds'].append(row['seconds'])
                elif row['result'] == 'stopped':
                    k = row['why'].split(':', 1)[0]
                    t['stopped'][k] = t['stopped'].get(k, 0) + 1
            for name, n in rnd.get('tries', {}).items():
                if n > 1:
                    by.setdefault(name, dict(done=0, stopped={}, tried_again=0, seconds=[]))['tried_again'] += n - 1
    return dict(results=results, steps=by)
