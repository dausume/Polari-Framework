"""
@module assembly_orchestrator.custom.ao_loops

ao-6 (ASSEMBLY_ORCHESTRATOR_PLAN), first part: the composite's device side made concrete on the Control Space's
loops. Classical control is the instincts level (Dustin 2026-12-27): a device agent does not drive motors, it moves
the SETPOINTS of loops that already hold position, and reads what they report.

So the composite's signals get a concrete form here (controlspace.custom.control_actions is what they are made of):
  actuation           dict(vector, enable): one number per loop, -1..+1 over that loop's stated range, None for a
                      loop not commanded this period; enable {loop: yes/no} where it changes
  unit_state         the loops' ControlLoopState reports, with how old each is
  checked_actuation   the same dict after the shield, or a STOP: every loop of the device switched off

Two parts are built, both classical:
  MoveAgent   an agent.device for joint-space moves. Skill: goals in the loops' own units. Each decision period the
              setpoint moves toward its goal by at most rate x period; the rate per loop is STATED (a joint's
              speed limit, from its binding). The loops do the rest. A move starts from where the loop IS
              (its measurement), and a stop ends it: whoever runs the agent calls halted() when the shield does
              not pass, and a new skill is needed to move again.
  shield      the safety.shield. It passes an actuation or replaces it by a stop, for stated reasons only:
              a number outside -1..+1, a loop not heard from within `stale_after_s`, a loop in fault or whose
              measurement is not a number, an event of a kind the policy does not answer, or an event
              (ao_composite.EVENT_KINDS) whose response the policy says is stop. Which events stop a device is a
              table the caller states for ALL kinds: it is found by experiment in simReal, never assumed here.
One loop lost stops the whole device: an arm with one joint gone is not an arm with the others still moving.

  SelectAgent a change of joint on a drive unit several joints share (controlspace.custom.control_shared). It asks
              the gateway once, asks again while the answer is no (the joint the unit is on has not come to rest
              yet) for a STATED number of periods, then waits for the unit to report the joint engaged, loaded and
              unlocked. A fault of the unit, or patience run out, is a stop with the unit's own words.

Pure: dicts in, dicts out. Units are the loops' own (SI), time s.
"""
import math

from assembly_orchestrator.custom import ao_composite as CO
from controlspace.custom import control_actions as AC

RESPONSES = ('stop', 'pass')


def _pos(what, v):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
        raise ValueError('%s: %r is not a number above 0' % (what, v))
    return float(v)


def policy(stale_after_s, on_event):
    """The shield's stated policy. stale_after_s: a loop not heard from for longer stops the device. on_event:
    {event kind: 'stop' | 'pass'} for EVERY kind of ao_composite.EVENT_KINDS."""
    missing = sorted(set(CO.EVENT_KINDS) - set(on_event or {}))
    extra = sorted(set(on_event or {}) - set(CO.EVENT_KINDS))
    if missing or extra:
        raise ValueError('the policy states a response for every event kind%s%s' % (
            '; missing: ' + ', '.join(missing) if missing else '', '; not an event kind: ' + ', '.join(extra) if extra else ''))
    wrong = sorted(k for k, v in on_event.items() if v not in RESPONSES)
    if wrong:
        raise ValueError('the response to %s must be one of %s' % (', '.join(wrong), ' / '.join(RESPONSES)))
    return dict(stale_after_s=_pos('stale_after_s', stale_after_s), on_event=dict(on_event))


def stop(space, why):
    """The stop: nothing commanded, every loop of the device switched off."""
    return dict(passed=False, why=list(why), vector=[None] * len(space['loops']),
                enable={l['loop']: False for l in space['loops']})


