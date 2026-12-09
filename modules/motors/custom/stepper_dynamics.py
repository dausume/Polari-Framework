"""Signal-driven two-phase PM model; constant L, no mutual inductance.

Conventions: electrical angle p*theta; positive phase A current aligns theta=0.
e=(-K*w*sin(p*theta), K*w*cos(p*theta)), T=K*(-ia*sin+ib*cos).
L di/dt = v-Ri-e, J dw/dt=T-Tdetent-Bw-load, dtheta/dt=w.
Equations reference: https://www.mathworks.com/help/simscape-electrical/ref/steppermotor.html
No variable-reluctance hybrid contribution, saturation, iron loss or thermal
model. Do not label this a calibrated hybrid motor model. Every parameter is
explicit, including zero losses/detent. Only synthetic fixtures ship here.
"""
import hashlib
import json
import math

MODEL_REVISION = 'two-phase-pm-rk4-v2'
TOPOLOGY = 'two-phase-pm-stepper'


def _implementation_revision():
    from pathlib import Path
    from motors.custom import stepper_driver
    return hashlib.sha256((Path(__file__).read_bytes() + b'\0' +
                           Path(stepper_driver.__file__).read_bytes())).hexdigest()


def _number(value, name, minimum=None, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + ' must be finite numeric data')
    if minimum is not None and (value < minimum or (positive and value == minimum)):
        raise ValueError(name + ' outside allowed range')
    return float(value)


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _positive(data, key):
    return _number(data[key], key, 0, True)


def _config(params, drive):
    if not isinstance(params, dict) or not isinstance(drive, dict):
        raise ValueError('Motor and driver configuration must be objects')
    for key in ('resistance_ohm', 'inductance_h', 'torque_constant_nm_a', 'rotor_inertia_kg_m2'):
        _positive(params, key)
    for key in ('viscous_nm_s_rad', 'detent_torque_nm'):
        _number(params[key], key, 0)
    if type(params['electrical_cycles_per_rev']) is not int or params['electrical_cycles_per_rev'] <= 0:
        raise ValueError('electrical_cycles_per_rev must be a positive integer')
    for key in ('supply_voltage_v', 'current_limit_a', 'regulation_time_s'):
        _positive(drive, key)
    if type(drive['microsteps']) is not int or drive['microsteps'] <= 0:
        raise ValueError('microsteps must be a positive integer')
    _number(drive['initial_phase_rad'], 'initial_phase_rad')
    if drive.get('kind') not in ('averaged-current-regulated', 'pwm-current-regulated') or drive.get('disable_mode') != 'short':
        raise ValueError('Select averaged or PWM current regulation with explicit short disable mode')
    if drive['kind'] == 'pwm-current-regulated':
        _positive(drive, 'pwm_period_s')
        if drive.get('pwm_mode') not in ('signed-zero', 'bipolar'):
            raise ValueError('PWM requires explicit signed-zero or bipolar voltage schedule')
    for data in (params, drive):
        if not isinstance(data.get('evidence'), dict) or not data['evidence']:
            raise ValueError('Motor and driver need explicit evidence metadata (synthetic allowed, never measured by implication)')
    return params, drive


def _powers(state, params, drive, phase, enabled, load, inertia, load_viscous=0., voltage_override=None):
    ia, ib, theta, omega = state[:4]
    angle = params['electrical_cycles_per_rev'] * theta
    s, c = math.sin(angle), math.cos(angle)
    k, r, inductance = params['torque_constant_nm_a'], params['resistance_ohm'], params['inductance_h']
    ea, eb = -k * omega * s, k * omega * c
    refs = (drive['current_limit_a'] * math.cos(phase), drive['current_limit_a'] * math.sin(phase))
    # Approximate proportional current loop with resistive feed-forward.
    # Saturation constrains voltage, never clamps the physical current state.
    raw = [r * ref + inductance / drive['regulation_time_s'] * (ref - current)
           for ref, current in zip(refs, (ia, ib))] if enabled else [0., 0.]
    supply = drive['supply_voltage_v']
    va, vb = ([max(-supply, min(supply, v)) for v in raw]
              if voltage_override is None else voltage_override)
    torque = k * (-ia * s + ib * c)
    detent = params['detent_torque_nm'] * math.sin(4 * angle)
    friction = params['viscous_nm_s_rad'] * omega
    derivative = [(va-r*ia-ea)/inductance, (vb-r*ib-eb)/inductance, omega,
                  (torque-detent-friction-load-load_viscous*omega)/inertia,
                  va*ia+vb*ib, r*(ia*ia+ib*ib), friction*omega, (load+load_viscous*omega)*omega]
    return derivative, dict(phase_voltage_v=[va, vb], phase_current_a=[ia, ib],
        phase_reference_a=list(refs) if enabled else [0., 0.], electromagnetic_torque_nm=torque,
        back_emf_v=[ea, eb], voltage_saturated=any(abs(v)>supply for v in raw))


