"""Revision-frozen, resumable discrete electrical operating-case evaluations.

These are finite-duration experiments, not continuous-duty ratings or a smooth
maximum-torque curve. No interpolation/extrapolation is provided. Inputs own
startup state, constant STEP rate, signed load, numerical resolution, driver
settings and acceptance policy. All real hardware validity remains unassessed.
"""
import hashlib
import json
import math
import threading
from pathlib import Path
from motors.custom.stepper_dynamics import simulate, _config, _number, _json, _implementation_revision, MODEL_REVISION
from motors.motor_basis import MotorVerificationRun

ENVELOPE_REVISION = 'stepper-discrete-envelope-v1'
_LOCK = threading.RLock()


def _digest(value):
    return hashlib.sha256(_json(value).encode()).hexdigest()


def _revision():
    return _digest({'electrical':_implementation_revision(),
                    'envelope':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})


def _row(manager, cls, name):
    row = next((r for r in manager.objectTables.get(cls,{}).values() if r.name == name),None)
    if row is None:
        raise ValueError(f'No {cls} named {name!r}')
    return row


def _object(text):
    value=json.loads(text)
    if not isinstance(value,dict):
        raise ValueError('Expected a JSON object')
    _json(value)
    return value


def _fields(value, keys, label):
    if not isinstance(value,dict) or set(value)!=set(keys):
        raise ValueError(label+' requires exactly: '+', '.join(sorted(keys)))


def _events(case, protocol):
    rate=case['step_rate_hz']
    events=[dict(time_s=0.,step=False,direction=1 if rate>=0 else -1,enable=True)]
    if rate == 0:
        return events
    period=1/abs(rate)
    delay=protocol['start_delay_s']
    high=protocol['pulse_high_fraction']*period
    if not math.isfinite(period) or high<=0:
        raise ValueError('Pulse period cannot be represented at this rate')
    # Whole pulses only: do not invent an incomplete final edge/hold interval.
    available=(protocol['duration_s']-delay-high)/period
    count=max(0,math.floor(available)+1)
    if count>50000:
        raise ValueError('Signal event budget exceeded')
    for index in range(count):
        rise=delay+index*period
        fall=rise+high
        if fall>protocol['duration_s']:
            break
        if rise<=events[-1]['time_s'] or fall<=rise:
            raise ValueError('Signal timing cannot be represented at this precision')
        events.extend([dict(time_s=rise,step=True),dict(time_s=fall,step=False)])
    if len(events)==1:
        raise ValueError('Nonzero rate has no complete pulse in the requested duration')
    return events


def _validate(snapshot):
    p,d=snapshot['params'],snapshot['drive']
    _config(p,d)
    protocol=snapshot['protocol']
    _fields(protocol,('duration_s','dt_s','window_s','start_delay_s','pulse_high_fraction','budget'),'protocol')
    for key in ('duration_s','dt_s','window_s','start_delay_s','pulse_high_fraction'):
        _number(protocol[key],key,0,True)
    if protocol['window_s']>protocol['duration_s'] or protocol['start_delay_s']>=protocol['duration_s'] or protocol['pulse_high_fraction']>=1:
        raise ValueError('Invalid experiment window, start delay or pulse high fraction')
    if type(protocol['budget']) is not int or protocol['budget']<=0:
        raise ValueError('Explicit positive integer evaluation budget required')
    policy=snapshot['policy']
    _fields(policy,('speed_error_max_rad_s','tracking_error_max_rad','phase_current_max_a','energy_residual_max_j','provenance'),'policy')
    for key in set(policy)-{'provenance'}:
        _number(policy[key],key,0)
    if not isinstance(policy['provenance'],str) or not policy['provenance'].strip():
        raise ValueError('Policy provenance required')
    cases=snapshot['cases']
    if not isinstance(cases,list) or not 1<=len(cases)<=1000:
        raise ValueError('Declare 1..1000 explicit operating cases')
    names=set()
    for case in cases:
        _fields(case,('name','step_rate_hz','load','initial_state'),'case')
        if not isinstance(case['name'],str) or not case['name'].strip() or case['name'] in names:
            raise ValueError('Case names must be unique nonempty strings')
        names.add(case['name'])
        _number(case['step_rate_hz'],'step_rate_hz')
        _fields(case['load'],('inertia_kg_m2','opposing_torque_nm','viscous_nm_s_rad','basis'),'load')
        for key in ('inertia_kg_m2','viscous_nm_s_rad'):
            _number(case['load'][key],key,0)
        _number(case['load']['opposing_torque_nm'],'opposing_torque_nm')
        if not case['load']['basis']:
            raise ValueError('Load basis required')
        _fields(case['initial_state'],('phase_a_current_a','phase_b_current_a','theta_rad','omega_rad_s'),'initial_state')
        for key,value in case['initial_state'].items():
            _number(value,key)
        events=_events(case,protocol)
        if d['kind']=='pwm-current-regulated':
            from motors.custom.stepper_driver import validate_timing
            validate_timing(events,protocol['duration_s'],d)


