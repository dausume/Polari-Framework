"""Ideal rigid/lossless belt coupling to the same signal-driven motor model.

This is an explicitly requested limiting case, not a physical belt validation.
Reduced output inertia and viscous loss reflect by ratio squared; signed output
load torque reflects by ratio. Rotor position is integrated electrically and
mechanically, never replaced with STEP command position.
"""
import hashlib
import json
import math
from mech.custom.analyses import _g, _row
from mech.custom.belt_drive import belt_definition_geometry, _number
from motors.custom.stepper_dynamics import stepper_simulation

MODEL_REVISION = 'ideal-rigid-belt-stepper-v2'


def belt_motor_simulation(manager, definition='', coupling_model='', events_json='[]',
                          duration_s=None, dt_s=None, initial_state_json='{}', output_load_torque_nm=None, run=''):
    try:
        if coupling_model != 'ideal-rigid-lossless':
            raise ValueError('Explicitly select coupling_model=ideal-rigid-lossless; no elastic belt model yet')
        row = _row(manager, 'MechBeltDriveDefinition', definition)
        if row is None:
            raise ValueError('Belt drive definition not found')
        geometry = belt_definition_geometry(manager, definition)
        if not geometry['ok']:
            raise ValueError(geometry['error'])
        load_row = _row(manager, 'MechLoadCase', _g(row,'load_case_ref'))
        if load_row is None:
            raise ValueError('A saved MechLoadCase is required')
        if json.loads(_g(load_row,'loads_json')) != []:
            raise ValueError('Spatial loads cannot be combined with the reduced rotary case')
        dynamics = json.loads(_g(load_row,'rotary_dynamics_json'))
        if not isinstance(dynamics, dict):
            raise ValueError('rotary_dynamics_json must be an object')
        inertia = _number(dynamics['inertia_kg_m2'], 'output load inertia', strict=True)
        viscous = _number(dynamics['viscous_nm_s_per_rad'], 'output viscous loss')
        for field in ('static_friction_nm','kinetic_friction_nm'):
            if _number(dynamics[field], field) != 0:
                raise ValueError('This limiting-case coupling does not support Coulomb friction')
        if not dynamics.get('inertia_basis') or not dynamics.get('loss_basis'):
            raise ValueError('Load inertia and loss basis are required')
        if isinstance(output_load_torque_nm,bool) or not isinstance(output_load_torque_nm,(float,int)) or not math.isfinite(output_load_torque_nm):
            raise ValueError('Explicit finite signed output_load_torque_nm is required')
        ratio = geometry['ratio']
        reflected = dict(inertia_kg_m2=inertia/ratio**2, viscous_nm_s_rad=viscous/ratio**2,
            opposing_torque_nm=output_load_torque_nm/ratio,
            basis={'coupling':coupling_model,'load_case':_g(row,'load_case_ref'), 'source':dynamics})
        motor = stepper_simulation(manager, design=_g(row,'motor_design_ref'), events_json=events_json,
            duration_s=duration_s, dt_s=dt_s, initial_state_json=initial_state_json,
            load_json=json.dumps(reflected))
        if not motor['ok']:
            raise ValueError(motor['error'])
        p = motor['inputs_snapshot']['params']
        outputs = []
        for sample in motor['samples']:
            w, theta = sample['omega_rad_s'], sample['theta_rad']
            detent = p['detent_torque_nm']*math.sin(4*p['electrical_cycles_per_rev']*theta)
            acceleration = (sample['electromagnetic_torque_nm']-detent-
                (p['viscous_nm_s_rad']+reflected['viscous_nm_s_rad'])*w-
                reflected['opposing_torque_nm'])/(p['rotor_inertia_kg_m2']+reflected['inertia_kg_m2'])
            out_w = w/ratio
            torque = inertia*acceleration/ratio + viscous*out_w + output_load_torque_nm
            outputs.append(dict(time_s=sample['time_s'], theta_rad=theta/ratio, omega_rad_s=out_w,
                acceleration_rad_s2=acceleration/ratio, shaft_torque_nm=torque,
                transmitted_power_w=torque*out_w,
                commanded_theta_rad=sample['commanded_theta_rad']/ratio,
                tracking_error_rad=sample['tracking_error_rad']/ratio))
        frozen = dict(definition=definition, definition_revision=_g(row,'revision'),
            geometry=geometry['inputs_snapshot'], motor=motor['inputs_snapshot'],
            load_case=_g(row,'load_case_ref'), load_dynamics=dynamics,
            output_load_torque_nm=output_load_torque_nm, coupling_model=coupling_model,
            model_revision=MODEL_REVISION)
        digest = hashlib.sha256(json.dumps(frozen,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        report = dict(ok=True, geometry=geometry, motor=motor, output_samples=outputs,
            reflected_load=reflected, inputs_snapshot=frozen, input_revision=digest,
            eligibility='provisional', physical_completion_verified=False,
            limitations=['Ideal rigid, lossless transmission only; pulley/belt inertia is omitted.',
                'No belt tension, elasticity, tooth skip, backlash, capacity, thermal or hardware validation.',
                'Output angle is relative to the chosen motor coordinate; no mounting phase is inferred.',
                'Time series are report snapshots; no structural qualification or hardware confirmation.'])
        report['summary'] = dict(numerical_execution_ok=True, eligibility='provisional', physical_completion_verified=False)
        report['checks'] = [dict(name='ideal_geometry',ok=True,note='Catalogue pitch-line geometry only'),
                            dict(name='physical_capacity',ok=None,note='Unassessed; no hardware qualification')]
        if run:
            from mech.objects.motion.MechMotionRun import MechMotionRun
            if not isinstance(run,str) or not run.strip():
                raise ValueError('run must be a nonempty string when supplied')
            encoded = json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False)
            old = _row(manager,'MechMotionRun',run)
            if old is not None:
                if old.inputs_sha256 != digest or old.report_json != encoded:
                    raise ValueError('Coupled run name contains different or edited content')
            else:
                if not callable(getattr(manager,'getObjectTyping',None)):
                    raise ValueError('Saving a coupled run requires a Polari tree manager')
                manager.getObjectTyping(classObj=MechMotionRun)
                MechMotionRun(manager=manager,name=run,load_case_ref=_g(row,'load_case_ref'),
                    engine='polari',engine_version=MODEL_REVISION,drive_source='force-drive',
                    inputs_sha256=digest,report_json=encoded,
                    provenance_json=json.dumps(frozen,sort_keys=True,separators=(',',':'),allow_nan=False),
                    ok=False,confirmation_json='{}')
                from polariApiServer.persist_debounce import schedule_persist
                schedule_persist(manager,reason='belt-motor-simulation')
            report['saved_run'] = run
        return report
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        return dict(ok=False,error=str(exc),physical_completion_verified=False)