def _stored(state, params, inertia):
    ia, ib, theta, omega = state[:4]
    p = params['electrical_cycles_per_rev']
    return (.5*params['inductance_h']*(ia*ia+ib*ib) + .5*inertia*omega*omega +
            params['detent_torque_nm']/(4*p)*(1-math.cos(4*p*theta)))


def simulate(params, drive, events, duration_s, dt_s, initial_state, load):
    """Pure transient solver. Event levels are right-continuous, SI timebase.

    Event zero must specify STEP=False, DIR=+/-1, ENABLE=bool. Subsequent
    timestamps strictly increase; at a rising STEP, new DIR/ENABLE levels
    apply first. Events split RK4 intervals exactly. Disable shorts both
    windings at zero volts (ideal braking), not high impedance hardware.
    Load torque is signed external opposing torque; not a friction surrogate.
    """
    _config(params, drive)
    duration = _number(duration_s, 'duration_s', 0, True)
    dt = _number(dt_s, 'dt_s', 0, True)
    for key in ('inertia_kg_m2', 'opposing_torque_nm'):
        _number(load[key], key, 0 if key == 'inertia_kg_m2' else None)
    load_viscous = _number(load['viscous_nm_s_rad'], 'load viscous_nm_s_rad', 0)
    if not load.get('basis'):
        raise ValueError('Explicit load basis is required, including an unloaded ideal case')
    inertia = params['rotor_inertia_kg_m2'] + load['inertia_kg_m2']
    state = [_number(initial_state[key], key) for key in ('phase_a_current_a', 'phase_b_current_a', 'theta_rad', 'omega_rad_s')] + [0.]*4
    # Accuracy screening is not a convergence claim. Also bound electrical
    # rotation per step during integration and require convergence tests.
    if dt > min(params['inductance_h']/params['resistance_ohm'], drive['regulation_time_s'])/10:
        raise ValueError('dt_s exceeds one tenth of the electrical/control time constant')
    if not isinstance(events, list) or not events:
        raise ValueError('A nonempty signal event list is required')
    previous = -1.
    for event in events:
        if not isinstance(event, dict) or set(event)-{'time_s','step','direction','enable'}:
            raise ValueError('Unsupported signal event fields')
        t = _number(event['time_s'], 'event time_s', 0)
        if t <= previous or t > duration:
            raise ValueError('Event times must strictly increase within duration')
        previous = t
        for field in ('step','enable'):
            if field in event and type(event[field]) is not bool:
                raise ValueError(field + ' must be boolean')
        if 'direction' in event and (type(event['direction']) is not int or event['direction'] not in (-1,1)):
            raise ValueError('direction must be +1 or -1')
        if len(event) == 1:
            raise ValueError('An event must change or specify signal levels')
    if events[0].get('time_s') != 0 or set(events[0]) != {'time_s','step','direction','enable'} or events[0]['step']:
        raise ValueError('Initial event must specify time zero and all levels, with STEP low')
    pwm = None
    if drive['kind'] == 'pwm-current-regulated':
        from motors.custom.stepper_driver import PwmBridge, validate_timing
        validate_timing(events, duration, drive)
        pwm = PwmBridge(drive)
    estimated = math.ceil(duration/dt)+len(events)
    if pwm is not None:
        estimated += 3*math.ceil(duration/pwm.period)
    if estimated > 200000:
        raise ValueError('Integration budget exceeded; split the requested experiment')
    phase = drive['initial_phase_rad']
    levels = {'step':False,'enable':False,'direction':1}
    time, cursor, steps, pulses, intervals = 0., 0, 0, 0, 0
    initial_energy = _stored(state, params, inertia)
    samples, max_error, max_current, saturated = [], 0., 0., False
    while True:
        if cursor < len(events) and events[cursor]['time_s'] == time:
            event = events[cursor]
            old_step = levels['step']
            levels.update({k:v for k,v in event.items() if k != 'time_s'})
            if levels['step'] and not old_step and levels['enable']:
                increment = levels['direction']
                steps += increment
                pulses += 1
                phase += increment * math.pi/(2*drive['microsteps'])
            cursor += 1
        if pwm is not None:
            if time == pwm.next_frame:
                _, control = _powers(state, params, drive, phase, levels['enable'], load['opposing_torque_nm'], inertia, load_viscous)
                pwm.latch(time, control['phase_voltage_v'], control['voltage_saturated'], levels['enable'])
            if not levels['enable']:
                pwm.disable()
        voltage_override = pwm.voltages(time) if pwm is not None else None
        derivative, electrical = _powers(state, params, drive, phase, levels['enable'], load['opposing_torque_nm'], inertia, load_viscous, voltage_override)
        if pwm is not None:
            electrical.update(voltage_saturated=pwm.saturated, pwm_frame=pwm.index,
                              frame_average_voltage_v=list(pwm.average))
        commanded = phase / params['electrical_cycles_per_rev']
        error = commanded-state[2]  # unwrapped: do not hide lost whole cycles
        max_error = max(max_error, abs(error))
        max_current = max(max_current, abs(state[0]), abs(state[1]))
        saturated = saturated or electrical['voltage_saturated']
        samples.append(dict(time_s=time, theta_rad=state[2], omega_rad_s=state[3],
            commanded_theta_rad=commanded, tracking_error_rad=error, **electrical))
        if time == duration:
            break
        boundary = min(duration, events[cursor]['time_s'] if cursor < len(events) else duration)
        if pwm is not None:
            boundary = min(boundary, pwm.boundary(time))
        end = min(time+dt, boundary)
        h = end-time
        if h <= 0 or abs(state[3])*params['electrical_cycles_per_rev']*h > .05:
            raise ValueError('Time resolution insufficient; reduce dt_s')
        def rhs(y):
            return _powers(y, params, drive, phase, levels['enable'], load['opposing_torque_nm'], inertia, load_viscous, voltage_override)[0]
        k1 = derivative
        stage2 = [y+h*k/2 for y,k in zip(state,k1)]
        k2 = rhs(stage2)
        stage3 = [y+h*k/2 for y,k in zip(state,k2)]
        k3 = rhs(stage3)
        stage4 = [y+h*k for y,k in zip(state,k3)]
        k4 = rhs(stage4)
        stages = (state, stage2, stage3, stage4)
        p = params['electrical_cycles_per_rev']
        max_speed = max(abs(y[3]) for y in stages)
        current_bound = max(drive['current_limit_a'], *(math.hypot(y[0], y[1]) for y in stages))
        stiffness_bound = p*(params['torque_constant_nm_a']*current_bound + 4*params['detent_torque_nm'])
        if max_speed*p*h > .05 or h*math.sqrt(stiffness_bound/inertia) > .05:
            raise ValueError('Mechanical/electrical-angle resolution insufficient; reduce dt_s')
        state = [y+h*(a+2*b+2*c+d)/6 for y,a,b,c,d in zip(state,k1,k2,k3,k4)]
        if not all(math.isfinite(v) for v in state):
            raise ValueError('Nonfinite integration state')
        time = end
        intervals += 1
        if intervals > 200000:
            raise ValueError('Integration budget exceeded')
    energy = dict(electrical_work_j=state[4], copper_loss_j=state[5],
        viscous_loss_j=state[6], load_work_j=state[7], stored_energy_change_j=_stored(state,params,inertia)-initial_energy)
    energy['balance_residual_j'] = energy['electrical_work_j']-sum(energy[k] for k in
        ('copper_loss_j','viscous_loss_j','load_work_j','stored_energy_change_j'))
    return dict(ok=True, model_revision=MODEL_REVISION, samples=samples,
        steps_commanded=pulses, commanded_microstep_offset=steps, integration_intervals=intervals, energy=energy,
        max_tracking_error_rad=max_error, max_phase_current_a=max_current,
        extrema_basis='sampled integration and event boundaries; not certified continuous extrema',
        voltage_saturation_observed=saturated,
        electrical_cycle_slip_observed=max_error*params['electrical_cycles_per_rev'] >= 2*math.pi,
        physical_completion_verified=False, hardware_validated=False, driver_fidelity=drive['kind'],
        limitations=['Constant-inductance sinusoidal PM approximation; no hybrid reluctance or mutual coupling.',
            'Ideal reversible supply; no droop, dead time, transistor/diode loss, blanking or vendor chopper logic.',
            'PWM samples the current controller at carrier boundaries; signed-zero or bipolar schedule is explicit.'
            if pwm is not None else 'Averaged current loop; no switching waveform verification.',
            'Disable shorts windings; actual driver decay/disable behavior is not represented.',
            'current_limit_a sets reference amplitude, not a hard physical current clamp or protection rating.',
            'No thermal, iron-loss, saturation, belt compliance or hardware validation.',
            'Cycle-slip flag is an unwrapped tracking-error diagnostic, not a calibrated stall detector.'])


