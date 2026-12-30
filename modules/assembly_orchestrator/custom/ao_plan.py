"""
@module assembly_orchestrator.custom.ao_plan

ao-6 (ASSEMBLY_ORCHESTRATOR_PLAN), second part: the SYMBOLIC orchestrator (agent.orchestrator, classical). It holds a
step plan and hands each device agent ONE skill at a time; it actuates nothing itself.

A step plan is a list of steps: dict(name, device, goal, after). `goal` is what the device's agent is asked for (for
ao_loops.MoveAgent: {loop: where to be}); `after` names the steps that must be DONE first. Steps on different
devices whose `after` are done run at the same time; one device runs one step at a time, in the plan's order.

What a stop does is stated, never assumed (`on_stop`):
  halt_all               every running step is stopped and nothing further starts
  continue_independent   steps that do not depend on the stopped one carry on; those that do are BLOCKED
Either way the outcome is kept in full: which steps were done, which stopped and why, which were blocked by which
stop, which never started. A plan that stops is a result (Dustin: a failed run is a successful run of the mapping).

A step has a `kind`: 'move' (the default; goal {loop: where to be}) or 'select' (goal dict(unit, loop): a drive unit
shared by several joints is asked to change to that joint, controlspace.custom.control_shared). with_selects() puts
the select steps into a plan of moves, so that no move is asked of a joint whose drive unit is elsewhere.

SHARED PLACES (a dock two arms use, a stretch of the cell only one may be in): a step may state `takes` and `frees`,
lists of names. A device HOLDS a name from the start of a step that takes it to the end of a step that frees it, over
however many steps lie between, and a step that takes a name another device holds is not ready until it is freed. A
stopped step frees nothing (the device is still there). Steps that can never start because of a held name are told in
the outcome (`stuck`), so a plan in which two devices wait on each other shows on paper.

Pure bookkeeping: no clock, no devices. Whoever runs it calls ready() / started() / finished() / stopped().
"""

ON_STOP = ('halt_all', 'continue_independent')
STATES = ('waiting', 'running', 'done', 'stopped', 'blocked', 'halted')
KINDS = ('move', 'select', 'move_to', 'path', 'take', 'put_down', 'top_on', 'top_off', 'work', 'finish', 'wait')
# The goal of each TOOL step kind (ao_tools carries them out on a tool scene), every key stated, none with a default:
#   move_to   the arm to a pose in a stated time: pose {joint: rad}, seconds, profile ('line' or 'smooth')
#   path      the arm through poses in order: poses [{joint: rad}, ...], seconds, profile
#   take / put_down / top_on / top_off / finish   at a station: station
#   work      the head on the arm seated in a dock and its spindle run: station, torque_nm, speed_rad_s, let_go,
#             and how it ends: until = {'seated_within_s': s} (stalled at the torque asked; else a stop) or {'for_s': s}
#   wait      seconds
TOOL_GOALS = dict(move_to=('pose', 'seconds', 'profile'), path=('poses', 'seconds', 'profile'), take=('station',), put_down=('station',),
                  top_on=('station',), top_off=('station',), finish=('station',), wait=('seconds',),
                  work=('station', 'torque_nm', 'speed_rad_s', 'let_go', 'until'))