def shield(space, actuation, reports, ages_s, events, pol):
    """safety.shield for one device. actuation: dict(vector, enable) or None (the agent could not act). reports:
    {loop: report}; ages_s: {loop: seconds since that report arrived}; events: the divergence monitor's events
    since the last call. -> the checked actuation: dict(passed, why, vector, enable)."""
    why = []
    ages_s = ages_s or {}
    for l in space['loops']:
        loop = l['loop']
        age, rep = ages_s.get(loop), reports.get(loop)
        if rep is None or not isinstance(age, (int, float)) or isinstance(age, bool) or not math.isfinite(age):
            why.append('%s: not heard from' % loop)
        elif age > pol['stale_after_s']:
            why.append('%s: last heard %.3f s ago (limit %.3f s)' % (loop, age, pol['stale_after_s']))
        elif rep.get('status') not in ('idle', 'active', 'saturated'):
            why.append('%s: %s' % (loop, 'in fault' if rep.get('status') == 'fault' else 'its report states no known status'))
        elif not isinstance(rep.get('measurement'), (int, float)) or not math.isfinite(rep['measurement']):
            why.append('%s: its measurement is not a number' % loop)
    for e in events or ():
        kind = e.get('kind')
        if kind not in pol['on_event']:              # an event the policy has no answer for stops the device
            why.append('event of a kind the policy does not answer (%r) on %s' % (kind, e.get('subject')))
        elif pol['on_event'][kind] == 'stop':
            why.append('event %s on %s' % (kind, e.get('subject')))
    if actuation is None:
        why.append('the agent gave no actuation')
    else:
        if len(actuation['vector']) != len(space['loops']):
            why.append('the actuation has %d numbers for %d loops' % (len(actuation['vector']), len(space['loops'])))
        else:
            for l, a in zip(space['loops'], actuation['vector']):
                if a is None:
                    continue
                if not isinstance(a, (int, float)) or isinstance(a, bool) or not math.isfinite(a) or abs(a) > 1.0:
                    why.append('%s: asked for %r, outside -1..+1' % (l['loop'], a))
    if why:
        return stop(space, why)
    return dict(passed=True, why=[], vector=list(actuation['vector']), enable=dict(actuation.get('enable') or {}))


def to_commands(space, checked, next_ids):
    """A checked actuation -> control_state commands (the path to the loops). Nothing is clipped: the shield has
    already refused anything outside the range."""
    return AC.commands(space, checked['vector'], next_ids, 'refuse', enable=checked['enable'])['commands']


class MoveAgent:
    """agent.device, classical: joint-space moves by moving setpoints at a stated rate."""

    def __init__(self, space, rates, period_s, tolerance):
        """rates: {loop: the most its setpoint may move per second, in the loop's unit}; period_s: how often step()
        is called; tolerance: {loop: how close the MEASURED value must be to the goal to call the move done}."""
        loops = [l['loop'] for l in space['loops']]
        for what, given in (('rates', rates), ('tolerance', tolerance)):
            missing = [n for n in loops if n not in (given or {})]
            if missing:
                raise ValueError('%s is not stated for: %s' % (what, ', '.join(missing)))
        self.space, self.period = space, _pos('period_s', period_s)
        self.rates = {n: _pos('rate of %s' % n, rates[n]) for n in loops}
        self.tol = {n: _pos('tolerance of %s' % n, tolerance[n]) for n in loops}
        self.goal, self.at, self.enabled = None, {}, False

    def skill(self, goal):
        """skill_command: {loop: where to be, in the loop's unit}. A goal outside a loop's range is refused here,
        before anything moves."""
        entries = {l['loop']: l for l in self.space['loops']}
        unknown = sorted(set(goal) - set(entries))
        if unknown or not goal:
            raise ValueError('a move names loops of this device%s' % ('; not its loops: ' + ', '.join(unknown) if unknown else ''))
        for n, v in goal.items():
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) \
                    or not entries[n]['lo'] <= v <= entries[n]['hi']:
                raise ValueError('goal for %s is %r, outside its range %g to %g %s'
                                 % (n, v, entries[n]['lo'], entries[n]['hi'], entries[n]['unit'] or ''))
        self.goal, self.at, self.enabled = {n: float(v) for n, v in goal.items()}, {}, False

    def halted(self):
        """Tell the agent its device was stopped (the shield did not pass). The move is OVER: the agent does not
        take it up again by itself, and where its setpoints had got to is forgotten. A new skill starts from
        where the loops then are."""
        self.goal, self.at, self.enabled = None, {}, False

    def step(self, reports):
        """One decision period. -> (actuation or None, dict(done, why)). None = it cannot act (a loop of the move
        has not been heard from: its starting point is not known, and it is never assumed to be 0)."""
        if self.goal is None:
            return None, dict(done=False, why='no skill given')
        unheard = sorted(n for n in self.goal if n not in reports)
        if unheard:
            return None, dict(done=False, why='not heard from: %s' % ', '.join(unheard))
        blind = sorted(n for n in self.goal if not isinstance(reports[n].get('measurement'), (int, float))
                       or not math.isfinite(reports[n]['measurement']))
        if blind:
            return None, dict(done=False, why='the measurement is not a number for: %s' % ', '.join(blind))
        vector, enable = [], {}
        for l in self.space['loops']:
            n = l['loop']
            if n not in self.goal:
                vector.append(None)
                continue
            if n not in self.at:
                self.at[n] = reports[n]['measurement']           # start from where it IS
            step = self.rates[n] * self.period
            self.at[n] += max(-step, min(step, self.goal[n] - self.at[n]))
            vector.append(max(-1.0, min(1.0, AC.to_action(l, self.at[n]))))
            if not self.enabled:
                enable[n] = True
        self.enabled = True
        done = all(abs(reports[n]['measurement'] - g) <= self.tol[n] for n, g in self.goal.items())
        return dict(vector=vector, enable=enable), dict(done=done, why='')