def stepper_simulation(manager, design='', events_json='[]', duration_s=None, dt_s=None,
                       initial_state_json='{}', load_json='{}', run=''):
    """Generic analysis of an existing motor row; returns frozen evidence/report."""
    try:
        rows = getattr(manager, 'objectTables', {}).get('MotorDesignDefinition', {})
        row = next((r for r in rows.values() if getattr(r,'name','') == design), None)
        if row is None or row.topology != TOPOLOGY:
            raise ValueError('Select a MotorDesignDefinition with topology=' + TOPOLOGY)
        params, drive = json.loads(row.params_json), json.loads(row.drive_json)
        events, initial, load = json.loads(events_json), json.loads(initial_state_json), json.loads(load_json)
        if not isinstance(initial, dict) or not isinstance(load, dict):
            raise ValueError('Initial state and load must be objects')
        frozen = dict(design=design, topology=row.topology, provenance_id=row.provenance_id,
            params=params, drive=drive, events=events, duration_s=duration_s, dt_s=dt_s,
            initial_state=initial, load=load, model_revision=MODEL_REVISION,
            implementation_revision=_implementation_revision())
        revision = hashlib.sha256(_json(frozen).encode()).hexdigest()
        report = simulate(params, drive, events, duration_s, dt_s, initial, load)
        report.update(inputs_snapshot=frozen, input_revision=revision)
        if run:
            from motors.motor_basis import MotorVerificationRun
            if not isinstance(run, str) or not run.strip():
                raise ValueError('run must be a nonempty string when supplied')
            old = next((r for r in manager.objectTables.get('MotorVerificationRun', {}).values()
                        if r.name == run), None)
            if old is not None:
                expected_kind = 'sim-electrical-pwm' if drive['kind'] == 'pwm-current-regulated' else 'sim-electrical-averaged'
                if (old.kind != expected_kind or old.design_ref != design or old.model_revision != MODEL_REVISION or
                        old.input_revision != revision or old.inputs_json != _json(frozen) or old.result_json != _json(report)):
                    raise ValueError('Run name already contains different or edited content')
            else:
                if not callable(getattr(manager, 'getObjectTyping', None)):
                    raise ValueError('Saving a motor run requires a Polari tree manager')
                manager.getObjectTyping(classObj=MotorVerificationRun)
                MotorVerificationRun(manager=manager, name=run, design_ref=design,
                    kind=('sim-electrical-pwm' if drive['kind'] == 'pwm-current-regulated' else 'sim-electrical-averaged'), steps_commanded=report['steps_commanded'],
                    steps_taken=None, clock_error_s=None, duration_s=duration_s,
                    input_revision=revision, model_revision=MODEL_REVISION,
                    inputs_json=_json(frozen), result_json=_json(report),
                    notes='Synthetic or caller-sourced model; no hardware qualification. See evidence snapshot.')
                from polariApiServer.persist_debounce import schedule_persist
                schedule_persist(manager, reason='motor-stepper-simulation')
            report['saved_run'] = run
        return report
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        return dict(ok=False, error=str(exc), physical_completion_verified=False)


