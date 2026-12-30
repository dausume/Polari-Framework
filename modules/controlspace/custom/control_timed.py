"""
@module controlspace.custom.control_timed

A SIMPLE LOOP THAT TAKES TIME THE WAY ITS REAL IMPLEMENTATION DOES (cs-14): the loop the simplified simulation side
runs per joint. Its controllers are the plain reference ones (control_sim.Controller); what makes it like the real
board is only timing, read from a ControlTimingProfile (control_timing):

  - every period's output takes effect one `step` time after the period began (and a step that does not fit its period
    is an OVERRUN: the output of that period is not applied, the last one stays);
  - a change of program with the loop on goes through the CORE: after a `use-core` time the core holds where the joint
    stands, after the `load` (or `select`) and `use-program` times the new program starts from rest, holding;
  - THE STEADY LOAD IS CARRIED over every change of source, as the firmware does it (cs-15, ctl_app.c): the integral part
    of the outgoing controller's output is added to the carry, and the drive is the incoming controller's output plus
    the carry, inside the drive's full scale. The carry is 0 from off and after a restart;
  - after a restart nothing is driven for the `restart-drive` time (reset to the holding loop's first drive; NOT
    `restart-hold`, which runs to the first report and is about ten periods longer), then the loop holds on its core, or stays off, as
    the profiled build states.

The times are drawn once per simulation (control_timing.draw: n samples of every timing, the shortest and the longest
among them, redrawn for each seed) and used in turn. This is randomization for training across runs, not a model of the
chip (Dustin 2026-12-29).

The caller owns time: advance(t, measurement) is called at every step of its world with the world's time, and returns
the output that is in effect. A time that falls between two steps takes effect at the next step, so the world's time
step is the resolution of every delay here.

Not timed: a setpoint or enable command (no profile action covers a command's own latency), the sensor's conversion,
the report. Stated, not hidden: command() takes effect at once.

@consumers controlspace selftests (control_timed_selftest, control_timed_mujoco_selftest); the simplified arm scenes
"""
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST
from controlspace.custom import control_timing as TM

NONE, PROGRAM, CORE = 'none', 'program', 'core'