def prepare_stepper_envelope(manager, design='', cases_json='[]', protocol_json='{}', policy_json='{}', run=''):
    with _LOCK:
        try:
            if not isinstance(run,str) or not run.strip():
                raise ValueError('A new nonempty run name is required')
            motor=_row(manager,'MotorDesignDefinition',design)
            if motor.topology!='two-phase-pm-stepper':
                raise ValueError('Only explicitly supported two-phase PM models can be evaluated')
            snapshot=dict(design=design,topology=motor.topology,provenance_id=motor.provenance_id,
                params=_object(motor.params_json),drive=_object(motor.drive_json),
                cases=json.loads(cases_json),protocol=_object(protocol_json),policy=_object(policy_json),
                model_revision=MODEL_REVISION,envelope_revision=ENVELOPE_REVISION,implementation_revision=_revision())
            _validate(snapshot)
            fingerprint=_digest(snapshot)
            old=next((r for r in manager.objectTables.get('MotorVerificationRun',{}).values() if r.name==run),None)
            if old is not None:
                if old.kind!='sim-operating-envelope' or old.input_revision!=fingerprint or old.inputs_json!=_json(snapshot):
                    raise ValueError('Run exists with different inputs or kind; use a new name')
            else:
                if not callable(getattr(manager,'getObjectTyping',None)):
                    raise ValueError('Saving an envelope requires a Polari tree manager')
                manager.getObjectTyping(classObj=MotorVerificationRun)
                results=dict(case_results=[],stop_reason='not_started')
                MotorVerificationRun(manager=manager,name=run,design_ref=design,kind='sim-operating-envelope',
                    steps_commanded=0,steps_taken=None,clock_error_s=None,
                    input_revision=fingerprint,model_revision=MODEL_REVISION,
                    inputs_json=_json(snapshot),result_json=_json(results),result_revision=_digest(results),
                    notes='Finite-duration synthetic or source-parameterized model cases; never a physical motor rating.')
                from polariApiServer.persist_debounce import schedule_persist
                schedule_persist(manager,reason='prepare-stepper-envelope')
            return dict(ok=True,run=run,input_revision=fingerprint,domain_size=len(snapshot['cases']),
                        budget=snapshot['protocol']['budget'],created=old is None,hardware_validated=False)
        except (ValueError,TypeError,KeyError,OverflowError) as exc:
            return dict(ok=False,error=str(exc))


def _load(manager,run,check_code=True):
    row=_row(manager,'MotorVerificationRun',run)
    if row.kind!='sim-operating-envelope':
        raise ValueError('Not an operating-envelope run')
    snapshot=_object(row.inputs_json)
    if row.design_ref!=snapshot['design'] or row.model_revision!=snapshot['model_revision']:
        raise ValueError('Envelope row metadata differs from frozen inputs')
    if row.input_revision!=_digest(snapshot):
        raise ValueError('Envelope input integrity check failed')
    if check_code and (snapshot['envelope_revision']!=ENVELOPE_REVISION or snapshot['implementation_revision']!=_revision()):
        raise ValueError('Model implementation changed; prepare a new envelope')
    results=_object(row.result_json)
    if row.result_revision!=_digest(results):
        raise ValueError('Envelope result integrity check failed')
    evaluated=results['case_results']
    if not isinstance(evaluated,list) or len(evaluated)>min(len(snapshot['cases']),snapshot['protocol']['budget']):
        raise ValueError('Invalid envelope cursor')
    for index,result in enumerate(evaluated):
        if not isinstance(result,dict) or result.get('case_revision')!=_digest(snapshot['cases'][index]):
            raise ValueError('Results do not match the frozen case prefix')
    return row,snapshot,results


def _angle_at(samples,time):
    for a,b in zip(samples,samples[1:]):
        if a['time_s']<=time<=b['time_s']:
            return a['theta_rad']+(b['theta_rad']-a['theta_rad'])*(time-a['time_s'])/(b['time_s']-a['time_s'])
    raise ValueError('Window start outside simulated time series')


