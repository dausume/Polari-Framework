"""Selftest: motors.custom.motor_card (arc mcd). Expected values hand-computed in the comments."""
import json
import math
from types import SimpleNamespace

from motors.custom import motor_card as MC

R = []


def check(name, ok):
    R.append(bool(ok))
    print('%s %s' % ('PASS' if ok else 'FAIL', name))


def close(a, b, rel=1e-4):
    return abs(a - b) <= rel * abs(b)


# a SYNTHETIC stepper (test fixture, not a catalogue motor)
ENTRY = {'name': 'synthetic-17', 'company': 'test', 'model': 'fixture', 'step_angle_deg': 1.8,
         'holding_torque_nm': 0.4, 'holding_torque_text': '0.4 N m', 'holding_condition': 'both phases, rated',
         'rated_current_a': 1.5, 'phase_resistance_ohm': 1.5, 'rotor_inertia_g_cm2': 54.0,
         'torque_speed_json': json.dumps([{'speed_rps': 1, 'torque_nm': 0.36, 'basis': 'graph-read'},
                                          {'speed_rps': 5, 'torque_nm': 0.30, 'basis': 'graph-read'},
                                          {'speed_rps': 10, 'torque_nm': 0.20, 'basis': 'graph-read'},
                                          {'speed_rps': 20, 'torque_nm': 0.08, 'basis': 'graph-read'}]),
         'torque_speed_conditions': 'fixture'}


def _mgr():
    return SimpleNamespace(objectTables={})


def main():
    c = MC.stepper_card(ENTRY)
    # E = 0.36 N m x 1.8 deg (pi/100 rad) = 0.0113097 J; per rotation 2 pi x 0.36 = 2.26195 J
    check('energy per step = lowest-speed pull-out torque x step angle (%.6f J)' % c['energy_per_actuation_j'],
          close(c['energy_per_actuation_j'], 0.36 * math.pi / 100))
    check('energy per rotation = 2 pi x torque (%.5f J)' % c['energy_per_unit_j'], close(c['energy_per_unit_j'],
                                                                                         2 * math.pi * 0.36))
    # w_n = sqrt(50 x 0.4 / 54e-7) = 1924.50 rad/s; t = 1.85407 / 1924.50 = 9.6340e-4 s
    check('step time = 1.854 / w_n (%.4e s)' % c['step_time_s'], close(c['step_time_s'], 9.6340e-4))
    check('step power = E / t (%.2f W)' % c['step_power_w'], close(c['step_power_w'], 0.0113097 / 9.6340e-4))
    # 20 rev/s x 200 steps = 4000 steps/s
    check('max motion rate = highest curve speed x steps/rev (4000/s)', close(c['max_rate_motion_hz'], 4000.0))
    # powers 2.262, 9.425, 12.566, 10.053 W -> 12.566 W at 10 rev/s
    check('sustained power = max T x 2 pi x speed over the curve (%.3f W)' % c['sustained_power_w'],
          close(c['sustained_power_w'], 0.2 * 2 * math.pi * 10))
    # copper 2 x 1.5^2 x 1.5 = 6.75 W -> 12.566 / 19.316 = 0.6506
    check('efficiency = P / (P + 2 I^2 R), copper only (%.4f)' % c['efficiency'],
          close(c['efficiency'], 12.56637 / (12.56637 + 6.75)))
    check('every card field carries a basis', all(f in c['basis'] for f in MC.CARD_FIELDS))
    check('life with no rating is a named gap, never filled', c['life_h'] == -1.0 and
          any(g['field'] == 'life_h' for g in c['gaps']))
    check('step time is labelled a lower bound', 'LOWER bound' in c['basis']['step_time_s']['source'])
    nc = MC.stepper_card(dict(ENTRY, torque_speed_json='[]'))
    check('no curve: energy from holding torque, labelled an estimate (static upper bound)',
          nc['basis']['energy_per_actuation_j']['basis'] == 'estimate' and
          close(nc['energy_per_actuation_j'], 0.4 * math.pi / 100) and nc['sustained_power_w'] == -1.0)
    try:
        MC.stepper_card(dict(ENTRY, step_angle_deg=None))
        check('no step angle is refused', False)
    except ValueError:
        check('no step angle is refused', True)
    # explicit card: a linear actuator; per metre = E / travel
    f = {k: (None, 'undetermined', 'not given') for k in MC.CARD_FIELDS}
    f.update(energy_per_actuation_j=(0.011, 'simulated', 'fixture'), energy_per_unit_j=(0.011 / 0.006, 'derived', 'E/travel'))
    e = MC.explicit_card('card:fixture-sol', 'X', 'fixture', 'linear', 'stroke', 0.006, 'm', f,
                         motor_kind='plunger-solenoid')
    check('explicit linear card: J per metre label and undetermined fields listed as gaps',
          e['energy_per_unit_label'] == 'J per metre' and len(e['gaps']) == len(MC.CARD_FIELDS) - 2)
    try:
        MC.explicit_card('x', 'X', 'x', 'linear', 'stroke', 0.006, 'm', {'energy_per_actuation_j': (1, 'derived', '')},
                         motor_kind='plunger-solenoid')
        check('an explicit card missing fields is refused', False)
    except ValueError:
        check('an explicit card missing fields is refused', True)
    try:
        MC._b('guess', 's')
        check('an unknown basis is refused', False)
    except ValueError:
        check('an unknown basis is refused', True)
    # ---- kinds
    from motors.objects.motor_card._shared import KIND_AXES, SEED_MOTOR_KINDS, TOPOLOGY_KIND
    from motors.objects.motor._shared import MOTOR_TOPOLOGIES
    check('every seeded kind uses only the axis vocabularies', all(k[a] in KIND_AXES[a] for k in SEED_MOTOR_KINDS
                                                                   for a in KIND_AXES))
    check('every design topology maps to a kind', all(t in TOPOLOGY_KIND for t in MOTOR_TOPOLOGIES))
    check('the catalogue stepper card is a hybrid stepper: radial flux, rotary-stepping, torque',
          (c['motor_kind'], c['flux_path'], c['output_motion'], c['output_quantity']) ==
          ('hybrid-stepper', 'radial', 'rotary-stepping', 'torque'))
    check('the solenoid card is reluctance, axial flux, linear stroke, force',
          (e['force_principle'], e['flux_path'], e['output_motion'], e['output_quantity']) ==
          ('reluctance', 'axial', 'linear-stroke', 'force'))
    try:
        MC.explicit_card('x', 'X', 'x', 'rotary', 'stroke', 0.006, 'm', f, motor_kind='plunger-solenoid')
        check('a card whose motion contradicts its kind is refused', False)
    except ValueError:
        check('a card whose motion contradicts its kind is refused', True)
    try:
        MC.explicit_card('x', 'X', 'x', 'linear', 'stroke', 0.006, 'm', f)
        check('an explicit card without a kind is refused', False)
    except ValueError:
        check('an explicit card without a kind is refused', True)
    check('axial flux can still give torque (axial-flux-pm: axial, torque)',
          MC.kind_of('axial-flux-pm')['flux_path'] == 'axial' and MC.kind_of('axial-flux-pm')['output_quantity'] == 'torque')
    print('%d/%d checks passed' % (sum(R), len(R)))


if __name__ == '__main__':
    main()
