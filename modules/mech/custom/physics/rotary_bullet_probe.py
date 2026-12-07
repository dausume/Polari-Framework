"""@module mech.custom.physics.rotary_bullet_probe
Independent lossless, one-axis torque comparison: PyBullet / Polari / analytic.

Input JSON contains rotary_dynamics_json (object, or its JSON serialization),
torque_nm, duration_s, time_steps_s (at least two, coarse to fine). The dynamics
use the same six required fields as MechLoadCase. Losses must explicitly be zero.

Run with isolated optional dependencies on PYTHONPATH:
  python3 -m mech.custom.physics.rotary_bullet_probe --input model.json --output-dir result

This is an equivalent inertial rotor, NOT a Voron collision/contact model. Its
centre of mass is exactly on its fixed revolute axis. A 1-kg carrier mass and
isotropic inertia diag(J,J,J) only complete Bullet's body specification; Jzz is
the sole effective generalized inertia. Bullet requires a collision object to
accept inertia updates, so a carrier sphere is created with collision group
and mask both zero. No collisions, gravity, default motor, damping, friction,
joint limits or velocity saturation participate.
Sources: https://github.com/bulletphysics/bullet3/blob/master/examples/pybullet/examples/createMultiBodyLinks.py
https://github.com/bulletphysics/bullet3/blob/master/docs/pybullet_quickstart_guide/PyBulletQuickstartGuide.md.html
"""
import argparse
import csv
import hashlib
from importlib.metadata import version
from importlib.util import find_spec
import json
import math
from pathlib import Path
import platform
from types import SimpleNamespace

from mech.custom.motion_engine import ENGINE_VERSION, integrate
from mech.custom.motion_runs import build_model, ROTARY_ADAPTER_VERSION


def validate(spec):
    raw = spec.get('rotary_dynamics_json', {})
    if isinstance(raw, dict):
        raw = json.dumps(raw)
    case = SimpleNamespace(name='bullet-comparison', assembly_ref='equivalent-rotor',
                           joint_ref='axis', drive='force', formula='',
                           torque_nm=spec.get('torque_nm'), contact_ref='')
    load = SimpleNamespace(assembly_ref='equivalent-rotor', loads_json='[]',
                           rotary_dynamics_json=raw)
    joint = SimpleNamespace(name='axis', assembly_ref='equivalent-rotor', kind='revolute',
                            dof_json='["rz"]', limits_json='{}')
    manager = SimpleNamespace(objectTables={'MechJoint': {'axis': joint}})
    model, ctx = build_model(manager, case, load)
    dynamics = ctx['rotary_dynamics']
    if any(dynamics[key] != 0 for key in
           ('static_friction_nm', 'kinetic_friction_nm', 'viscous_nm_s_per_rad')):
        raise ValueError('This independent comparison supports explicit ideal zero losses only')
    duration = spec.get('duration_s')
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
        raise ValueError('duration_s must be an explicit positive finite number')
    grids = spec.get('time_steps_s')
    if not isinstance(grids, list) or len(grids) < 2:
        raise ValueError('time_steps_s must contain at least two coarse-to-fine grids')
    for i, dt in enumerate(grids):
        if isinstance(dt, bool) or not isinstance(dt, (int, float)) or not math.isfinite(dt) or dt <= 0:
            raise ValueError('Every time step must be a positive finite number')
        steps = round(duration / dt)
        if not 1 <= steps <= 100000 or not math.isclose(steps * dt, duration, abs_tol=1e-12, rel_tol=1e-12):
            raise ValueError('duration_s must be an integer number of steps (1..100000) on each grid')
        if i and dt >= grids[i-1]:
            raise ValueError('time_steps_s must strictly decrease')
    return model, dynamics, float(case.torque_nm), float(duration), grids


def bullet_run(inertia, torque, duration, dt):
    import pybullet as p
    client = p.connect(p.DIRECT)
    try:
        p.resetSimulation(physicsClientId=client)
        p.setGravity(0, 0, 0, physicsClientId=client)
        p.setRealTimeSimulation(0, physicsClientId=client)
        p.setTimeStep(dt, physicsClientId=client)
        p.setPhysicsEngineParameter(numSubSteps=0, physicsClientId=client)
        carrier_radius = math.sqrt(2.5 * inertia)  # sphere I=2/5*m*r², m=1 kg
        shape = p.createCollisionShape(p.GEOM_SPHERE, radius=carrier_radius, physicsClientId=client)
        body = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=-1,
            baseVisualShapeIndex=-1, basePosition=[0, 0, 0],
            linkMasses=[1.0], linkCollisionShapeIndices=[shape], linkVisualShapeIndices=[-1],
            linkPositions=[[0, 0, 0]], linkOrientations=[[0, 0, 0, 1]],
            linkInertialFramePositions=[[0, 0, 0]], linkInertialFrameOrientations=[[0, 0, 0, 1]],
            linkParentIndices=[0], linkJointTypes=[p.JOINT_REVOLUTE],
            linkJointAxis=[[0, 0, 1]], physicsClientId=client)
        p.setCollisionFilterGroupMask(body, 0, collisionFilterGroup=0,
                                     collisionFilterMask=0, physicsClientId=client)
        velocity_cap = max(1.0, 2.0 * abs(torque / inertia * duration))
        p.changeDynamics(body, 0, localInertiaDiagonal=[inertia]*3,
            linearDamping=0, angularDamping=0, jointDamping=0,
            lateralFriction=0, spinningFriction=0, rollingFriction=0,
            maxJointVelocity=velocity_cap, physicsClientId=client)
        info = p.getDynamicsInfo(body, 0, physicsClientId=client)
        if not math.isclose(info[2][2], inertia, rel_tol=1e-12):
            raise RuntimeError('PyBullet did not retain the specified axial inertia')
        p.setJointMotorControl2(body, 0, p.VELOCITY_CONTROL, targetVelocity=0,
                               force=0, physicsClientId=client)
        p.resetJointState(body, 0, targetValue=0, targetVelocity=0, physicsClientId=client)
        rows = [{'t_s': 0.0, 'q': 0.0, 'q_dot': 0.0}]
        for n in range(1, round(duration / dt) + 1):
            p.setJointMotorControl2(body, 0, p.TORQUE_CONTROL, force=torque, physicsClientId=client)
            p.stepSimulation(physicsClientId=client)
            q, v = p.getJointState(body, 0, physicsClientId=client)[:2]
            rows.append({'t_s': n * dt, 'q': q, 'q_dot': v})
        return rows, {'api_version': p.getAPIVersion(), 'effective_inertia_diagonal_kg_m2': list(info[2]),
                      'velocity_cap_rad_s': velocity_cap, 'collisions_enabled': False,
                      'collision_group': 0, 'collision_mask': 0,
                      'equivalent_carrier_sphere_radius_m': carrier_radius,
                      'default_motor_disabled': True, 'gravity_m_s2': [0, 0, 0],
                      'linear_damping': 0, 'angular_damping': 0, 'joint_damping': 0,
                      'carrier_mass_kg': 1.0, 'joint': 'revolute +Z at centre of mass'}
    finally:
        p.disconnect(client)