def _mean_phase_current(report, start, end):
    integral = [0., 0.]
    for a, b in zip(report['samples'], report['samples'][1:]):
        lo, hi = max(start, a['time_s']), min(end, b['time_s'])
        if hi <= lo:
            continue
        span = b['time_s']-a['time_s']
        for phase in (0, 1):
            first, last = a['phase_current_a'][phase], b['phase_current_a'][phase]
            slope = (last-first)/span
            integral[phase] += (hi-lo)*(first+slope*((lo+hi)/2-a['time_s']))
    return [value/(end-start) for value in integral]


def compare_stepper_drivers(manager, design='', events_json='[]', duration_s=None, dt_s=None,
                            initial_state_json='{}', load_json='{}', comparison_window_s=None,
                            tolerances_json='{}'):
    """Compare PWM and averaged versions of the same explicitly configured case.

    Caller supplies absolute tolerances; agreement is not hardware validation.
    Mean phase currents use time-weighted piecewise-linear quadrature over the
    final specified window, not an unweighted average of nonuniform samples.
    """
    try:
        rows = getattr(manager, 'objectTables', {}).get('MotorDesignDefinition', {})
        row = next((r for r in rows.values() if getattr(r,'name','') == design), None)
        if row is None or row.topology != TOPOLOGY:
            raise ValueError('Select an explicit two-phase PM motor design')
        params, drive = json.loads(row.params_json), json.loads(row.drive_json)
        if not isinstance(drive,dict):
            raise ValueError('Driver configuration must be an object')
        if drive.get('kind') != 'pwm-current-regulated':
            raise ValueError('Comparison requires an explicitly configured PWM driver')
        duration = _number(duration_s,'duration_s',0,True)
        window = _number(comparison_window_s,'comparison_window_s',0,True)
        if window > duration:
            raise ValueError('Comparison window exceeds duration')
        tolerance = json.loads(tolerances_json)
        keys = {'angle_rad','speed_rad_s','mean_phase_current_a','energy_residual_j'}
        if not isinstance(tolerance,dict) or set(tolerance) != keys:
            raise ValueError('Declare all four comparison tolerances explicitly')
        for key in keys:
            _number(tolerance[key],key,0)
        events, initial, load = json.loads(events_json), json.loads(initial_state_json), json.loads(load_json)
        if not isinstance(initial,dict) or not isinstance(load,dict):
            raise ValueError('Initial state and load must be objects')
        pwm = simulate(params,drive,events,duration,dt_s,initial,load)
        averaged_drive = dict(drive,kind='averaged-current-regulated')
        averaged = simulate(params,averaged_drive,events,duration,dt_s,initial,load)
        means = [_mean_phase_current(r,duration-window,duration) for r in (pwm,averaged)]
        differences = {
            'angle_rad':abs(pwm['samples'][-1]['theta_rad']-averaged['samples'][-1]['theta_rad']),
            'speed_rad_s':abs(pwm['samples'][-1]['omega_rad_s']-averaged['samples'][-1]['omega_rad_s']),
            'mean_phase_current_a':max(abs(a-b) for a,b in zip(*means)),
            'energy_residual_j':max(abs(r['energy']['balance_residual_j']) for r in (pwm,averaged))}
        checks = {key:dict(value=differences[key],limit=tolerance[key],ok=differences[key]<=tolerance[key])
                  for key in sorted(keys)}
        frozen = dict(design=design,params=params,pwm_drive=drive,averaged_drive=averaged_drive,
            provenance_id=row.provenance_id,events=events,initial_state=initial,load=load,
            duration_s=duration,dt_s=dt_s,comparison_window_s=window,tolerances=tolerance,
            model_revision=MODEL_REVISION, implementation_revision=_implementation_revision())
        return dict(ok=True,agreement_within_tolerances=all(c['ok'] for c in checks.values()),
            checks=checks,mean_phase_currents_a=dict(pwm=means[0],averaged=means[1]),
            energy=dict(pwm=pwm['energy'],averaged=averaged['energy']),
            inputs_snapshot=frozen,input_revision=hashlib.sha256(_json(frozen).encode()).hexdigest(),
            physical_completion_verified=False,hardware_validated=False,
            limitation='Agreement for this supplied case/window only; no hardware or global operating-envelope validation.')
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        return dict(ok=False,error=str(exc),physical_completion_verified=False)
