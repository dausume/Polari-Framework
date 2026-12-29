"""
@module motors.custom.drive_box

Arc mdg (Dustin 2026-12-28: "how we are combining the 8 ganged motors with the gearbox and encoder for it to make a
singular Mech Driver Box and what dimensions it would have and what its output shaft would be"). The LAYOUT of one
solved drive unit: its parts in a line on one axis, the shafts that join them, and the outside size.

  parts    in the order the MechanicalDriveUnitGenerator row gives ('box' knob): position sensing behind the motors,
           the motors with their gaps, the gear stages, the output end plate. Lengths of motors and gears are the
           engines' own; what joins them (end plates, the sensing pair) is an ALLOWANCE, a knob with its basis.
  frame    an OPEN frame: two end plates joined by rods outside the motors. The motors are rated with their rims and
           gaps in free air, so a closed box is not what was simulated and is refused by name.
  shafts   solid round steel in torsion only: tau = 16 T / (pi d^3) against the material row's fatigue limit / sqrt(3)
           (distortion energy), at the largest torque of the duty. The motor shaft carries the sum of the motors
           behind each station; the output shaft the full output torque. The diameter is then the next size the
           knob lists. Left out, stated: bending, keyways and shoulders (stress concentration), stiffness, bearings.

@consumers motors.custom.drive_unit_solve
"""
import math

from motors.custom import spm_radial as S


def shaft_d_mm(torque_nm, tau_mpa):
    """least diameter of a solid round shaft in torsion"""
    return (16.0 * torque_nm / (math.pi * tau_mpa * 1e6)) ** (1.0 / 3.0) * 1e3


def _pick(d, sizes):
    return next((s for s in sorted(sizes) if s >= d * (1 - 1e-9)), None)


def box(manager, motor, gearbox, duty, K):
    """motor: the opened (gang) motor; gearbox: the sized row; duty: the request's points; K: the generator knobs"""
    from gears.custom import gear_strength as GS
    B = K['box']
    if B['frame'] != 'open':
        return dict(ok=False, refusal='frame %r: only the open frame is laid out (the motors are rated in free air)'
                                      % B['frame'])
    mat = GS.basis_row(manager, B['shaft_material']) or {}
    limit = mat.get('bending_fatigue_limit_mpa')
    tau = limit / math.sqrt(3.0) / B['shaft_margin'] if limit else None
    gang = motor.get('gang') or dict(count=1)
    n, d_m = gang['count'], motor['dims'].get('outer_d_mm')
    L1 = motor['dims'].get('unit_length_mm', motor['dims'].get('length_over_end_turns_mm'))
    L_m = motor['dims'].get('length_over_end_turns_mm')
    t_out = max(p['output_torque_nm'] for p in duty if p.get('output_torque_nm'))
    t_in = t_out / gearbox['ratio'] / gearbox['efficiency']
    d_out = shaft_d_mm(t_out, tau) if tau else None
    d_in = shaft_d_mm(t_in, tau) if tau else None
    parts = [
        dict(part='position sensing', length_mm=B['sensing_length_mm'], diameter_mm=None,
             basis='ALLOWANCE (knob): the vernier gear pair and the sensor board behind the last motor'),
        dict(part='rear end plate', length_mm=B['end_plate_mm'], diameter_mm=None,
             basis='ALLOWANCE (knob): carries the rear shaft bearing'),
        dict(part='%d motor%s' % (n, 's' if n > 1 else ''), length_mm=L_m, diameter_mm=d_m,
             basis='%s x %s mm%s' % (n, L1, ' + %d gaps of %s mm' % (n - 1, motor['dims'].get('gap_mm')) if n > 1 else '')),
        dict(part='middle plate', length_mm=B['end_plate_mm'], diameter_mm=None,
             basis='ALLOWANCE (knob): carries the front shaft bearing and the fixed rings of the gear stages'),
        dict(part='gear stages', length_mm=gearbox['length_mm'], diameter_mm=gearbox['outer_d_mm'],
             basis='mech_gearbox body rules (ESTIMATE): %d stage%s' % (len(gearbox['stages']),
                                                                      's' if len(gearbox['stages']) > 1 else '')),
        dict(part='front end plate', length_mm=B['end_plate_mm'], diameter_mm=None,
             basis='ALLOWANCE (knob): carries the output bearing'),
    ]
    known = all(p['length_mm'] is not None for p in parts)
    body = sum(p['length_mm'] for p in parts) if known else None
    widest = max([p['diameter_mm'] for p in parts if p['diameter_mm'] is not None] or [None])
    across = widest + 2.0 * B['frame_margin_mm'] if widest is not None else None
    pick_out, pick_in = (_pick(d, B['shaft_sizes_mm']) if d else None for d in (d_out, d_in))
    stub = B['output_stub_diameters'] * pick_out if pick_out else None
    return dict(
        ok=True, frame='open: end plates joined by rods outside the motors; rims and gaps in free air',
        parts=parts, body_length_mm=body, across_mm=across,
        overall=dict(length_mm=body + stub if body is not None and stub is not None else None, across_mm=across,
                     basis='parts in line plus the output stub; across = the widest part + %s mm each side for the '
                           'rods (knob)' % B['frame_margin_mm']),
        output_shaft=dict(torque_nm=t_out, least_d_mm=d_out, d_mm=pick_out, stub_length_mm=stub,
                          form='solid round, the carrier of the last gear stage; how the load is fixed to it (key, '
                               'flat, clamp, flange) is not designed',
                          speed_rad_s=next((p['output_speed_rad_s'] for p in duty if p.get('output_speed_rad_s')), None)),
        motor_shaft=dict(torque_nm=t_in, least_d_mm=d_in, d_mm=pick_in,
                         note='the common shaft of the motors at the gearbox end, where it carries all of them; one '
                              'diameter along its length'),
        shaft_basis=dict(material=B['shaft_material'], fatigue_limit_mpa=limit, allowable_shear_mpa=tau,
                         margin=B['shaft_margin'],
                         rule='torsion only, tau = 16 T / (pi d^3) <= fatigue limit / sqrt(3) / margin, at the largest '
                              'torque of the duty; then the next listed size'),
        mass_kg=dict(motors=motor['masses'].get('active_kg'), gear_stages=gearbox.get('mass_kg'),
                     note='plates, rods, shafts, bearings, drivers and sensing not counted'),
        not_modelled=['bending and stress concentration of the shafts', 'bearings', 'the plates and rods (sizes are '
                      'allowances)', 'couplings between motor shafts if each motor has its own',
                      'where the driver boards sit', 'how the load is fixed to the output shaft'])
