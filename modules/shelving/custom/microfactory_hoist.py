"""
@module shelving.custom.microfactory_hoist

mfc-2 (MICROFACTORY_CONFIG_PLAN): a ganged SRM hoist actuator, forces only. N motors drive one vertical
trapezoidal lead screw (ISO 2904 form), and the screw's nut carries the load.

- The motor comes from a SOLVED torque-speed curve (motors.custom.srm_torque_speed), taking at every speed the worst
  of its conditions. A point the solver refused is unusable at that speed, never 0 and never filled in.
- The screw's efficiency and self-locking come from the mech equation rows (eq-mech-trapezoidal-mean-diameter,
  -lead-angle-tangent, -thread-flank-friction, -leadscrew-efficiency, -leadscrew-backdrive-margin).
- Friction is the material pair's value from materialsScience's model (its basis travels with it).
- Thrust per motor F = 2 pi T eta / L, with the motors sharing one screw (torques add at the screw).
- Lift speed is v = n L / 60.
- The load factors are D-mfc-1 (microfactory_rating.FACTORS). With K_MOTOR_FAULTS motors failed, the rest must meet
  mass x g x the governing static coefficient (1.25).
- HOLDING: a self-locking screw (tan lambda <= mu_static') holds the load with power off. OSHA 1910.179(f) still asks
  for a self-setting holding brake on a hoist. The screw's self-locking is reported next to that rule, not in place
  of it.

Pure: numbers in, dict out.
"""
import math

from mech.mech_physics_equations_seed import mech_eq
from shelving.custom import microfactory_rating as MR

FLANK_HALF_ANGLE_RAD = math.radians(15.0)  # ISO trapezoidal thread: 30 deg flank angle (ISO 2901)


def worst_curve(curve):
    """srm_torque_speed.curve() result -> [(rpm, usable torque N m or None, why)]: the worst condition at each speed."""
    by = {}
    for s in curve.get('series', []):
        for p in s['points']:
            rpm = float(p['speed_rpm'])
            t = p.get('usable_torque_nm') if p.get('ok') else None
            cur = by.get(rpm)
            if t is None:
                by[rpm] = (None, p.get('error') or 'refused')
            elif cur is None or (cur[0] is not None and t < cur[0]):
                by[rpm] = (t, '%g V / %g C' % (s['supply_v'], s['ambient_c']))
    return [(rpm, t, why) for rpm, (t, why) in sorted(by.items())]


def screw(d_mm, pitch_mm, starts=1, mu_kinetic=None, mu_static=None, mu_basis=''):
    """Trapezoidal screw numbers from the equation rows. Unknown friction -> efficiency / locking unknown."""
    lead = pitch_mm * starts
    dm = mech_eq('eq-mech-trapezoidal-mean-diameter', None, d=d_mm, P=pitch_mm)
    t = mech_eq('eq-mech-lead-angle-tangent', None, L=lead, D=dm)
    out = dict(d_mm=d_mm, pitch_mm=pitch_mm, starts=starts, lead_mm=lead, mean_diameter_mm=dm,
               lead_angle_deg=math.degrees(math.atan(t)), mu_basis=mu_basis)
    if mu_kinetic is None:
        out.update(efficiency=None, why='kinetic friction of the pair unknown')
    else:
        mk = mech_eq('eq-mech-thread-flank-friction', None, mu=mu_kinetic, alpha=FLANK_HALF_ANGLE_RAD)
        out.update(efficiency=mech_eq('eq-mech-leadscrew-efficiency', None, t=t, mu=mk), mu_kinetic_flank=mk)
    if mu_static is None:
        out.update(self_locking=None)
    else:
        ms = mech_eq('eq-mech-thread-flank-friction', None, mu=mu_static, alpha=FLANK_HALF_ANGLE_RAD)
        m = mech_eq('eq-mech-leadscrew-backdrive-margin', None, t=t, mu=ms)
        out.update(self_locking=m <= 0, backdrive_margin=m, mu_static_flank=ms)
    return out


def hoist(mass_kg, curve_points, sc, lifting_member='screw'):
    """Per speed: thrust per motor, lift speed, motors needed with one failed, margin. -> dict."""
    req = MR.hoist_requirements(mass_kg, lifting_member)
    need_n = req[MR.GOVERNING]['static_n']['value']
    rows = []
    for rpm, t, why in curve_points:
        if t is None or sc.get('efficiency') is None:
            rows.append(dict(rpm=rpm, ok=False, why=why if t is None else sc.get('why')))
            continue
        f = 2 * math.pi * t * sc['efficiency'] / (sc['lead_mm'] / 1000.0)
        g = MR.motors_needed(mass_kg * MR.G_N, f)
        rows.append(dict(rpm=rpm, ok=True, torque_nm=t, condition=why, thrust_per_motor_n=f,
                         lift_speed_mm_s=rpm / 60.0 * sc['lead_mm'], motors=g['n'], working=g['working'],
                         margin_with_one_failed=g['margin_with_k_failed']))
    ok = [r for r in rows if r['ok']]
    # fewest motors, then the LARGEST margin with one failed (longevity first), then the faster lift
    fewest = min(ok, key=lambda r: (r['motors'], -r['margin_with_one_failed'], -r['lift_speed_mm_s'])) if ok else None
    per_std = {}
    if fewest:
        for std, r in req.items():
            st = r['static_n']['value']
            per_std[std] = dict(static_need_n=st, delivered_with_one_failed_n=fewest['working'] * fewest['thrust_per_motor_n'],
                                margin=fewest['working'] * fewest['thrust_per_motor_n'] / st - 1.0)
    return dict(mass_kg=mass_kg, need_static_n=need_n, screw=sc, rows=rows, fewest=fewest, per_standard=per_std,
                holding=dict(self_locking=sc.get('self_locking'), backdrive_margin=sc.get('backdrive_margin'),
                             brake_rule=MR.FACTORS['osha']['holding_brake'][2] + ' - ' + MR.FACTORS['osha']['holding_brake'][3],
                             note='a self-locking screw holds with power off; the OSHA brake rule is reported beside it, '
                                  'not replaced'),
                k_basis=MR.K_BASIS)
