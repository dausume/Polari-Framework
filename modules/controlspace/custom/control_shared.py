"""
@module controlspace.custom.control_shared

ONE DRIVE UNIT SHARED BY SEVERAL JOINTS (Dustin 2026-12-28): a selector connects the unit to one joint at a time,
and every other joint is held by a lock of its own. Here is the part a controller owns: which joint is ENGAGED,
which are LOCKED, that a loop takes commands only while its joint is engaged, and the one order a change of joint
is done in, each step waited for:

    lock the joint the unit is on (the unit still holding it)  ->  confirmed locked
    unload the unit (loop off, DISABLE acknowledged)           ->  disengage, confirmed
    align to the next joint, engage                            ->  confirmed engaged
    the unit takes that joint's load (loop on, holding where the joint IS)
    release its lock                                           ->  confirmed open; the loop takes commands

A step not confirmed within the stated number of periods ends the change in a FAULT, in the safest place that step
allows: while the unit is still loaded on a joint it goes on holding it; after that every loop is off. Every lock is
asked to close either way. In steady state a selector report that disagrees with what was commanded (a lock found open,
the unit found on another joint) is a fault too. A fault is cleared by a person, never by itself.

A joint is never left with its lock open and nothing holding it: when the loop of the engaged joint goes off (switched
off, a stop from above, a fault, the unit lost), its lock is closed at once and the joint is taken up again only by
asking for it (the unit takes the load where the joint stands, then the lock opens). facts()['takes_commands'] names
the one joint that is engaged, loaded and unlocked, or ''.

The selector is anything with act(action, loop) and report() -> dict(locked {loop: bool}, engaged loop or '',
aligned loop or ''). SimSelector is one for the twin. Not here: the selector's and locks' real wire (there is none
yet), and a twin in which one unit physically moves two joints (each loop still has its own simulated unit).
"""
ACTIONS = ('lock', 'release-lock', 'engage', 'disengage', 'align')


