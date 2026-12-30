"""Selftest of the SRM speed loop as a control design (cs-8, second part): the loop the motors module wrote in code,
re-expressed as a design and run in the same machine model in its place. Host only (numpy), about a minute.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_srm_selftest

The machine is the SYNTHETIC card of motors.axial_flux_selftest section 2p (linear inductance, no FEM): its numbers
are that selftest's, chosen there to exercise the time run, and describe no real motor.
"""
import inspect
import json
import math
import sys
from types import SimpleNamespace

import numpy as np

from controlspace.custom import control_sim as CS
from controlspace.custom import control_srm as SR
from motors.custom import axf_srm_transient as TR

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


CUR = [0.0, 0.5, 1.0, 1.5]
CARD = dict(rotor_segments=4, stator_teeth=6, phases=3, phase_resistance_ohm_hot=2.0, bus_v=24.0,
            rotor_inertia_g_cm2=500.0, valid_speed_max_rps=80.0, rated_current_a=1.5,
            curve=[dict(speed_rps=0.0, eddy_loss_w_est=0.0, hysteresis_loss_w=0.0),
                   dict(speed_rps=80.0, eddy_loss_w_est=1.0, hysteresis_loss_w=0.5)],
            checks=dict(currents_a=CUR, psi_aligned_wb=[0.015 * x for x in CUR], psi_unaligned_wb=[0.003 * x for x in CUR],
                        waveform=dict(points=[dict(speed_rps=0.0, on_deg=-34.0, off_deg=-4.0, i_ref_a=1.5),
                                              dict(speed_rps=70.0, on_deg=-34.0, off_deg=-10.0, i_ref_a=1.0)])))
S = TR.setup(CARD, math.radians(32), math.radians(36))
LOAD = dict(gear_ratio=4, gear_eff=0.9, load_torque_out_nm=0.01)
CMD_RPS = 20.0
W_CMD = 2 * math.pi * CMD_RPS
DEF = {k: v.default for k, v in inspect.signature(TR.run).parameters.items()}
GAINS = SR.speed_pi_gains(CARD['rated_current_a'], W_CMD, DEF['kp_frac'], DEF['ki_per_s'])


def manager(period_s, cap_input, name='srm-speed'):
    nodes = SR.speed_loop_nodes(CARD['rated_current_a'], 2 * math.pi * CARD['valid_speed_max_rps'], GAINS, cap_input)
    rows = {'%s:%s' % (name, n): SimpleNamespace(name=n, design_name=name, kind=k, params_json=json.dumps(p),
                                                 inputs_json=json.dumps(i)) for n, k, p, i in nodes}
    return SimpleNamespace(objectTables=dict(
        ControlDesign={name: SimpleNamespace(name=name, period_s=period_s, revision=1, frac_bits=None, report_every=None,
                                             control_plant_ref='', notes=SR.RULE_SOURCE, is_prior=False)},
        ControlNode=rows))


def spin(period_s=None, cap_input=True, t_end=3.0):
    """The machine to the command: with the motors module's own loop (period None) or with the design in its place."""
    loop = None
    if period_s is not None:
        design = CS.design_specs(manager(period_s, cap_input), 'srm-speed')
        loop = SR.SampledLoop(CS.Controller(design), 'sp', 'w', 'phase_current', W_CMD, ('cap',) if cap_input else ())
    sm, ser = TR.run(S, speed_cmd_rps=CMD_RPS, t_end_s=t_end, speed_loop=loop, **LOAD)
    return sm, ser, loop


# Every 'the same' below is within 1 % of the command: the band the motors run itself uses to say the command
# speed was reached (axf_srm_transient.run: abs(w - w_cmd) < 0.01 w_cmd).


def t_at(ser, frac):
    """First time the speed is at `frac` of the command."""
    i = int(np.argmax(ser['omega_rad_s'] >= frac * W_CMD))
    return float(ser['t_s'][i]) if ser['omega_rad_s'][i] >= frac * W_CMD else None


def apart(a, b):
    """Largest difference of two speed traces over the time both cover, rad/s."""
    t_end = min(a['t_s'][-1], b['t_s'][-1])
    grid = np.linspace(0.0, t_end, 4000)
    return float(np.max(np.abs(np.interp(grid, a['t_s'], a['omega_rad_s']) - np.interp(grid, b['t_s'], b['omega_rad_s']))))


check('the gains follow the motors module\'s own rule, read from its run() (kp_frac %g, ki_per_s %g): for the 1.5 A '
      'card commanded to %g rev/s, kp = 1.5 / (0.1 x %.2f rad/s) = %.5f A s/rad and ki = kp x 4 = %.5f A/rad'
      % (DEF['kp_frac'], DEF['ki_per_s'], CMD_RPS, W_CMD, GAINS['kp'], GAINS['ki']),
      abs(GAINS['kp'] - 1.5 / (0.1 * W_CMD)) < 1e-15 and abs(GAINS['ki'] - 4 * GAINS['kp']) < 1e-15
      and DEF['speed_loop'] is None)