class TimedLoop:
    def __init__(self, profile, design, core, setpoint_node, measurement_node, actuator, step_of, core_step_of, n_samples, seed, drive_full):
        """profile: a control_timing profile. design, core: control_sim.design_specs(...) of the program and of the
        compiled core; both use the same three node names. step_of / core_step_of: which of the profile's step timings
        stands for each, as (profiled design, form): the profile times the designs that were profiled, and the caller
        says which one this design is taken to cost like. n_samples, seed: this simulation's draw. drive_full: the
        drive's full scale in the output's unit (the output with its carry is kept inside +- it)."""
        if drive_full is None or not drive_full > 0:
            raise ValueError('state drive_full: the drive\'s full scale in the output\'s unit')
        self.drive_full, self.carry = float(drive_full), 0.0
        self.p = profile
        self.sp, self.y, self.act = setpoint_node, measurement_node, actuator
        self.at_restart = profile['implementation'].get('at_restart')
        if self.at_restart not in ('off', 'hold'):
            raise ValueError("timing profile '%s': its implementation does not state at_restart (off | hold)" % profile['name'])
        self.draws = TM.draw(profile, n_samples, seed)
        self.used = {}
        self._steps = {PROGRAM: tuple(step_of), CORE: tuple(core_step_of)}
        for src in (PROGRAM, CORE):
            TM.seconds(profile, 'step', *self._steps[src])          # refused here if the profile has no such timing
        TM.seconds(profile, 'restart-drive')
        self.core_design = core
        self.core = CS.Controller(core)
        self.design, self.ctl = None, None
        self._program(design)
        self.source, self.enable, self.setpoint = PROGRAM, False, 0.0
        self.output, self.measurement = 0.0, None
        self.next_period, self.pending, self.events = None, [], []
        self.overruns, self.periods, self.swapping, self.down_until = 0, 0, False, None
        self.log = []                   # (time, what happened)
        self.applied = []               # (period began, output took effect) for every period whose output was applied

    # ---- the draw
    def take(self, action, design='', form=''):
        """The next of this simulation's samples of a timing (they are used in turn, then again from the first)."""
        key = (action, design, form)
        if key not in self.draws:
            TM.seconds(self.p, action, design, form)              # raises with the reason (not measured / no such timing)
        i = self.used.get(key, 0)
        self.used[key] = i + 1
        return self.draws[key][i % len(self.draws[key])]

    def _program(self, design):
        self.design, self.ctl = design, CS.Controller(design)

    def _limits(self):
        return ST.setpoint_limits(self.core_design if self.source == CORE else self.design)

    def _active(self):
        return self.core if self.source == CORE else self.ctl

    def _take_carry(self):
        """The steady load as the outgoing controller knew it: its carry plus its own integral part."""
        t = 0.0
        if self.enable and self.source != NONE:
            t = self.carry + self._active().integral_out(self.act)
            t = max(-self.drive_full, min(self.drive_full, t))
        self.carry = t

    def _hold(self, t):
        if self.measurement is not None:
            self.setpoint = self.measurement
        self.next_period = t

    # ---- commands (not timed)
    def command(self, setpoint=None, enable=None, load=None):
        """A setpoint and / or enable, taken at once -> 'applied' | 'rejected-invalid' | 'rejected-busy'.
        load (cs-22, as the firmware takes it: only with enable on, inside the drive's full scale): the loop is started
        from rest carrying just that, standing where the joint was last read unless a setpoint is given."""
        if self.source == NONE or self.down_until is not None:
            return 'rejected-invalid'
        if load is not None and (not enable or not abs(load) <= self.drive_full or self.measurement is None):
            return 'rejected-invalid'
        if setpoint is not None:
            lo, hi = self._limits()
            if not abs(setpoint) < float('inf') or (lo is not None and setpoint < lo) or (hi is not None and setpoint > hi):
                return 'rejected-invalid'
            self.setpoint = float(setpoint)
        if enable is not None:
            if enable and (load is not None or not self.enable):
                self._active().reset()
                self.carry = 0.0 if load is None else float(load)
                if load is not None:
                    self.pending = []
                    if setpoint is None:
                        self.setpoint = self.measurement
                    self.output = self.carry
            if not enable or not self.enable or load is not None:
                # a loop switched off, or started (again): no period is under way, the next begins when it next runs. A caller
                # that does not advance a loop while it is off (a spindle that is not running) would otherwise find the period
                # of its last run still pending
                self.next_period = None
            self.enable = bool(enable)
            if not self.enable:
                self.output, self.pending = 0.0, []
        return 'applied'

    # ---- timed actions
    def swap(self, t, design, via, load_of=None):
        """Change the program with the loop on, through the core. via 'load' | 'select'; load_of: which of the profile's
        load timings stands for this design (via 'load'). -> [(time, what)] as it will happen."""
        if self.swapping:
            raise ValueError('a swap is already under way')
        if self.down_until is not None or self.source == NONE:
            raise ValueError('the loop is not up: nothing to swap')
        if via not in TM.VIAS:
            raise ValueError('swap: via %r, one of %s' % (via, ', '.join(TM.VIAS)))
        if via == 'load' and not load_of:
            raise ValueError('swap over the link: state load_of (which profiled load this design is taken to cost like)')
        t1 = t + self.take('use-core')
        t2 = t1 + (self.take('load', load_of) if via == 'load' else self.take('select'))
        t3 = t2 + self.take('use-program')
        self.swapping = True
        self.events += [(t1, 'to-core', None), (t3, 'to-program', design)]
        self.events.sort(key=lambda e: e[0])
        plan = [(t, 'asked'), (t1, 'on the core: holding'), (t2, 'program on the board'), (t3, "on program '%s': from rest, holding" % design['name'])]
        self.log.append((t, 'swap asked to %s via %s' % (design['name'], via)))
        return plan

    def restart(self, t):
        """The board restarts at t: nothing is driven until the restart-drive time has passed (the profile's measured
        time from the reset to the holding loop's first drive)."""
        self.output, self.pending, self.events, self.swapping = 0.0, [], [], False
        self.source, self.enable, self.carry = NONE, False, 0.0
        self.down_until = t + self.take('restart-drive')
        self.log.append((t, 'restart'))
        return self.down_until

    # ---- time
    def advance(self, t, measurement):
        """The world is at time t and the sensor reads `measurement`. -> the output in effect now."""
        self.measurement = float(measurement)
        if self.down_until is not None and t >= self.down_until - 1e-12:
            self.down_until = None
            if self.at_restart == 'hold':
                self.core.reset()
                self.source, self.enable = CORE, True
                self._hold(t)
                self.log.append((t, 'up: holding on the core'))
            else:
                self.log.append((t, 'up: off, no controller'))
        while self.events and self.events[0][0] <= t + 1e-12:
            _te, what, arg = self.events.pop(0)
            self.pending = []
            self._take_carry()
            if what == 'to-core':
                self.core.reset()
                self.source = CORE
                self.log.append((t, 'on the core'))
            else:
                self._program(arg)
                self.source, self.swapping = PROGRAM, False
                self.log.append((t, "on program '%s'" % arg['name']))
            self._hold(t)
        if self.source == NONE or not self.enable or self.down_until is not None:
            self.output = 0.0
            self.next_period = None         # a loop that is not running has no period under way: its next begins when it runs again
            return self.output
        if self.next_period is None:
            self.next_period = t
        if t >= self.next_period - 1e-12:
            ctl = self._active()
            if t > self.next_period + ctl.dt * (1 + 1e-9):
                raise ValueError('TimedLoop: the world stepped past a whole period of the loop (%g s late for a period of %g s): step the '
                                 'world no longer than the period, or the loop runs fewer periods than its board would' % (t - self.next_period, ctl.dt))
            began = self.next_period
            self.next_period = began + ctl.dt
            self.periods += 1
            u = ctl.step({self.sp: self.setpoint, self.y: self.measurement})[self.act] + self.carry
            u = max(-self.drive_full, min(self.drive_full, u))
            cost = self.take('step', *self._steps[self.source])
            if cost >= ctl.dt:
                self.overruns += 1                        # the step did not fit its period: this output is not applied
            else:
                self.pending.append((began + cost, began, u))
        while self.pending and self.pending[0][0] <= t + 1e-12:
            _due, began, u = self.pending.pop(0)
            self.output = u
            self.applied.append((began, t))
        return self.output