def _count(what, v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise ValueError('%s: state a whole number of periods, 1 or more' % what)
    return v


class SimSelector:
    """A selector and its locks for the twin: each action takes `delay` periods; `stuck` is a set of
    (action, loop) that never happen (a jammed fork, a lock that does not close)."""

    def __init__(self, loops, delay=2):
        self.locked, self.engaged, self.aligned = {l: True for l in loops}, '', ''
        self.delay, self.stuck, self._due, self.log = _count('delay', delay), set(), [], []

    def act(self, action, loop):
        if action not in ACTIONS or loop not in self.locked:
            raise ValueError('selector: %r on %r is not something it does' % (action, loop))
        self.log.append((action, loop))
        if (action, loop) not in self.stuck:
            self._due.append([self.delay, action, loop])

    def tick(self):
        for d in self._due:
            d[0] -= 1
        for _n, action, loop in [d for d in self._due if d[0] <= 0]:
            if action == 'lock':
                self.locked[loop] = True
            elif action == 'release-lock':
                self.locked[loop] = False
            elif action == 'engage':
                self.engaged = loop
            elif action == 'disengage':
                self.engaged, self.aligned = '', ''
            else:
                self.aligned = loop
        self._due = [d for d in self._due if d[0] > 0]

    def report(self):
        return dict(locked=dict(self.locked), engaged=self.engaged, aligned=self.aligned)


class SharedUnit:
    """links: {loop name: DriveUnitLink}, the loops of the joints sharing the unit. settle: {loop: how close its
    measurement must be to its setpoint, for `settle_periods` periods running, before the unit may leave it while
    enabled}. confirm_periods: how long a step is waited for. All stated."""

    def __init__(self, name, links, selector, settle, settle_periods, confirm_periods):
        if len(links) < 2:
            raise ValueError("shared unit '%s': one joint is not shared" % name)
        missing = sorted(set(links) - set(settle or {}))
        if missing:
            raise ValueError("shared unit '%s': settle is not stated for: %s" % (name, ', '.join(missing)))
        self.name, self.links, self.selector = name, dict(links), selector
        self.settle = {l: float(settle[l]) for l in links}
        self.settle_periods, self.confirm_periods = _count('settle_periods', settle_periods), _count('confirm_periods', confirm_periods)
        self.on, self.phase, self.why, self.shifts = '', 'steady', '', 0
        self._steps, self._issued, self._waited, self._settled, self._to, self._changes = [], False, 0, 0, '', False
        for l, ln in self.links.items():
            ln.hold('locked: drive unit %s is not connected to this joint' % name)
        r = selector.report()
        if r['engaged'] or not all(r['locked'].get(l) for l in links):
            self._fault('at start the selector reports the unit on %r and locks %r: every joint must be locked and the '
                        'unit on none' % (r['engaged'], r['locked']))

    # ---- asking
    def request(self, loop):
        if loop not in self.links:
            return dict(ok=False, why="'%s' is not a joint of shared unit '%s'" % (loop, self.name))
        if self.phase != 'steady':
            return dict(ok=False, why='shared unit %s: %s' % (self.name, self.why or 'a change of joint is under way'))
        if loop == self.on and not self.links[loop].held:
            return dict(ok=True, why='already on %s' % loop)
        if loop == self.on:                # engaged but locked (after a cleared fault): only the last two steps
            steps = [('hold-with-unit', loop), ('release-lock', loop)]
        else:
            if self.on:
                ln = self.links[self.on]
                if ln.state['enable'] and self._settled < self.settle_periods:
                    return dict(ok=False, why='%s is still moving: it must rest at its setpoint before the unit leaves it' % self.on)
            steps = [('lock', self.on), ('confirm-locked', self.on), ('unload-unit', self.on), ('disengage', self.on)] if self.on else []
            steps += [('align', loop), ('engage', loop), ('confirm-engaged', loop), ('hold-with-unit', loop), ('release-lock', loop)]
        self._steps, self._issued, self._waited, self._to, self.phase = steps, False, 0, loop, 'shifting'
        self._changes = loop != self.on
        self.why = 'changing from %s to %s' % (self.on or 'no joint', loop) if self._changes else 'taking %s up again' % loop
        if self.on and self.on != loop:    # no command reaches the old joint from here on; it goes on holding
            self.links[self.on].hold('shared unit %s is leaving this joint' % self.name, keep_enabled=True)
        return dict(ok=True, why=self.why)

    # ---- every period, after the links have ticked
    def tick(self):
        r = self.selector.report()
        if self.phase == 'fault':
            return
        if self.phase == 'steady':
            ln = self.links.get(self.on)
            near = ln is not None and ln.state['enable'] and abs(ln.state['error']) <= self.settle[self.on]
            self._settled = self._settled + 1 if near else 0
            open_ = sorted(l for l in self.links if (l != self.on or self.links[l].held) and not r['locked'].get(l))
            if open_:
                return self._fault('the lock of %s is reported open while the unit is %s' % (', '.join(open_), 'on ' + self.on if self.on else 'on no joint'))
            if r['engaged'] != self.on:
                return self._fault('the selector reports the unit on %r; it was left on %r' % (r['engaged'], self.on))
            if ln is not None and not ln.held and (not ln.state['enable'] or ln.fault):
                # the unit has stopped holding the joint it is on (switched off, a stop, a fault, the unit lost) while
                # that joint's lock is open: close the lock. The joint is taken up again by asking for it.
                ln.hold('locked: drive unit %s stopped holding this joint (its loop went off); ask for the joint again' % self.name)
                self._steps, self._issued, self._waited, self._to = [('lock', self.on), ('confirm-locked', self.on)], False, 0, self.on
                self.phase, self.why = 'shifting', 'locking %s: its loop is off' % self.on
            return
        what, loop = self._steps[0]
        ln = self.links[loop]
        if not self._issued:
            self._issued, self._waited = True, 0
            if what in ('lock', 'disengage', 'align', 'engage', 'release-lock'):
                self.selector.act(what, loop)
            elif what == 'unload-unit':
                ln.hold('locked: drive unit %s is not connected to this joint' % self.name)
            elif what == 'hold-with-unit':
                lo, hi = ln.limits
                y = ln.state['measurement']
                if ln.fault or ln.phase != 'ready' or ln.position_unknown or not lo <= y <= hi:
                    return self._fault('the loop of %s cannot take its load (fault, offline, position unknown, or it '
                                       'stands at %r outside its travel)' % (loop, y))
                ln.state = dict(ln.state, setpoint=y, error=0.0, enable=True)
        done = (what == 'lock' or (what == 'confirm-locked' and r['locked'].get(loop))
                or (what == 'unload-unit' and not ln.state['enable'] and not ln._was_enabled and ln.disable_acked)
                or (what == 'disengage' and r['engaged'] == '')
                or (what == 'align' and r['aligned'] == loop)
                or what == 'engage' or (what == 'confirm-engaged' and r['engaged'] == loop)
                or (what == 'hold-with-unit' and ln.state['enable'] and ln._was_enabled and not ln.fault)
                or (what == 'release-lock' and r['locked'].get(loop) is False))
        if not done:
            self._waited += 1
            if self._waited > self.confirm_periods:
                self._fault("'%s' of %s was not confirmed in %d periods" % (what, loop, self.confirm_periods))
            return
        self._steps.pop(0)
        self._issued = False
        if what == 'disengage':
            self.on = ''
        elif what == 'confirm-engaged':
            self.on = loop
        if not self._steps:
            if what == 'release-lock':     # a change of joint is complete (not: a joint locked because its loop went off)
                self.links[loop].release()
                self.shifts += 1 if self._changes else 0
            self.phase, self.why, self._settled = 'steady', '', 0

    def _fault(self, why):
        """Stop in the safest place the moment allows, and say why."""
        step = self._steps[0][0] if self._steps else ''
        # while the unit is still on a joint and loaded (steady, or a change not yet past locking the old joint) it
        # goes on holding that joint; every lock, that joint's too, is asked to close
        holding = self.phase == 'steady' or (self.phase == 'shifting' and step in ('lock', 'confirm-locked'))
        self.phase, self.why, self._steps = 'fault', why, []
        for l, ln in self.links.items():
            ln.hold('shared unit %s fault: %s' % (self.name, why), keep_enabled=holding and l == self.on)
            self.selector.act('lock', l)

    def clear_fault(self):
        """A person's act, after looking: the selector must report every joint locked. The unit is then on the joint
        the selector reports, or on none."""
        r = self.selector.report()
        if self.phase != 'fault':
            return dict(ok=True, why='no fault')
        if not all(r['locked'].get(l) for l in self.links):
            return dict(ok=False, why='not every joint is reported locked: %r' % (r['locked'],))
        self.on = r['engaged'] if r['engaged'] in self.links else ''
        self.phase, self.why, self._settled = 'steady', '', 0
        for l, ln in self.links.items():
            ln.hold('locked: drive unit %s is not connected to this joint' % self.name)
        return dict(ok=True, why='cleared; the unit is on %s, every joint locked' % (self.on or 'no joint'))

    def facts(self):
        r = self.selector.report()
        takes = self.on if self.phase == 'steady' and self.on and not self.links[self.on].held else ''
        return dict(name=self.name, on=self.on, takes_commands=takes, phase=self.phase, why=self.why, shifts=self.shifts,
                    loops=sorted(self.links),
                    step=self._steps[0] if self._steps else None, locked=r['locked'], engaged=r['engaged'],
                    held={l: ln.held for l, ln in sorted(self.links.items())})