def compare(spec, output_dir):
    model, dynamics, torque, duration, grids = validate(spec)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    alpha = torque / model['inertia']
    results, files = [], {}
    for i, dt in enumerate(grids):
        bullet, settings = bullet_run(model['inertia'], torque, duration, dt)
        polari = integrate(model, {'kind': 'force', 'value': torque}, duration, dt, dt)['steps']
        if len(bullet) != len(polari):
            raise RuntimeError('Engine sample counts differ')
        samples = []
        for b, p in zip(bullet, polari):
            if not math.isclose(b['t_s'], p['t_s'], abs_tol=1e-10):
                raise RuntimeError('Engine sample times differ')
            t = b['t_s']
            samples.append({'t_s': t, 'analytic_angle_rad': 0.5 * alpha * t*t,
                'analytic_velocity_rad_s': alpha*t, 'bullet_angle_rad': b['q'],
                'bullet_velocity_rad_s': b['q_dot'], 'polari_angle_rad': p['q'],
                'polari_velocity_rad_s': p['q_dot']})
        path = output / f'rotary-dt-{i}.csv'
        with path.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(samples[0]))
            writer.writeheader()
            writer.writerows(samples)
        files[path.name] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size}
        bq = max(abs(s['bullet_angle_rad']-s['analytic_angle_rad']) for s in samples)
        bv = max(abs(s['bullet_velocity_rad_s']-s['analytic_velocity_rad_s']) for s in samples)
        pq = max(abs(s['polari_angle_rad']-s['analytic_angle_rad']) for s in samples)
        pv = max(abs(s['polari_velocity_rad_s']-s['analytic_velocity_rad_s']) for s in samples)
        # Semi-implicit Euler theta overrun is alpha*T*dt/2. Use a stated
        # first-order bound rather than falsely requiring exact trajectory.
        angle_bound = max(1e-10, abs(alpha)*duration*dt)
        roundoff = max(1e-10, abs(alpha)*duration*1e-10)
        results.append({'dt_s': dt, 'samples': len(samples), 'csv': path.name,
            'bullet_max_angle_error_rad': bq, 'bullet_max_velocity_error_rad_s': bv,
            'polari_max_angle_error_rad': pq, 'polari_max_velocity_error_rad_s': pv,
            'bullet_angle_error_bound_rad': angle_bound, 'roundoff_tolerance': roundoff,
            'ok': bq <= angle_bound and max(bv, pq, pv) <= roundoff, 'settings': settings})
    convergence = all(b['bullet_max_angle_error_rad'] <=
                      a['bullet_max_angle_error_rad'] * (b['dt_s']/a['dt_s']) * 1.01 + 1e-10
                      for a, b in zip(results, results[1:]))
    payload = json.dumps(spec, sort_keys=True, separators=(',', ':'), allow_nan=False)
    report = {'ok': all(r['ok'] for r in results) and convergence,
        'scope': 'lossless equivalent one-axis inertia; no real bearing/contact/assembly physics validation',
        'inputs_sha256': hashlib.sha256(payload.encode()).hexdigest(), 'inputs': spec,
        'engine_versions': {'pybullet': version('pybullet'), 'numpy': version('numpy'), 'polari': ENGINE_VERSION,
                            'rotary_adapter': ROTARY_ADAPTER_VERSION, 'python': platform.python_version()},
        'pybullet_binary_sha256': hashlib.sha256(Path(find_spec('pybullet').origin).read_bytes()).hexdigest(),
        'analytic': {'equation': 'J*theta_ddot=tau; theta(0)=omega(0)=0',
                     'alpha_rad_s2': alpha, 'theta_final_rad': alpha*duration**2/2,
                     'omega_final_rad_s': alpha*duration},
        'dt_convergence_ok': convergence, 'runs': results, 'artifacts': files,
        'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (output/'REPORT.json').write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    report = compare(json.loads(Path(args.input).read_text()), args.output_dir)
    print(json.dumps({'ok': report['ok'], 'dt_convergence_ok': report['dt_convergence_ok'],
                      'engine_versions': report['engine_versions'], 'output': args.output_dir}))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
