"""
@module motors.custom.drive_control_numbers

Arc mdg: what a CONTROL model of a drive unit needs, read from the unit's rows in SI units, each number with where it
comes from and what kind it is (isle 2026-12-28, for controlspace's drive control-plant: "one read-only analysis taking
unit=<drive unit row name> and returning SI numbers, each with source and a kind"). Read-only: it writes nothing.

  kind   stated    the unit's source states it (firmware configuration, README)
         measured  the source reports it as measured
         model     computed here from the unit's rows; says what it leaves out
         unknown   nobody states it and no model here gives it: value None, with words. Never 0.

  phase_resistance_ohm, phase_inductance_h   half the stated line-to-line values (star winding)
  torque_constant_nm_per_a                   per ampere of peak phase current, as the firmware takes it
  gear_ratio                                 motor turns per output turn, from the gearbox row's tooth counts
  inertia_kg_m2, inertia_side 'motor'        rotor (motor engine) + gearbox seen at its input (mech_gearbox): a FLOOR
  friction                                   'not modelled'
  efficiency                                 gearbox tooth sliding only at the rated point: an UPPER bound
  backlash_rad                               unknown
  limits                                     rated and peak torque at the output, rated and no-load output speed,
                                             the voltage limit, travel
  position                                   resolution at the output per count, whether position is known at power-on,
                                             the absolute range, and the sensor error the turn count survives

@consumers motors.drive_interconnect_seed (analysis motors-drive-control-numbers); controlspace (isle) through that analysis
"""
import math

from polariNoCode.analysis_calls import read_only


def _n(value, unit, kind, source, **more):
    return dict(value=value, unit=unit, kind=kind, source=source, **more)