def _evaluate(snapshot,case):
    revision=_digest(case)
    p=snapshot['protocol']
    try:
        report=simulate(snapshot['params'],snapshot['drive'],_events(case,p),p['duration_s'],p['dt_s'],case['initial_state'],case['load'])
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        return dict(case_name=case['name'],case_revision=revision,status='refused',error=str(exc),hardware_validated=False)
    end=report['samples'][-1]
    speed=(end['theta_rad']-_angle_at(report['samples'],p['duration_s']-p['window_s']))/p['window_s']
    target=case['step_rate_hz']*math.pi/(2*snapshot['params']['electrical_cycles_per_rev']*snapshot['drive']['microsteps'])
    metrics=dict(mean_speed_rad_s=speed,target_speed_rad_s=target,speed_error_rad_s=abs(speed-target),
        max_tracking_error_rad=report['max_tracking_error_rad'],max_phase_current_a=report['max_phase_current_a'],
        energy_residual_j=abs(report['energy']['balance_residual_j']))
    mapping={'speed_error_rad_s':'speed_error_max_rad_s','max_tracking_error_rad':'tracking_error_max_rad',
             'max_phase_current_a':'phase_current_max_a','energy_residual_j':'energy_residual_max_j'}
    checks=[dict(metric=k,value=metrics[k],limit=snapshot['policy'][limit],ok=metrics[k]<=snapshot['policy'][limit])
            for k,limit in mapping.items()]
    checks.append(dict(metric='electrical_cycle_slip_observed',value=report['electrical_cycle_slip_observed'],
                       limit=False,ok=not report['electrical_cycle_slip_observed']))
    return dict(case_name=case['name'],case_revision=revision,status='passed' if all(c['ok'] for c in checks) else 'failed',
        metrics=metrics,checks=checks,steps_commanded=report['steps_commanded'],energy=report['energy'],
        voltage_saturation_observed=report['voltage_saturation_observed'],hardware_validated=False,
        extrema_basis=report['extrema_basis'],
        limitation='Finite-duration model checks only; no continuous-duty, thermal, capacity or hardware rating.')


def execute_stepper_envelope(manager, run='', batch_size=1):
    with _LOCK:
        try:
            if type(batch_size) is not int or not 1<=batch_size<=10:
                raise ValueError('batch_size must be an integer 1..10')
            row,snapshot,results=_load(manager,run)
            limit=min(len(snapshot['cases']),snapshot['protocol']['budget'])
            start=len(results['case_results'])
            for index in range(start,min(start+batch_size,limit)):
                results['case_results'].append(_evaluate(snapshot,snapshot['cases'][index]))
            count=len(results['case_results'])
            reason='domain_exhausted' if count==len(snapshot['cases']) else 'budget_exhausted' if count==limit else 'batch_complete'
            results['stop_reason']=reason
            if count!=start:
                encoded=_json(results)
                row.result_json=encoded
                row.result_revision=_digest(results)
                row.steps_commanded=sum(c.get('steps_commanded',0) for c in results['case_results'])
                row.duration_s=sum(c['status']!='refused' for c in results['case_results'])*snapshot['protocol']['duration_s']
                from polariApiServer.persist_debounce import schedule_persist
                schedule_persist(manager,reason='execute-stepper-envelope')
            return dict(ok=True,run=run,input_revision=row.input_revision,domain_size=len(snapshot['cases']),
                evaluated_count=count,budget=snapshot['protocol']['budget'],exhaustive=count==len(snapshot['cases']),
                stop_reason=reason,case_results=results['case_results'],hardware_validated=False,
                limitation='Discrete evaluated cases only. No interpolation, extrapolation or global torque-speed rating.')
        except (ValueError,TypeError,KeyError,OverflowError) as exc:
            return dict(ok=False,error=str(exc))


def lookup_stepper_envelope(manager, run='', input_revision='', case_json='{}'):
    """Exact full-case lookup, pinned to a complete input/model/policy revision."""
    try:
        row,snapshot,results=_load(manager,run,check_code=False)
        if not input_revision or input_revision!=row.input_revision:
            raise ValueError('Supply the exact envelope input_revision')
        requested=_object(case_json)
        revision=_digest(requested)
        result=next((r for r in results['case_results'] if r['case_revision']==revision),None)
        if result is None:
            raise ValueError('Case is not evaluated in this envelope; no interpolation or extrapolation')
        return dict(ok=True,result=result,inputs_snapshot=snapshot,input_revision=row.input_revision,
            model_implementation_current=snapshot['implementation_revision']==_revision(),hardware_validated=False)
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        return dict(ok=False,error=str(exc))