class SelectAgent:
    """agent.device, classical: one change of joint on a shared drive unit. patience_periods: how many decision
    periods a refused request is asked again before the step is stopped; stated."""

    def __init__(self, patience_periods):
        if isinstance(patience_periods, bool) or not isinstance(patience_periods, int) or patience_periods < 1:
            raise ValueError('patience_periods: state a whole number of periods, 1 or more')
        self.patience, self.goal, self.asked, self.waited = patience_periods, None, False, 0

    def skill(self, goal):
        """skill_command: dict(unit, loop)."""
        if set(goal or {}) != {'unit', 'loop'} or not goal['unit'] or not goal['loop']:
            raise ValueError('a select names its unit and its loop')
        self.goal, self.asked, self.waited = dict(goal), False, 0

    def halted(self):
        """The plan halted. A change of joint already under way is NOT broken off: the unit finishes it or faults by
        itself, and either way leaves no joint free. The agent only stops watching."""
        self.goal, self.asked, self.waited = None, False, 0

    def step(self, select, shared):
        """One decision period. select(unit, loop) -> dict(ok, why): the gateway's select; shared: the gateway's
        facts()['shared']. -> dict(done, stopped, why)."""
        if self.goal is None:
            return dict(done=False, stopped=True, why='no skill given')
        unit, loop = self.goal['unit'], self.goal['loop']
        u = (shared or {}).get(unit)
        if u is None:
            return dict(done=False, stopped=True, why="no shared unit named '%s'" % unit)
        if u.get('phase') == 'fault':
            return dict(done=False, stopped=True, why="shared unit '%s' is in fault: %s" % (unit, u.get('why')))
        if not self.asked:
            if u.get('takes_commands') == loop:
                return dict(done=True, stopped=False, why='already on %s' % loop)
            answer = select(unit, loop)
            if answer.get('ok'):
                self.asked = True
                return dict(done=False, stopped=False, why=answer.get('why', ''))
            self.waited += 1
            if self.waited > self.patience:
                return dict(done=False, stopped=True, why='refused for %d periods: %s' % (self.patience, answer.get('why')))
            return dict(done=False, stopped=False, why=answer.get('why', ''))
        return dict(done=u.get('phase') == 'steady' and u.get('takes_commands') == loop, stopped=False, why=u.get('why') or '')