@read_only
def drive_control_numbers(manager=None, unit='', **_):
    """analysis motors-drive-control-numbers"""
    from motors.custom import motor_engine as ME, spm_radial as S
    from mech_gearbox.custom import gearbox as GB
    from mech_encoders.custom import encoder as EN
    unit = unit or 'mdu-yh-jm1'
    U = S.named(manager, 'MechanicalDriveUnitDefinition', unit)
    if U is None:
        return dict(ok=False, refusal='no MechanicalDriveUnitDefinition %r' % unit)
    D = S.named(manager, 'MotorDesignDefinition', U['motor_design_ref'])
    if D is None:
        return dict(ok=False, refusal='no MotorDesignDefinition %r' % U['motor_design_ref'])
    P = S._j(D['params_json'])
    E, src = P.get('electrical') or {}, (P.get('basis') or {}).get('electrical') or 'the design row states no source'
    stages, sensing, why = S.unit_parts(manager, U)
    ratio = GB.ratio_of(stages) if stages else None
    out = dict(ok=True, unit=unit, motor_design=U['motor_design_ref'], gearbox=U.get('gearbox_ref'),
               encoder=U.get('encoder_ref'))

    def stated(key, scale, unit_, what):
        v = E.get(key)
        return _n(None if v is None else v * scale, unit_, 'stated' if v is not None else 'unknown',
                  src if v is not None else 'not stated by the source', what=what)

    out['phase_resistance_ohm'] = stated('r_ll_ohm', 0.5, 'ohm', 'half the line-to-line resistance (star winding)')
    out['phase_inductance_h'] = stated('l_ll_h', 0.5, 'H', 'half the line-to-line inductance (star winding)')
    out['torque_constant_nm_per_a'] = stated('kt_nm_a_peak', 1.0, 'N m/A', 'per ampere of peak phase (q-axis) current')
    out['gear_ratio'] = _n(ratio, 'motor turns per output turn', 'stated' if ratio else 'unknown',
                           'tooth counts of %s, ring fixed: product of (1 + ring / sun)' % U.get('gearbox_ref')
                           if ratio else (why or 'the unit names no gearbox'))

    # inertia at the motor shaft: rotor from the motor engine, gearbox from its body estimate
    C, design, why_c = ME.unit_conditions(manager, unit, E.get('bus_v'))
    motor, ask, why_m = (None, None, why_c) if why_c else ME.open_motor(manager, design, C)
    j_rotor = motor and motor.get('rotor_inertia_kg_m2')
    rated_t = None if not E.get('rated_a_peak') or not E.get('kt_nm_a_peak') else E['rated_a_peak'] * E['kt_nm_a_peak']
    box = None
    if stages and rated_t and E.get('rated_rad_s'):
        ans, _w = GB.answer(manager, stages, rated_t, E['rated_rad_s'])
        box = ans
    j_box = box and box.get('inertia_at_input_kg_m2')
    parts = [p for p in (j_rotor, j_box) if p is not None]
    out['inertia_kg_m2'] = _n(
        sum(parts) if j_rotor is not None else None, 'kg m2', 'model' if j_rotor is not None else 'unknown',
        'motors.custom.motor_engine (rotor) + mech_gearbox body estimate (gearbox at its input)' if j_rotor is not None
        else (why_m or 'no rotor inertia from the motor model'),
        inertia_side='motor', rotor_kg_m2=j_rotor, gearbox_at_input_kg_m2=j_box,
        leaves_out='shaft, hub, rotor end plate, bearings, encoder magnet and gears, planet pins, the output flange '
                   'and any load: a FLOOR, not the unit\'s inertia. The firmware identifies inertia on each unit at '
                   'commissioning; no identified value is published')
    out['friction'] = _n('not modelled', 'N m s/rad at the output', 'unknown',
                         'no friction is stated by the source or modelled here')
    eff = box and box.get('check', {}).get('efficiency')
    out['efficiency'] = _n(eff, '1', 'model' if eff is not None else 'unknown',
                           'mech_gearbox check at the rated point (%.4g N m, %.4g rad/s at the motor)' % (
                               rated_t, E['rated_rad_s']) if eff is not None else 'no gearbox check',
                           is_bound='upper', leaves_out='bearings, seals, churning, motor losses: tooth sliding only')
    out['backlash_rad'] = _n(None, 'rad at the output', 'unknown',
                             'not stated by the source; the gearbox model draws teeth at zero backlash')

    def at_output(amps):
        if amps is None or not E.get('kt_nm_a_peak') or not ratio:
            return None
        return amps * E['kt_nm_a_peak'] * ratio * (eff if eff is not None else 1.0)
    how = 'current x torque constant x ratio x gearbox efficiency (an upper bound)' if eff is not None else \
        'current x torque constant x ratio, no loss taken'
    out['limits'] = dict(
        rated_torque_nm=_n(at_output(E.get('rated_a_peak')), 'N m at the output', 'model' if at_output(
            E.get('rated_a_peak')) is not None else 'unknown', 'stated rated current %s A peak: %s' % (
                E.get('rated_a_peak'), how)),
        peak_torque_nm=_n(at_output(E.get('i_max_a_peak')), 'N m at the output', 'model' if at_output(
            E.get('i_max_a_peak')) is not None else 'unknown', 'stated current limit %s A peak: %s; the motor model\'s '
            'own peak (saturation, heat) may be lower' % (E.get('i_max_a_peak'), how)),
        max_speed_rad_s=_n(E['rated_rad_s'] / ratio if E.get('rated_rad_s') and ratio else None, 'rad/s at the output',
                           'stated' if E.get('rated_rad_s') and ratio else 'unknown',
                           'stated rated motor speed %s rad/s / ratio; the no-load speed is higher' % E.get('rated_rad_s')),
        no_load_speed_rad_s=_n(
            motor['limits']['no_load_speed_rad_s'] / ratio if motor and ratio and motor['limits'].get(
                'no_load_speed_rad_s') else None, 'rad/s at the output',
            'model' if motor and ratio and motor['limits'].get('no_load_speed_rad_s') else 'unknown',
            'motors.custom.motor_engine: the speed the voltage limit reaches with no torque, / ratio; no field '
            'weakening, no friction' if motor and ratio else (why_m or 'no motor model or no ratio')),
        voltage_v=_n(E['bus_v'] * E['v_limit_ratio'] if E.get('bus_v') and E.get('v_limit_ratio') else None, 'V',
                     'stated' if E.get('bus_v') and E.get('v_limit_ratio') else 'unknown',
                     'bus %s V x voltage limit ratio %s' % (E.get('bus_v'), E.get('v_limit_ratio'))),
        travel_rad=_n(None, 'rad', 'unknown', 'the unit states no end stops: travel is the machine\'s'))
    measured = [m for m in S._j(U.get('measured_json')) or [] if m.get('kind') == 'measured']
    out['measured'] = measured

    # position sensing at the output
    s = dict(sensing or {})
    a = EN.answer(s, dict(ratio=ratio)) if ratio else None
    counts = s.get('counts_per_turn')
    span_turns = a and a['span'] and a['span']['output_turns']
    out['position'] = dict(
        resolution_rad_per_count=_n(
            None if not counts or not ratio else 2 * math.pi / (counts * ratio), 'rad at the output per count',
            'stated' if counts and ratio else 'unknown',
            '2 pi / (counts per turn x ratio)' if counts and ratio else 'the source states no counts per turn for the '
            'sensors (%s)' % s.get('sensors')),
        absolute_range_rad=_n(None if span_turns is None else 2 * math.pi * span_turns, 'rad at the output',
                              'model' if span_turns is not None else 'unknown',
                              a['span']['basis'] if a and a['span'] else 'no sensing set'),
        known_at_power_on=_n(None if span_turns is None else True, 'within the absolute range',
                             'model' if span_turns is not None else 'unknown',
                             'absolute inside the range above without a homing move; outside it the turn is ambiguous. '
                             'Whether the range covers the machine\'s travel is the machine\'s question'),
        turn_count_survives_deg=_n(a and a['decode'] and a['decode']['allowed_error_deg'], 'deg of sensor error at the '
                                   'second sensor', 'model' if a and a['decode'] else 'unknown',
                                   a['decode']['basis'] if a and a['decode'] else 'no turn count in this arrangement'),
        turn_count_margin=_n(a and a['decode'] and a['decode']['margin'], '1',
                             'model' if a and a['decode'] and a['decode']['margin'] is not None else 'unknown',
                             'allowed error / actual error; the sensor error and pair backlash are not stated'
                             if not (a and a['decode'] and a['decode']['margin'] is not None) else a['decode']['basis']))
    out['unknown'] = sorted(k for k, v in _flat(out) if v.get('kind') == 'unknown')
    out['basis'] = ('Numbers of one drive unit for a control model. stated = the source says it; model = computed from '
                    'the unit\'s rows and says what it leaves out; unknown = None with words, never 0.')
    return out


def _flat(out):
    for k, v in out.items():
        if isinstance(v, dict) and 'kind' in v:
            yield k, v
        elif isinstance(v, dict):
            for k2, v2 in v.items():
                if isinstance(v2, dict) and 'kind' in v2:
                    yield '%s.%s' % (k, k2), v2
