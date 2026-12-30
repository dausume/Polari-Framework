"""
@module mech.custom.mech_drivetrain

arc mgt-2 engine: a motor joined to a gantry axis (MechAxisDriveTrain). Per point of the motor's published
pull-out curve (T at n rev/s):

  reducers      i = product of the stage ratios, eta_r = product of the stage efficiencies
  axis drive    s = travel per OUTPUT rev (m), from the gantry check (belt teeth x pitch, screw lead)
  carriage      v = n / i x s                                  (m/s)
                F = k x 2 pi T i eta_r eta_lin / s             (N = J per metre of travel; k driving motors)
  usable        F_use = MARGIN x F                             (MARGIN a stated knob: steppers loaded to pull-out
                                                                miss steps)
  needed        F_need = m g [vertical] + (m + m_reflected) a  m_reflected = k J_rotor (2 pi i / s)^2

k: the axis's motor count; on a coupled-belt layout (CoreXY, H-bot) a pure X or Y move turns both motors, and
x = (a + b) / 2 gives F_x = F_a + F_b, so k = the layout's XY motor count.
Lead screw efficiency is derived from the thread (lead angle vs friction); the same numbers say whether the axis
back-drives (falls when unpowered). Reducer output torque ratings, reducer inertia and long-duration endurance are
not held for the printed reference reducers: they are reported as gaps, and a reducer whose reference build FAILED
its endurance test is refused for continuous duty (long-term limits are hard).
"""
import json
import math

from mech.mech_physics_equations_seed import mech_eq, mech_eq_fn

from mech.custom.mech_gantry import _j, _named, _rows, gantry_check
from mech.objects.mech_gantry._shared import (GRAVITY_M_S2, MECH_LEADSCREW_FRICTION, MECH_LINEAR_EFFICIENCY,
                                              MECH_STEPPER_TORQUE_MARGIN)


def _curve(motor):
    raw = getattr(motor, 'torque_speed_json', '') or '[]'
    pts = json.loads(raw) if isinstance(raw, str) else list(raw)
    out = {}
    for p in pts:
        try:
            n, t = float(p['speed_rps']), float(p['torque_nm'])
        except (KeyError, TypeError, ValueError):
            continue
        out[n] = (t, p.get('basis', 'stated'))
    return [(n, t, b) for n, (t, b) in sorted(out.items())]


def _lin_efficiency(drive_name, axis_out, manager=None):
    eta, basis, src = MECH_LINEAR_EFFICIENCY.get(drive_name, (None, 'undetermined', 'no efficiency held'))
    info = {}
    if drive_name == 'mech-drive:lead-screw':
        d = axis_out.get('drive_dims') or {}
        try:
            lead, dia, pitch = float(d['lead']), float(d['d']), float(d['pitch'])
        except (KeyError, TypeError, ValueError):
            return None, {'basis': 'undetermined', 'source': 'lead screw dims missing'}
        # the at-leadscrew math model (EquationDefinition rows, mpm-0): formulas are data, the choice is code
        dm = mech_eq('eq-mech-trapezoidal-mean-diameter', manager, d=dia, P=pitch)
        tl = mech_eq('eq-mech-lead-angle-tangent', manager, L=lead, D=dm)
        mu = mech_eq('eq-mech-thread-flank-friction', manager, mu=MECH_LEADSCREW_FRICTION, alpha=math.radians(15))
        eta = mech_eq('eq-mech-leadscrew-efficiency', manager, t=tl, mu=mu)
        margin = mech_eq('eq-mech-leadscrew-backdrive-margin', manager, t=tl, mu=mu)
        info = {'mean_diameter_mm': dm, 'lead_angle_deg': math.degrees(math.atan(tl)), 'mu_thread': mu,
                'back_drives': margin > 0, 'equations': 'at-leadscrew',
                'back_drive_basis': 'tan(lead angle) %.3f %s mu\' %.3f (friction %.2f is a KNOB)' % (
                    tl, '>' if tl > mu else '<=', mu, MECH_LEADSCREW_FRICTION)}
        src = '%s; d_m = d - P/2 = %.2f mm, lead angle %.1f deg' % (src, dm, math.degrees(math.atan(tl)))
    return eta, dict(info, basis=basis, source=src)