def plan(steps):
    """A step plan, checked -> the list (each step with its `after` as a list). Refused: a name used twice, a step
    with no device or no goal, an `after` that names no step, a cycle."""
    out, names = [], set()
    for s in steps:
        name = s.get('name')
        if not name or name in names:
            raise ValueError('every step has its own name (%r)' % (name,))
        if not s.get('device') or not s.get('goal'):
            raise ValueError("step '%s' names its device and states its goal" % name)
        kind = s.get('kind') or 'move'
        if kind not in KINDS:
            raise ValueError("step '%s': kind %r; it is one of %s" % (name, kind, ', '.join(KINDS)))
        if kind == 'select' and (set(s['goal']) != {'unit', 'loop'} or not s['goal']['unit'] or not s['goal']['loop']):
            raise ValueError("step '%s': a select's goal is dict(unit, loop)" % name)
        if kind in TOOL_GOALS:
            keys = TOOL_GOALS[kind]
            if sorted(s['goal']) != sorted(keys) or any(s['goal'][k] is None for k in keys):
                raise ValueError("step '%s': a %s states %s, each of them and nothing else" % (name, kind, ', '.join(keys)))
            if kind == 'work' and (not isinstance(s['goal']['until'], dict) or len(s['goal']['until']) != 1
                                   or next(iter(s['goal']['until'])) not in ('seated_within_s', 'for_s')
                                   or not next(iter(s['goal']['until'].values())) > 0):
                raise ValueError("step '%s': until is {'seated_within_s': s} or {'for_s': s}, s above 0" % name)
            if kind == 'path' and (not isinstance(s['goal']['poses'], (list, tuple)) or len(s['goal']['poses']) < 2):
                raise ValueError("step '%s': a path states at least two poses, the first where the arm already is" % name)
            if kind in ('move_to', 'path') and s['goal']['profile'] not in ('line', 'smooth'):
                raise ValueError("step '%s': profile 'line' or 'smooth'" % name)
            if 'seconds' in keys and not s['goal']['seconds'] > 0:
                raise ValueError("step '%s': seconds above 0" % name)
        retry = s.get('retry', 0)
        if not isinstance(retry, int) or isinstance(retry, bool) or retry < 0:
            raise ValueError("step '%s': retry is a whole number of further tries, 0 or more" % name)
        takes, frees = list(s.get('takes') or []), list(s.get('frees') or [])
        if any(not isinstance(r, str) or not r for r in takes + frees) or len(set(takes)) != len(takes) or len(set(frees)) != len(frees):
            raise ValueError("step '%s': takes and frees are lists of names, each once" % name)
        names.add(name)
        out.append(dict(name=name, device=s['device'], kind=kind, goal=dict(s['goal']), after=list(s.get('after') or []), retry=retry,
                        takes=takes, frees=frees))
    if not out:
        raise ValueError('a plan has at least one step')
    for s in out:
        gone = [a for a in s['after'] if a not in names]
        if gone:
            raise ValueError("step '%s' comes after %s, which is not a step" % (s['name'], ', '.join(gone)))
    by, seen, path = {s['name']: s for s in out}, set(), []

    def walk(n):
        if n in path:
            raise ValueError('the plan waits on itself: %s' % ' > '.join(path[path.index(n):] + [n]))
        if n in seen:
            return
        path.append(n)
        for a in by[n]['after']:
            walk(a)
        path.pop()
        seen.add(n)
    for s in out:
        walk(s['name'])
    return out


def _shared(shared):
    """The shared units as with_selects / not_engaged take them, checked -> ({unit: dict}, {loop: unit})."""
    owner = {}
    for unit, u in sorted((shared or {}).items()):
        if not u.get('device'):
            raise ValueError("shared unit '%s' does not state its device" % unit)
        if len(set(u.get('loops') or ())) < 2:
            raise ValueError("shared unit '%s' names fewer than two loops: nothing is shared" % unit)
        if u.get('takes_commands') not in ('', None) and u['takes_commands'] not in u['loops']:
            raise ValueError("shared unit '%s' takes commands on '%s', which is not one of its loops" % (unit, u['takes_commands']))
        for loop in u['loops']:
            if loop in owner:
                raise ValueError("loop '%s' is behind two shared units (%s, %s)" % (loop, owner[loop], unit))
            owner[loop] = unit
    return shared or {}, owner


def _touches(step, shared, owner):
    """{unit: loop} a step needs engaged. Refused: two joints of one shared unit in one move (one moves at a time), a
    step on another device than the unit's."""
    if step['kind'] == 'select':
        unit, loop = step['goal']['unit'], step['goal']['loop']
        if unit not in shared or loop not in shared[unit]['loops']:
            raise ValueError("step '%s' selects '%s' on '%s', which is not a shared unit with that loop" % (step['name'], loop, unit))
        units = {unit: loop}
    else:
        units = {}
        for loop in sorted(step['goal']):
            unit = owner.get(loop)
            if unit is None:
                continue
            if unit in units:
                raise ValueError("step '%s' moves %s and %s together, but they share drive unit '%s': one joint of a "
                                 "shared unit moves at a time" % (step['name'], units[unit], loop, unit))
            units[unit] = loop
    for unit in units:
        if shared[unit]['device'] != step['device']:
            raise ValueError("step '%s' is on device '%s'; shared unit '%s' belongs to device '%s'"
                             % (step['name'], step['device'], unit, shared[unit]['device']))
    return units


