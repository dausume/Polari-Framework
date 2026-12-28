"""
@module controlspace.custom.control_drive

cs-10 (CONTROL_SPACE_PLAN): the control-plant of a DRIVE JOINT, from the numbers a motor and gearbox are described by.
A permanent-magnet motor's torque-producing (q) axis, a gearbox and an inertia are a three-state linear model:

    L di/dt   = v - R i - Ke N w          i  q-axis current, A (peak phase current)
    J dw/dt   = N Kt i - B w              w  OUTPUT shaft speed, rad/s
    d th/dt   = w                         th OUTPUT shaft position, rad
    v: q-axis voltage, V (the drive);  N: gear ratio (motor turns per output turn)

    Ke = Kt / 1.5: with the amplitude-invariant d-q transform, torque = 1.5 p psi i and the q-axis back-EMF is
    p psi w_motor, so the volts per (rad/s of the MOTOR shaft) are the torque constant over 1.5.
    J is the inertia AT THE OUTPUT SHAFT: an inertia stated at the motor shaft is multiplied by N^2.

Not in the model, and said so on the control-plant row: gearbox efficiency and backlash, Coulomb friction, cogging, the
inverter's delay and voltage limit (the limit belongs to the loop's design, as a limit node), saturation of L.
Every number is stated with its source; friction is a number or the words 'not modelled' (never a silent zero).
"""
import math

FIELDS = ('phase_resistance_ohm', 'phase_inductance_h', 'torque_constant_nm_per_a', 'gear_ratio', 'inertia_kg_m2')
STATES = ['current', 'velocity', 'position']


def model(phase_resistance_ohm=None, phase_inductance_h=None, torque_constant_nm_per_a=None, gear_ratio=None,
          inertia_kg_m2=None, inertia_side=None, friction=None):
    """-> dict(a, b, c, states, facts). c measures the output position; the control-plant also offers current and velocity."""
    given = dict(phase_resistance_ohm=phase_resistance_ohm, phase_inductance_h=phase_inductance_h,
                 torque_constant_nm_per_a=torque_constant_nm_per_a, gear_ratio=gear_ratio, inertia_kg_m2=inertia_kg_m2)
    for k in FIELDS:
        v = given[k]
        if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise ValueError('state %s (a number above 0): it is not assumed' % k)
    if inertia_side not in ('motor', 'output'):
        raise ValueError("state inertia_side: 'motor' (the inertia is at the motor shaft, before the gearbox) or 'output'")
    if friction == 'not modelled':
        b = 0.0
    elif isinstance(friction, (int, float)) and not isinstance(friction, bool) and math.isfinite(friction) and friction >= 0:
        b = float(friction)
    else:
        raise ValueError("state friction: the viscous friction at the output shaft in N m s/rad, or the words "
                         "'not modelled' (the control-plant row will say so)")
    R, L, kt, n = float(phase_resistance_ohm), float(phase_inductance_h), float(torque_constant_nm_per_a), float(gear_ratio)
    j = float(inertia_kg_m2) * (n * n if inertia_side == 'motor' else 1.0)
    ke = kt / 1.5
    a = [[-R / L, -ke * n / L, 0.0], [n * kt / j, -b / j, 0.0], [0.0, 1.0, 0.0]]
    facts = dict(electrical_time_constant_s=L / R, back_emf_v_per_rad_s_motor=ke, inertia_at_output_kg_m2=j,
                 torque_per_amp_at_output_nm=n * kt, friction=friction,
                 # speed the back-EMF alone would hold per volt, and the time the speed takes to get there
                 speed_per_volt_rad_s=(n * kt) / (b * R + ke * n * n * kt),
                 mechanical_time_constant_s=j * R / (b * R + ke * n * n * kt))
    return dict(a=a, b=[[1.0 / L], [0.0], [0.0]], c=[[0.0, 0.0, 1.0]], states=list(STATES), facts=facts)


def current_pi(phase_resistance_ohm, phase_inductance_h, bandwidth_hz):
    """The pole-cancelling current PI: kp = L 2 pi f, ki = R 2 pi f (V/A and V/(A s)). The controller's zero sits on
    the winding's pole R/L, leaving a first-order closed loop of bandwidth f."""
    w = 2.0 * math.pi * float(bandwidth_hz)
    return dict(kp=float(phase_inductance_h) * w, ki=float(phase_resistance_ohm) * w)
