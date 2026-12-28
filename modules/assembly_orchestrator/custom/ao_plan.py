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

Pure bookkeeping: no clock, no devices. Whoever runs it calls ready() / started() / finished() / stopped().
"""

ON_STOP = ('halt_all', 'continue_independent')
STATES = ('waiting', 'running', 'done', 'stopped', 'blocked', 'halted')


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
        names.add(name)
        out.append(dict(name=name, device=s['device'], goal=dict(s['goal']), after=list(s.get('after') or [])))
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


class Orchestrator:
    """The plan's state as it is carried out."""

    def __init__(self, steps, on_stop):
        if on_stop not in ON_STOP:
            raise ValueError('state on_stop: %s' % ' or '.join(ON_STOP))
        self.steps, self.on_stop = plan(steps), on_stop
        self.state = {s['name']: 'waiting' for s in self.steps}
        self.why, self.log = {}, []

    def _step(self, name):
        s = next((x for x in self.steps if x['name'] == name), None)
        if s is None:
            raise ValueError("no step named '%s'" % name)
        return s

    def ready(self):
        """The steps to start now, in the plan's order: waiting, everything they come after done, their device not
        running a step (and not given one earlier in this same answer)."""
        busy = {s['device'] for s in self.steps if self.state[s['name']] == 'running'}
        out = []
        for s in self.steps:
            if self.state[s['name']] != 'waiting' or s['device'] in busy:
                continue
            if all(self.state[a] == 'done' for a in s['after']):
                out.append(s)
                busy.add(s['device'])
        return out

    def started(self, name):
        s = self._step(name)
        if s not in self.ready():
            raise ValueError("step '%s' is not ready to start (it is %s)" % (name, self.state[name]))
        self.state[name] = 'running'
        self.log.append((name, 'started', ''))

    def finished(self, name):
        if self.state[self._step(name)['name']] != 'running':
            raise ValueError("step '%s' is not running (it is %s)" % (name, self.state[name]))
        self.state[name] = 'done'
        self.log.append((name, 'done', ''))

    def stopped(self, name, why):
        """A running step was stopped (its device's shield did not pass). -> the steps the caller must now halt
        (running steps on other devices, under halt_all)."""
        if self.state[self._step(name)['name']] != 'running':
            raise ValueError("step '%s' is not running (it is %s)" % (name, self.state[name]))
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
                    if self.state[n] == 'waiting':
                        cause = next((a for a in s['after'] if self.state[a] in ('stopped', 'blocked')), None)
                        if cause is not None:
                            self.state[n], self.why[n] = 'blocked', "it comes after '%s', which %s" % (
                                cause, 'stopped' if self.state[cause] == 'stopped' else 'is blocked')
                            grew = True
        return to_halt

    def outcome(self):
        """-> dict(over, complete, done, stopped {step: why}, blocked {step: why}, halted {step: why}, running,
        waiting). over: nothing is running and nothing can start. complete: every step is done."""
        of = lambda st: [s['name'] for s in self.steps if self.state[s['name']] == st]
        running, waiting = of('running'), of('waiting')
        return dict(over=not running and not self.ready(), complete=all(v == 'done' for v in self.state.values()),
                    done=of('done'), stopped={n: self.why[n] for n in of('stopped')},
                    blocked={n: self.why[n] for n in of('blocked')}, halted={n: self.why[n] for n in of('halted')},
                    running=running, waiting=waiting)