def with_selects(steps, shared):
    """A plan of moves -> the same plan with a SELECT step before every move on a joint its shared drive unit is not on.

    shared: {unit: dict(device, loops [...], takes_commands)}: the device whose agent the unit's loops belong to,
    and the joint that is engaged, loaded and unlocked now ('' = none; the gateway's facts()['shared'] gives it).

    Steps that touch one shared unit are also CHAINED: each comes after the one before it on that unit, so the unit
    is where the plan says when a move starts, whatever else runs meanwhile. The order used is the plan's own, with
    a step moved behind the steps it comes after. A select comes after everything its move comes after: the unit
    stays where it is until the move is really due."""
    checked = plan(steps)
    shared, owner = _shared(shared)
    by, placed, order = {s['name']: s for s in checked}, set(), []

    def place(s):
        if s['name'] in placed:
            return
        placed.add(s['name'])
        for a in s['after']:
            place(by[a])
        order.append(s)
    for s in checked:
        place(s)
    on = {unit: u.get('takes_commands') or '' for unit, u in shared.items()}
    last, out = {}, []
    for s in order:
        after = list(s['after'])
        for unit, loop in sorted(_touches(s, shared, owner).items()):
            prev = last.get(unit)
            if s['kind'] == 'move' and on[unit] != loop:
                sel = dict(name="select %s for '%s'" % (loop, s['name']), device=s['device'], kind='select',
                           goal=dict(unit=unit, loop=loop), after=list(s['after']) + ([prev] if prev and prev not in s['after'] else []))
                out.append(sel)
                after.append(sel['name'])
            elif prev and prev not in after:
                after.append(prev)
            on[unit], last[unit] = loop, s['name']
        out.append(dict(s, after=after))
    return plan(out)


def not_engaged(step, shared):
    """Words for each loop of a MOVE step whose shared drive unit is not taking commands on it now ([] = none): such
    a move would be refused by the gateway and never end, so whoever runs the plan stops the step instead."""
    shared, owner = _shared(shared)
    if step.get('kind', 'move') != 'move':
        return []
    return ["%s is locked: drive unit '%s' is %s" % (loop, owner[loop], 'on ' + shared[owner[loop]]['takes_commands']
                                                     if shared[owner[loop]].get('takes_commands') else 'taking commands on no joint')
            for loop in sorted(step['goal']) if loop in owner and shared[owner[loop]].get('takes_commands') != loop]


def before(steps):
    """{step: every step that is over before it starts} (its `after`, followed through). steps: plan()'s."""
    by = {s['name']: s for s in steps}
    memo = {}

    def anc(n):
        if n not in memo:
            memo[n] = set()
            for a in by[n]['after']:
                memo[n] |= {a} | anc(a)
        return memo[n]
    return {n: anc(n) for n in by}


def races(steps):
    """Shared places that two devices may ask for with nothing in the plan saying who is first: two steps on different
    devices that take the same place, neither after the other. The first to be ready gets it, which is a matter of
    TIME; a plan tried on paper and the same plan in the world may then go different ways (another device waits,
    and with more than one place another step may be stuck). Not a mistake in itself: told, so that nobody reads one
    order off the paper. -> [dict(place, a, b)] (a before b in the plan's order)."""
    bf, out = before(steps), []
    for i, x in enumerate(steps):
        for y in steps[i + 1:]:
            if x['device'] != y['device'] and x['name'] not in bf[y['name']] and y['name'] not in bf[x['name']]:
                out += [dict(place=p, a=x['name'], b=y['name']) for p in x['takes'] if p in y['takes']]
    return out


