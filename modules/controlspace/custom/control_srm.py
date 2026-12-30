"""
@module controlspace.custom.control_srm

cs-8 (CONTROL_SPACE_PLAN), second part: the motors module's SRM SPEED LOOP re-expressed as a control design, so the
loop that module wrote in code is a design like any other: tried, tuned, compiled to fixed point, bound to a board.

The loop in motors.custom.axf_srm_transient.run (the source of every number here):
    I_ref = kp (w_cmd - w) + integral,   kp = I_rated / (kp_frac w_cmd),   d integral / dt = kp ki_per_s (w_cmd - w)
    held to 0 .. the card's continuous-safe current for the present speed; the integral is not advanced while the
    output is saturated in the error's direction.
As a design: setpoint (rad/s) - measurement (rad/s) -> pid(kp, ki = kp ki_per_s, kd 0, out 0 .. I_rated) -> output
(A). The pid's second input is the machine's current cap for the present speed, so the design's anti-windup sees
the same limit the motors loop does. ONE thing differs, and it is stated on every run rather than hidden: a design
runs at a fixed PERIOD and holds its output between periods, while the motors loop is evaluated at every
integration step of the machine (20 us or less).

`cap_input=False` gives the loop WITHOUT that input (its only limit the rated current), kept so the cost of not
knowing the moving cap can be measured.

Pure: numbers in, node specs and a callable out. motors is imported by the caller, never here.
"""
import math

RULE_SOURCE = ('motors.custom.axf_srm_transient.run: kp = I_rated / (kp_frac w_cmd), integral rate kp ki_per_s, '
               'defaults kp_frac 0.1 and ki_per_s 4.0 1/s')


def _pos(what, v):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
        raise ValueError('%s: %r is not a number above 0' % (what, v))
    return float(v)


def speed_pi_gains(rated_current_a, speed_cmd_rad_s, kp_frac, ki_per_s):
    """The motors module's rule for its speed PI -> dict(kp A s/rad, ki A/rad). Every argument is stated: the rule's
    own defaults live in the motors module and are passed in by the caller, not repeated here as defaults."""
    i, w = _pos('rated_current_a', rated_current_a), _pos('speed_cmd_rad_s', speed_cmd_rad_s)
    kp = i / (_pos('kp_frac', kp_frac) * w)
    return dict(kp=kp, ki=kp * _pos('ki_per_s', ki_per_s))


def speed_loop_nodes(rated_current_a, speed_max_rad_s, gains, cap_input):
    """The speed loop as design nodes: [(short name, kind, params, inputs)]. cap_input (stated): True = the
    machine's present current cap is an input (`cap`) and limits the pid; False = the rated current only."""
    if cap_input not in (True, False):
        raise ValueError('state cap_input: true (the present current cap is an input) or false')
    i = _pos('rated_current_a', rated_current_a)
    return [('sp', 'setpoint', dict(lo=0.0, hi=_pos('speed_max_rad_s', speed_max_rad_s), unit='rad/s'), []),
            ('w', 'measurement', dict(unit='rad/s'), [])] + \
        ([('cap', 'feedforward', dict(unit='A'), [])] if cap_input else []) + \
        [('err', 'sum', dict(signs=[1, -1]), ['sp', 'w']),
         ('pi', 'pid', dict(kp=gains['kp'], ki=gains['ki'], kd=0.0, out_min=0.0, out_max=i),
          ['err', 'cap'] if cap_input else ['err']),
         ('out', 'output', dict(actuator='phase_current', unit='A'), ['pi'])]


class SampledLoop:
    """A design as a function of time for a control-plant that steps on its own, finer, clock: the controller runs once per
    period and its output is HELD until the next (what a board does). Call it as (t, measurement, *more): `more`
    are the values of the nodes named in `more_nodes`, in that order (a limit, a feedforward); values the control-plant
    passes beyond those are not read. A period the control-plant stepped past is counted in `missed`."""

    def __init__(self, controller, setpoint_node, measurement_node, actuator, setpoint, more_nodes=()):
        self.c, self.sp, self.y, self.act, self.setpoint = controller, setpoint_node, measurement_node, actuator, setpoint
        self.more = tuple(more_nodes)
        self.c.reset()
        self.next_t, self.u, self.steps, self.missed = 0.0, None, 0, 0

    def __call__(self, t, measurement, *more):
        if self.u is None or t >= self.next_t:
            ins = {self.sp: self.setpoint, self.y: measurement}
            ins.update(zip(self.more, more))
            self.u = self.c.step(ins)[self.act]
            self.steps += 1
            self.next_t += self.c.dt
            while self.next_t <= t:                 # the plant jumped past whole periods: they were MISSED, not
                self.next_t += self.c.dt            # made up by stepping again on the same measurement
                self.missed += 1
        return self.u
