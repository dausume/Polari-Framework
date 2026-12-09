"""Exact finite motor-envelope case binding for a single ideal belt duty.

No interpolation, torque-capacity inference or multi-duty aggregation. A case
must match the required rate, reflected load and startup state; missing cases
stay unassessed. The motor's evidence/model/driver are frozen during preparation.
"""
import json
import math
from mech.custom.analyses import _g, _row

DUTY_METRICS = {'output_speed_error_rad_s':'rad/s', 'output_tracking_error_rad':'rad',
                'motor_phase_current_a':'A'}
_FIELDS = {'name','kind','coupling_model','envelope_ref','envelope_input_revision','load_case_ref',
           'target_output_speed_rad_s','output_load_torque_nm','initial_state'}


def freeze_envelopes(manager,duties,definition):
    """Only this implemented kind resolves evidence; other kinds refuse execution."""
    from motors.custom.stepper_envelope import _load
    envelopes=[]
    for duty in duties:
        if duty.get('kind')!='finite-envelope-case':
            continue
        row,snapshot,results=_load(manager,duty.get('envelope_ref',''))
        if row.input_revision!=duty.get('envelope_input_revision'):
            raise ValueError('Duty must pin the exact motor envelope input revision')
        motor=_row(manager,'MotorDesignDefinition',_g(definition,'motor_design_ref'))
        if motor is None or snapshot['design']!=_g(motor,'name'):
            raise ValueError('Envelope motor differs from the belt drive motor')
        if (snapshot['params']!=json.loads(_g(motor,'params_json')) or
                snapshot['drive']!=json.loads(_g(motor,'drive_json')) or
                snapshot['topology']!=_g(motor,'topology') or snapshot['provenance_id']!=_g(motor,'provenance_id')):
            raise ValueError('Envelope was derived from different motor/driver evidence')
        envelopes.append(dict(run=row.name,input_revision=row.input_revision,result_revision=row.result_revision,
                              snapshot=snapshot,results=results))
    return envelopes


def _finite(value,label,minimum=None):
    if type(value) not in (int,float) or not math.isfinite(value) or (minimum is not None and value<minimum):
        raise ValueError('Invalid finite duty quantity: '+label)
    return value


def validate_duty(snapshot):
    duties=json.loads(snapshot['specification']['duty_cases_json'])
    if not duties:
        return None
    if len(duties)!=1 or not isinstance(duties[0],dict) or set(duties[0])!=_FIELDS:
        raise ValueError('Only one explicit finite-envelope-case duty is implemented; aggregation is not inferred')
    duty=duties[0]
    if duty['kind']!='finite-envelope-case' or duty['coupling_model']!='ideal-rigid-lossless':
        raise ValueError('Select finite-envelope-case with explicit ideal-rigid-lossless coupling')
    for key in ('name','envelope_ref','envelope_input_revision','load_case_ref'):
        if not isinstance(duty[key],str) or not duty[key].strip():
            raise ValueError('Missing duty reference/name: '+key)
    for key in ('target_output_speed_rad_s','output_load_torque_nm'):
        _finite(duty[key],key)
    initial=duty['initial_state']
    if not isinstance(initial,dict) or set(initial)!={'phase_a_current_a','phase_b_current_a','theta_rad','omega_rad_s'}:
        raise ValueError('Explicit complete motor initial_state required for duty matching')
    for key,value in initial.items():_finite(value,key)
    loads=snapshot['operating_references']['MechLoadCase']
    load=next((r for r in loads if r['name']==duty['load_case_ref']),None)
    if load is None or json.loads(load['loads_json'])!=[]:
        raise ValueError('Duty requires a reduced rotary load, without spatial loads')
    dynamics=json.loads(load['rotary_dynamics_json'])
    if not isinstance(dynamics,dict):
        raise ValueError('Invalid reduced rotary load')
    if _finite(dynamics.get('inertia_kg_m2'),'load inertia',0)<=0:
        raise ValueError('Load inertia must be positive')
    _finite(dynamics.get('viscous_nm_s_per_rad'),'load viscous loss',0)
    for key in ('static_friction_nm','kinetic_friction_nm'):
        if _finite(dynamics.get(key),key,0)!=0:
            raise ValueError('Finite envelope duty does not model Coulomb friction')
    if not dynamics.get('inertia_basis') or not dynamics.get('loss_basis'):
        raise ValueError('Explicit inertia/loss basis required')
    envelope=next((e for e in snapshot.get('motor_envelopes',[]) if e['run']==duty['envelope_ref'] and
                   e['input_revision']==duty['envelope_input_revision']),None)
    if envelope is None:
        raise ValueError('Frozen motor envelope missing')
    return duty,dynamics,envelope


def evaluate_duty(snapshot,geometry):
    validated=validate_duty(snapshot)
    if validated is None:
        return {},None
    duty,dynamics,envelope=validated
    def unassessed(reason):
        return {},dict(name='motor_duty',status='unassessed',reason=reason,
                       duty=duty['name'],envelope_revision=envelope['input_revision'])
    if not geometry['ok']:
        return unassessed('Geometry refused before motor duty evaluation')
    ratio=geometry['ratio'];model=envelope['snapshot']
    expected_rate=duty['target_output_speed_rad_s']*ratio*2*model['params']['electrical_cycles_per_rev']*model['drive']['microsteps']/math.pi
    expected_load=dict(inertia_kg_m2=dynamics['inertia_kg_m2']/ratio**2,
        viscous_nm_s_rad=dynamics['viscous_nm_s_per_rad']/ratio**2,
        opposing_torque_nm=duty['output_load_torque_nm']/ratio)
    def same(a,b):
        # Roundoff only for unit/reflection arithmetic, not an operating range.
        return math.isclose(a,b,rel_tol=1e-12,abs_tol=0.)
    matches=[(i,c) for i,c in enumerate(model['cases']) if same(c['step_rate_hz'],expected_rate) and
        all(same(c['load'][k],v) for k,v in expected_load.items()) and
        all(same(c['initial_state'][k],v) for k,v in duty['initial_state'].items())]
    if len(matches)!=1:
        return unassessed('No unique exact rate/reflected-load/startup case; no interpolation')
    index,case=matches[0]
    results=envelope['results']['case_results']
    if index>=len(results):
        return unassessed('Matching case has not been evaluated within the envelope budget')
    result=results[index]
    if result['status']=='refused':
        return unassessed('Electrical solver refused matching case: '+result['error'])
    metrics=result['metrics']
    values=dict(output_speed_error_rad_s=abs(metrics['mean_speed_rad_s']/ratio-duty['target_output_speed_rad_s']),
        output_tracking_error_rad=metrics['max_tracking_error_rad']/ratio,
        motor_phase_current_a=metrics['max_phase_current_a'])
    return values,dict(name='motor_duty',status='pass' if result['status']=='passed' else 'fail',
        duty=duty['name'],case=case,case_result=result,protocol=model['protocol'],policy=model['policy'],
        envelope_revision=envelope['input_revision'],hardware_validated=False,
        reason='Finite electrical model experiment only; no physical qualification')