try:
    SR.speed_pi_gains(1.5, 0.0, 0.1, 4.0)
    refused = False
except ValueError:
    refused = True
check('a rule asked for a speed command of 0 is refused (the gain would be infinite), not answered', refused)

own, own_ser, _ = spin()
fast, fast_ser, fast_loop = spin(5e-5)
slow, slow_ser, slow_loop = spin(1e-3)
t90 = {k: t_at(s_, 0.9) for k, s_ in (('own', own_ser), ('fast', fast_ser), ('slow', slow_ser))}
check('the motors module\'s loop, as before: %g rev/s reached (%s) in %.3f s, final %.3f rev/s, peak current %.3f A; '
      'the run says which loop drove it' % (CMD_RPS, own['reached'], own['t_reach_s'], own['final_speed_rps'], own['peak_current_a']),
      own['reached'] == 'command-speed' and 'speed PI' in own['control'] and 'from outside' in fast['control'])
check('the DESIGN in its place, at 20 kHz (50 us, held between periods): reaches the command too (final %.3f against '
      '%.3f rev/s), 90 %% of the command at %.4f s against %.4f s, the two speed traces never more than %.3f rad/s '
      'apart (%.2f %% of the command), peak current %.3f A, energy balance %.5f'
      % (fast['final_speed_rps'], own['final_speed_rps'], t90['fast'], t90['own'], apart(own_ser, fast_ser),
         100 * apart(own_ser, fast_ser) / W_CMD, fast['peak_current_a'], fast['energy_balance']),
      fast['reached'] == 'command-speed' and abs(fast['final_speed_rps'] - own['final_speed_rps']) < 0.01 * CMD_RPS
      and abs(t90['fast'] - t90['own']) < 0.01 * t90['own'] and apart(own_ser, fast_ser) < 0.01 * W_CMD
      and fast['peak_current_a'] <= 1.5 + 1e-6 and abs(fast['energy_balance']) < 2e-3,
      (fast['reached'], fast['final_speed_rps'], t90, apart(own_ser, fast_ser)))
check('at a 1 kHz period, what a small board would run: still reaches the command (final %.3f rev/s), 90 %% at '
      '%.4f s, at most %.3f rad/s (%.2f %%) from the motors loop; the controller ran %d times against the machine\'s '
      '%d steps' % (slow['final_speed_rps'], t90['slow'], apart(own_ser, slow_ser), 100 * apart(own_ser, slow_ser) / W_CMD,
                    slow_loop.steps, slow['steps']),
      slow['reached'] == 'command-speed' and abs(slow['final_speed_rps'] - own['final_speed_rps']) < 0.01 * CMD_RPS
      and apart(own_ser, slow_ser) < 0.01 * W_CMD and abs(slow_loop.steps - round(slow['t_end_s'] / 1e-3)) <= 1
      and slow['peak_current_a'] <= 1.5 + 1e-6, (slow['reached'], slow['final_speed_rps'], apart(own_ser, slow_ser), slow_loop.steps))
blind, blind_ser, _ = spin(1e-3, cap_input=False)
check('WITHOUT the cap as an input (the design\'s only limit the rated 1.5 A, while the machine allows %.3f A at '
      '%g rev/s) the loop still reaches the command, but it does not know when it is being held back: its trace is '
      '%.3f rad/s from the motors loop at worst, against %.3f rad/s with the cap as an input (same 1 kHz period). '
      'That is what the limit input is for'
      % (TR._interp_table(S['table'], 'i_ref_a', W_CMD), CMD_RPS, apart(own_ser, blind_ser), apart(own_ser, slow_ser)),
      blind['reached'] == 'command-speed' and TR._interp_table(S['table'], 'i_ref_a', W_CMD) < 1.5
      and apart(own_ser, slow_ser) <= apart(own_ser, blind_ser), (apart(own_ser, blind_ser), apart(own_ser, slow_ser)))
try:
    SR.speed_loop_nodes(1.5, 500.0, GAINS, None)
    unstated = False
except ValueError:
    unstated = True
check('whether the cap is an input is stated, never assumed', unstated)


class _Count:
    """A stand-in controller that counts its steps (dt 10 ms)."""
    dt = 0.01

    def __init__(self):
        self.n = 0

    def reset(self):
        self.n = 0

    def step(self, ins):
        self.n += 1
        return dict(u=float(self.n))


_c = _Count()
_l = SR.SampledLoop(_c, 'sp', 'y', 'u', 1.0)
_seen = [_l(t_, 0.0) for t_ in (0.0, 0.004, 0.011, 0.055, 0.056, 0.0601)]
check('a design inside a finer-stepping control-plant runs once per period and holds between; when the control-plant '
      'jumps past whole periods (11 ms to 55 ms) the controller runs ONCE on the new measurement and the periods in '
      'between are counted as missed (%d), not made up by stepping again on the same reading' % _l.missed,
      _seen == [1.0, 1.0, 2.0, 3.0, 3.0, 4.0] and _l.steps == 4 and _l.missed == 3, (_seen, _l.steps, _l.missed))

def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
