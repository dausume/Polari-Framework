"""Opt-in ideal helical constraint using Polari's existing one-DOF integrator.

No thread contact, fit, friction, preload or tightening model. SI only. Starts
at rest at q=x=0. Positive q is right-handed rotation about the declared positive
axis; RH maps it to positive axial translation, LH to negative translation.
"""
import math
from mech.custom.motion_engine import ENGINE_VERSION, V_EPS, integrate

SCHEMA = 'polari.ideal-helical-dynamics.v1'


def _finite(spec, key, positive=False, default=None):
    value = spec.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{key} must be an explicit finite number')
    if positive and value <= 0:
        raise ValueError(f'{key} must be positive')
    return float(value)


def mass_properties(geometry, *, density_kg_m3):
    """Convert measured solid volume/axis geometric inertia; density is a scenario."""
    if geometry.get('units') != {'volume': 'mm3', 'axis_geometric_inertia': 'mm5'}:
        raise ValueError('geometry units must explicitly be mm3 and mm5')
    rho = _finite({'density_kg_m3': density_kg_m3}, 'density_kg_m3', True)
    volume = _finite(geometry, 'volume_mm3', True)
    inertia = _finite(geometry, 'axis_geometric_inertia_mm5', True)
    converted = {'mass_kg': rho * (volume * 1e-9),
                 'axis_inertia_kg_m2': rho * (inertia * 1e-15)}
    for key in converted:
        _finite(converted, key, True)
    return {**converted,
            'density_kg_m3': rho,
            'material_assignment': None,
            'basis': 'Measured geometry times explicit uniform-density scenario; not identified material'}


def simulate(spec):
    """Constant axial force and affine torque; no limits, initial motion or reversal.

    The shared integrator has a friction-oriented zero-crossing stop branch.
    Restrict generalized torque to one sign so that this adapter never silently
    applies that branch to an ideal freely reversing helical constraint.
    """
    allowed = {'units', 'handedness', 'mass_kg', 'axis_inertia_kg_m2',
               'lead_m_per_turn', 'torque_nm', 'axial_force_n',
               'torque_rate_nm_per_s', 'duration_s', 'dt_s'}
    if set(spec) - allowed:
        raise ValueError('unsupported model fields: ' + ', '.join(sorted(set(spec) - allowed)))
    if spec.get('units') != 'SI':
        raise ValueError('units must explicitly be SI (m, kg, s, rad, N, N*m)')
    if spec.get('handedness') not in ('RH', 'LH'):
        raise ValueError('handedness must be RH or LH')
    mass = _finite(spec, 'mass_kg', True)
    inertia = _finite(spec, 'axis_inertia_kg_m2', True)
    lead = _finite(spec, 'lead_m_per_turn', True)
    torque = _finite(spec, 'torque_nm')
    force = _finite(spec, 'axial_force_n')
    rate = _finite(spec, 'torque_rate_nm_per_s', default=0)
    duration = _finite(spec, 'duration_s', True)
    dt = _finite(spec, 'dt_s', True)
    ratio = duration / dt
    if not math.isfinite(ratio):
        raise ValueError('duration/dt ratio must be finite')
    count = round(ratio)
    if not 1 <= count <= 100000 or not math.isclose(count * dt, duration, rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError('duration_s must be 1..100000 integer dt_s steps')
    h = (1 if spec['handedness'] == 'RH' else -1) * lead / (2 * math.pi)
    effective = inertia + mass * h * h
    if not math.isfinite(effective) or effective <= 0:
        raise ValueError('effective inertia must be finite and positive')
    drive0 = torque + force * h
    drive1 = drive0 + rate * duration
    if not all(math.isfinite(v) for v in (h, drive0, drive1)):
        raise ValueError('derived drive must be finite')
    if h == 0:
        raise ValueError('lead underflows representable signed lead')
    max_acceleration = max(abs(drive0), abs(drive1)) / effective
    if not math.isfinite(max_acceleration * duration * duration):
        raise ValueError('predicted acceleration/displacement must be finite')
    if drive0 < 0 < drive1 or drive1 < 0 < drive0:
        raise ValueError('generalized torque reversal unsupported by this opt-in ideal adapter')
    first_drive = drive0 if drive0 != 0 else rate * dt
    if first_drive != 0 and abs(first_drive) * dt / effective < V_EPS:
        raise ValueError('initial angular impulse is below shared engine velocity threshold; rescale scenario')
    model = {'coord': 'rotary', 'inertia': effective, 'limits': None,
             'friction': {'static': 0, 'kinetic': 0}, 'viscous_c': 0,
             'load': 0, 'gravity_component': 0, 'q0': 0, 'v0': 0}
    drive = {'kind': 'force', 'formula': f'({drive0!r})+({rate!r})*time'}
    result = integrate(model, drive, duration, dt, dt)
    states = []
    torque_work = 0.0
    previous = None
    for step in result['steps']:
        t, q, omega = step['t_s'], step['q'], step['q_dot']
        axial = h * q
        if previous is not None:
            # Trapezoidal torque work over angular displacement. Constant inputs
            # are exact; affine-input numerical residual should converge with dt.
            torque_work += (torque + rate * (previous['t_s'] + t) / 2) * (q - previous['q_rad'])
        translation_energy = .5 * mass * (h * omega) ** 2
        rotation_energy = .5 * inertia * omega ** 2
        force_work = force * axial
        state = {'t_s': t, 'q_rad': q, 'omega_rad_s': omega,
                 'x_m': axial, 'v_m_s': h * omega,
                 'rotational_energy_j': rotation_energy,
                 'translational_energy_j': translation_energy,
                 'kinetic_energy_j': rotation_energy + translation_energy,
                 'torque_work_j': torque_work, 'axial_force_work_j': force_work,
                 'work_energy_residual_j': torque_work + force_work - rotation_energy - translation_energy}
        states.append(state); previous = state
    return {'schema': SCHEMA, 'engine_version': ENGINE_VERSION, 'parameters': dict(spec),
            'signed_lead_m_per_rad': h, 'effective_inertia_kg_m2': effective,
            'model': model, 'drive': drive, 'states': states,
            'limits': ['Ideal frictionless rigid constraint; not thread contact or validated mating geometry',
                       'No material identity, preload, torque-to-clamp-force, tightening or clearance claim',
                       'Rest initial state, unbounded travel, generalized drive must not reverse sign',
                       'Initial nonzero angular impulse must exceed shared engine rest threshold1e-9rad/s',
                       'LH parameter is a mathematical scenario; it does not make an RH CAD asset LH']}