def _gearbox_stage(manager, name, torque_nm, w_in):
    """one MechanicalGearboxDefinition as a reducer stage: ratio, efficiency, margin, inertia, or {'error'}"""
    try:
        from mech_gearbox.custom import gearbox as GB
    except ImportError:
        return {'error': 'needs the mech_gearbox module'}
    g = GB.row(manager, 'MechanicalGearboxDefinition', name)
    if g is None:
        return {'error': 'no MechanicalGearboxDefinition of that name'}
    ans, why = GB.answer(manager, json.loads(g['stages_json']), torque_nm, w_in)
    if why or ans['check']['status'] in ('refused',):
        return {'error': why or ans['check'].get('why')}
    c = ans['check']
    if c['status'] != 'ok':
        return {'error': 'its teeth cannot be checked (%s): no efficiency' % c.get('why')}
    return dict(ratio=ans['ratio'], efficiency=c['efficiency'], margin=c['min_bending_margin'], why=c.get('why'),
                inertia=ans['inertia_at_input_kg_m2'], gaps=ans['gaps'], torque_nm=torque_nm)


def drivetrain_check(manager, drivetrain=''):
    """Join a catalogue motor to a gantry axis through optional mechanical reducers: carriage force / speed table,
    holding force, reflected mass, usable speed under the stated load, and what is not known."""
    tr = _named(manager, 'MechAxisDriveTrain', drivetrain)
    if tr is None:
        return {'ok': False, 'error': 'no MechAxisDriveTrain %r (known: %s)' % (
            drivetrain, sorted(r.name for r in _rows(manager, 'MechAxisDriveTrain')))}
    errors, gaps, notes = [], [], []
    g = gantry_check(manager, tr.gantry_ref)
    if not g.get('ok'):
        return {'ok': False, 'error': g.get('error')}
    if g['verdict'] == 'refused':
        errors += ['gantry: ' + e for e in g['errors']]
    ax = next((a for a in g['axes'] if a.get('axis') == tr.axis), None)
    if ax is None:
        return {'ok': False, 'error': '%s has no axis %r' % (tr.gantry_ref, tr.axis)}
    s_mm = ax.get('mech_travel_per_motor_rev_mm')
    if not s_mm:
        return {'ok': False, 'error': 'axis %s has no travel per revolution (%s)' % (tr.axis, g.get('gaps'))}
    s = s_mm / 1000.0
    motor = _named(manager, tr.motor_class or 'MotorCatalogEntry', tr.motor_ref)
    if motor is None:
        return {'ok': False, 'error': 'no %s %r' % (tr.motor_class, tr.motor_ref)}
    curve = _curve(motor)
    if not curve:
        return {'ok': False, 'error': '%s has no published torque-speed curve: no force / speed table can be '
                                      'derived (its card uses holding torque only)' % tr.motor_ref}
    # motors driving this axis
    layout = _named(manager, 'MechGantryLayoutKind', g['mech_layout'])
    if layout is not None and layout.mech_coupling == 'mech-coupled-belt' and tr.axis in ('x', 'y'):
        k = int(layout.xy_motor_count)
        notes.append('%s: a pure %s move turns all %d motors; x = (a + b) / 2 so their belt forces add' % (
            layout.name, tr.axis.upper(), k))
    else:
        k = int(ax.get('motor_count') or 1)
    # mechanical reducer stages
    stages, i, eta_r, j_reducers = [], 1.0, 1.0, 0.0
    for st in _j(tr, 'mech_stages_json', []):
        dk = _named(manager, 'MechDriveKind', st.get('drive_ref', ''))
        if dk is None:
            errors.append('unknown mechanical drive %r in the stages' % st.get('drive_ref'))
            continue
        if dk.mech_function != 'mech-speed-reduction':
            errors.append('%s is not a mechanical speed reducer: only reducers go between the motor and the axis '
                          'drive' % dk.name)
            continue
        rated = None
        if st.get('gearbox_ref'):
            # a real gearbox row (mech_gearbox): ratio from its teeth, efficiency and tooth margin from its check at
            # the motor's highest curve torque, with the torque the earlier stages already multiplied
            rated = _gearbox_stage(manager, st['gearbox_ref'], max(c[1] for c in curve) * i * eta_r,
                                   max(c[0] for c in curve) * 2 * math.pi / i)
            if rated.get('error'):
                errors.append('%s: %s' % (st['gearbox_ref'], rated['error']))
                continue
            st = dict(st, ratio=rated['ratio'], efficiency=rated['efficiency'], basis='model',
                      source='mech-gearbox-check on %s: tooth sliding loss only (an UPPER bound), bending margin %s at '
                             '%.3g N m in' % (st['gearbox_ref'], rated['margin'], rated['torque_nm']))
        ratio, eff = float(st.get('ratio', 1)), float(st.get('efficiency', -1))
        if ratio <= 0 or not 0 < eff <= 1:
            errors.append('%s: ratio %s / efficiency %s not usable' % (dk.name, ratio, eff))
            continue
        i *= ratio
        eta_r *= eff
        meas = _j(dk, 'measured_json', {})
        endurance = str(meas.get('after_endurance', ''))
        if 'fail' in endurance:
            errors.append('%s: its reference build FAILED endurance (%s): refused for continuous duty (long-term '
                          'limits are hard; pass bar >= 1 week continuous)' % (dk.name, endurance))
        else:
            gaps.append('%s: no >= 1 week continuous endurance shown (%s)' % (
                dk.name, endurance or 'no endurance test held'))
        if rated is None:
            gaps.append('%s: no output torque rating held: the amplified torque below is NOT checked against what the '
                        'reducer can carry' % dk.name)
            gaps.append('%s: reducer inertia not held (left out of the reflected mass)' % dk.name)
        else:
            if rated['margin'] is None:
                gaps.append('%s: tooth bending margin unknown (%s)' % (st['gearbox_ref'], rated['why']))
            elif rated['margin'] < 1.0:
                errors.append('%s: tooth bending margin %.2f at the motor\'s highest curve torque: refused (long-term '
                              'limits are hard)' % (st['gearbox_ref'], rated['margin']))
            if rated['inertia'] is None:
                gaps.append('%s: gearbox inertia not held (left out of the reflected mass)' % st['gearbox_ref'])
            else:
                j_reducers += rated['inertia'] / (i / ratio) ** 2
            gaps += ['%s: not modelled: %s' % (st['gearbox_ref'], ', '.join(rated['gaps']))]
        stages.append(dict(st, mech_function=dk.mech_function, back_drivable=dk.back_drivable,
                           **({'bending_margin': rated['margin']} if rated else {})))
    # the axis's own mechanical drive
    eta_l, lin_info = _lin_efficiency(ax.get('mech_drive', ''), ax, manager)
    if eta_l is None:
        return {'ok': False, 'error': 'no efficiency for %s' % ax.get('mech_drive'), 'linear': lin_info}
    # motor numbers
    steps_rev = 360.0 / float(motor.step_angle_deg) if float(getattr(motor, 'step_angle_deg', -1)) > 0 else None
    jr = float(getattr(motor, 'rotor_inertia_g_cm2', -1)) * 1e-7
    m_refl = mech_eq('eq-mech-reflected-mass', manager, k=k, J=jr + j_reducers, i=i, s=s) if jr > 0 else None
    if m_refl is None:
        gaps.append('rotor inertia not stated: reflected mass left out')
    m = float(tr.moving_mass_kg)
    if m < 0:
        return {'ok': False, 'error': 'moving mass not stated'}
    a = float(tr.target_accel_m_s2 or 0)
    f_need = mech_eq('eq-mech-axis-force-needed', manager, m=m, g=GRAVITY_M_S2, v=1 if tr.vertical else 0,
                     M=m_refl or 0, a=a)
    eta = eta_r * eta_l
    force = mech_eq_fn('eq-mech-linear-force-from-torque', ['k', 'T', 'i', 'eta', 's'], manager)
    speed = mech_eq_fn('eq-mech-linear-speed', ['n', 's', 'i'], manager)
    table = []
    for n, t, b in curve:
        f = float(force(k, t, i, eta, s))
        table.append({'motor_rps': n, 'motor_torque_nm': t, 'curve_basis': b,
                      'axis_speed_mm_s': float(speed(n, s, i)) * 1000.0,
                      'axis_force_n': f, 'axis_force_usable_n': f * MECH_STEPPER_TORQUE_MARGIN,
                      'meets_load': f * MECH_STEPPER_TORQUE_MARGIN >= f_need})
    # usable speed: the contiguous run of curve points from the lowest speed that meet the load
    usable = None
    for row in table:
        if not row['meets_load']:
            break
        usable = row
    th = float(getattr(motor, 'holding_torque_nm', -1))
    hold = float(force(k, th, i, 1.0, s)) if th > 0 else None
    if tr.vertical:
        if ax.get('mech_drive') == 'mech-drive:lead-screw' and not lin_info.get('back_drives', True):
            notes.append('vertical lead screw does not back-drive: the load stays put unpowered (%s)'
                         % lin_info['back_drive_basis'])
        elif any(st.get('back_drivable') in ('poorly', 'often not') for st in stages):
            notes.append('vertical: the reducer back-drives poorly, so the load mostly stays put unpowered; not a '
                         'brake (no figure held)')
        else:
            notes.append('vertical and back-drivable: the load FALLS when the motor is unpowered; it needs holding '
                         'current, a brake or a counterweight')
    if usable is None:
        errors.append('cannot move the load: at the lowest curve speed the usable force %.1f N (x%.1f margin) is '
                      'below the %.1f N needed' % (table[0]['axis_force_usable_n'], MECH_STEPPER_TORQUE_MARGIN,
                                                   f_need))
    verdict = 'refused' if errors else ('works with gaps' if gaps else 'works')
    stall = table[0]
    return {
        'ok': True, 'drivetrain': tr.name, 'display_name': tr.display_name, 'verdict': verdict,
        'gantry': tr.gantry_ref, 'axis': tr.axis, 'motor': tr.motor_ref, 'driving_motors': k,
        'mech_stages': stages, 'mech_reduction_ratio': i, 'mech_reducer_efficiency': eta_r,
        'mech_axis_drive': ax.get('mech_drive'), 'mech_axis_drive_efficiency': eta_l, 'mech_axis_drive_basis': lin_info,
        'mech_overall_efficiency': eta,
        'travel_per_output_rev_mm': s_mm, 'travel_per_motor_rev_mm': s_mm / i,
        'travel_per_full_step_um': (s_mm / i / steps_rev * 1000.0) if steps_rev else None,
        'force_per_motor_nm_n': float(force(1, 1.0, i, eta, s)),
        'load': {'moving_mass_kg': m, 'vertical': bool(tr.vertical), 'target_accel_m_s2': a,
                 'reflected_rotor_mass_kg': m_refl, 'force_needed_n': f_need,
                 'basis': 'm g [vertical] + (m + reflected rotor mass) a'},
        'low_speed_force_n': stall['axis_force_n'], 'low_speed_force_usable_n': stall['axis_force_usable_n'],
        'holding_force_n': hold,
        'holding_basis': 'k x holding torque x 2 pi i / s, losses ignored (static, rated current)' if hold else
        'holding torque not stated',
        'max_speed_meeting_load_mm_s': usable['axis_speed_mm_s'] if usable else 0.0,
        'max_speed_on_curve_mm_s': table[-1]['axis_speed_mm_s'],
        'max_accel_at_low_speed_m_s2': ((stall['axis_force_usable_n'] - m * GRAVITY_M_S2 * (1 if tr.vertical else 0))
                                    / (m + (m_refl or 0))),
        'table': table, 'errors': errors, 'gaps': gaps, 'notes': notes,
        'knobs': {'MECH_STEPPER_TORQUE_MARGIN': MECH_STEPPER_TORQUE_MARGIN,
                  'MECH_LEADSCREW_FRICTION': MECH_LEADSCREW_FRICTION},
        'scope': 'steady pull-out curve x transmission; the curve is the datasheet\'s at its own drive conditions; '
                 'no resonance, missed-step dynamics, belt stretch or screw whip'}


def all_drivetrains(manager):
    """Every MechAxisDriveTrain, plus a compact comparison."""
    res = [drivetrain_check(manager, r.name) for r in _rows(manager, 'MechAxisDriveTrain')]
    cmp_ = [{'drivetrain': r.get('drivetrain'), 'verdict': r.get('verdict', r.get('error')),
             'ratio': r.get('mech_reduction_ratio'), 'force_low_speed_n': r.get('low_speed_force_n'),
             'force_needed_n': (r.get('load') or {}).get('force_needed_n'),
             'max_speed_meeting_load_mm_s': r.get('max_speed_meeting_load_mm_s'),
             'travel_per_full_step_um': r.get('travel_per_full_step_um')} for r in res]
    return {'ok': True, 'comparison': cmp_, 'drivetrains': res}