class Orchestrator:
    """The plan's state as it is carried out."""

    def __init__(self, steps, on_stop, held=None):
        """held: {shared place: device} as an earlier run of the plan left it (its outcome's `held`), for a plan resumed."""
        if on_stop not in ON_STOP:
            raise ValueError('state on_stop: %s' % ' or '.join(ON_STOP))
        self.steps, self.on_stop = plan(steps), on_stop
        self.state = {s['name']: 'waiting' for s in self.steps}
        self.why, self.log = {}, []
        self.held = dict(held or {})        # name of a shared place -> the device that holds it

    def _step(self, name):
        s = next((x for x in self.steps if x['name'] == name), None)
        if s is None:
            raise ValueError("no step named '%s'" % name)
        return s

    def ready(self):
        """The steps to start now, in the plan's order: waiting, everything they come after done, their device not
        running a step (and not given one earlier in this same answer)."""
        busy = {s['device'] for s in self.steps if self.state[s['name']] == 'running'}
        out, asked = [], {}
        for s in self.steps:
            if self.state[s['name']] != 'waiting' or s['device'] in busy:
                continue
            if all(self.state[a] == 'done' for a in s['after']) and not self._held_by_other(s, asked):
                out.append(s)
                busy.add(s['device'])
                for r in s['takes']:
                    asked[r] = s['device']
        return out

    def wrong(self, name):
        """'' or why step `name` must not be started as things stand: it frees a shared place its device will not hold
        when it ends (a device's holdings change only with its own steps, so this is known when the step starts).
        Whoever runs the plan asks this before telling the device, and stops the step as refused: a plan's mistake
        is found before anything moves, not when the step is done and `finished` cannot free."""
        s = self._step(name)
        for r in s['frees']:
            if r not in s['takes'] and self.held.get(r) != s['device']:
                return "it frees '%s', which device '%s' does not hold (%s)" % (
                    r, s['device'], "'%s' holds it" % self.held[r] if r in self.held else 'nobody does')
        return ''

    def _held_by_other(self, s, asked=None):
        """The names step s takes that another device holds (or was given earlier in the same answer) -> {name: device}."""
        own = dict(self.held, **(asked or {}))
        return {r: own[r] for r in s['takes'] if r in own and own[r] != s['device']}

    def started(self, name):
        s = self._step(name)
        if s not in self.ready():
            raise ValueError("step '%s' is not ready to start (it is %s)" % (name, self.state[name]))
        self.state[name] = 'running'
        for r in s['takes']:
            self.held[r] = s['device']
        self.log.append((name, 'started', ''))

    def finished(self, name):
        s = self._step(name)
        if self.state[name] != 'running':
            raise ValueError("step '%s' is not running (it is %s)" % (name, self.state[name]))
        for r in s['frees']:
            if self.held.get(r) != s['device']:
                raise ValueError("step '%s' frees '%s', which device '%s' does not hold (%s)" % (
                    name, r, s['device'], "'%s' holds it" % self.held[r] if r in self.held else 'nobody does'))
            del self.held[r]
        self.state[name] = 'done'
        self.log.append((name, 'done', ''))

    def stopped(self, name, why):
        """A running step was stopped (its device's shield did not pass). -> the steps the caller must now halt
        (running steps on other devices, under halt_all)."""
        if self.state[self._step(name)['name']] != 'running':
            raise ValueError("step '%s' is not running (it is %s)" % (name, self.state[name]))
        return self._stop(name, why)

    def refused(self, name, why):
        """A step that was ready is refused BEFORE it is started (its device barred, or the plan's own mistake, `wrong`):
        it is stopped having taken no shared place. -> the steps the caller must now halt, as `stopped`."""
        if self._step(name) not in self.ready():
            raise ValueError("step '%s' is not ready to start (it is %s)" % (name, self.state[name]))
        return self._stop(name, why)

    def _stop(self, name, why):
        device = self._step(name)['device']
        self.state[name], self.why[name] = 'stopped', why
        self.log.append((name, 'stopped', why))
        to_halt = []
        if self.on_stop == 'halt_all':
            for s in self.steps:
                n = s['name']
                if self.state[n] == 'running':
                    self.state[n], self.why[n] = 'halted', "halted with the plan: '%s' stopped" % name
                    self.log.append((n, 'halted', self.why[n]))
                    to_halt.append(s)
                elif self.state[n] == 'waiting':
                    self.state[n], self.why[n] = 'blocked', "the plan halted: '%s' stopped" % name
        else:
            grew = True
            while grew:                                    # everything that comes after a stopped or blocked step
                grew = False
                for s in self.steps:
                    n = s['name']
                    if self.state[n] != 'waiting':
                        continue
                    cause = next((a for a in s['after'] if self.state[a] in ('stopped', 'blocked')), None)
                    if cause is not None:
                        self.state[n], self.why[n] = 'blocked', "it comes after '%s', which %s" % (
                            cause, 'stopped' if self.state[cause] == 'stopped' else 'is blocked')
                        grew = True
                    elif s['device'] == device:
                        # the device's own later steps, even where the plan does not say they come after: a device whose
                        # step stopped is not where the plan thinks it is, and is given nothing more
                        self.state[n], self.why[n] = 'blocked', "its device '%s' stopped at '%s'" % (device, name)
                        grew = True
        return to_halt

    def outcome(self):
        """-> dict(over, complete, done, stopped {step: why}, blocked {step: why}, halted {step: why}, running,
        waiting, held {shared place: device}, stuck {step: why it can never start}). over: nothing is running and
        nothing can start. complete: every step is done."""
        of = lambda st: [s['name'] for s in self.steps if self.state[s['name']] == st]
        running, waiting = of('running'), of('waiting')
        stuck = {}
        if not running and not self.ready():
            for s in self.steps:
                if self.state[s['name']] == 'waiting' and all(self.state[a] == 'done' for a in s['after']):
                    by = self._held_by_other(s)
                    if by:
                        stuck[s['name']] = '; '.join("it takes '%s', which device '%s' holds and no step still to come frees" % (r, d)
                                                     for r, d in sorted(by.items()))
        return dict(over=not running and not self.ready(), complete=all(v == 'done' for v in self.state.values()),
                    held=dict(self.held), stuck=stuck,
                    done=of('done'), stopped={n: self.why[n] for n in of('stopped')},
                    blocked={n: self.why[n] for n in of('blocked')}, halted={n: self.why[n] for n in of('halted')},
                    running=running, waiting=waiting)
