"""
@module motors.motor_control_seed

Task 2026-12-15: seeded motor / controller / firmware / hardware registry rows (motors.custom.control_compat).
Every row is versioned and says where its numbers come from. Model rows carry SIMULATED engine exports; firmware
capability numbers of our own firmware are DESIGN TARGETS (unbuilt, status 'design-target'); third-party facts
cite the page read. Nothing here was measured; no envelope is 'compatible'.
"""
import json

from motors.custom.control_compat import SIMPLEFOC_PIN, SOURCES
from motors.motor_control_basis import (BoardPinBinding, ControlAlgorithmDefinition, FirmwareBuildProfile,
                                        MotorModelRevision, PowerStageProfile, ValidatedOperatingEnvelope)

PROV = 'task-2026-12-15-mdc'
_C = ('parameters_json', 'domain_json', 'notes', 'capabilities_json', 'algorithms_json', 'pins_json',
      'adc_units_json', 'timers_json', 'needs_parameters_json', 'needs_stage_json', 'needs_sensors_json',
      'model_families_json', 'voltage_states_json', 'status', 'source')


def _r(**kw):
    kw.setdefault('provenance_id', PROV)
    kw['_converge'] = tuple(k for k in _C if k in kw)
    for k, v in list(kw.items()):
        if k.endswith('_json') and not isinstance(v, str):
            kw[k] = json.dumps(v)
    return kw


# ------------------------------------------------------------------ models (engine exports, SIMULATED)
SEED_MODELS = [
    _r(name='mm:pm-v1909:pm-card-1', display_name='Coreless axial PM v1909 (2-phase) - pm_card export',
       motor_ref='axf-pm-v1909', model_family='pm-dq', revision='pm-card-1',
       engine_ref='motors.custom.axial_flux:pm_card (2026-12-15)',
       parameters_json=dict(phases=2, pole_pairs=5, R_ohm_20c=34.9731, R_ohm_hot=39.0964, Ld_h=2.9183e-3,
                            Lq_h=2.9183e-3, psi_pm_wb=0.041394, kt_nm_a=0.20697,
                            harmonics={'h3': 0.0048, 'h5': 0.0, 'h7': 0.0}, coreless=True),
       domain_json=dict(i_max_a=0.1976, bus_v=24.0), angle_convention='electrical = 5 x mechanical',
       phase_convention='A, B at 90 deg electrical', units_json=dict(R='ohm', L='H', psi='Wb'),
       calibration_json=['electrical zero (sensor align)', 'R at bench temperature'],
       fallback_modes_json=['open-loop voltage: no torque credit'], evidence='simulated'),
    _r(name='mm:pm-r4to3:pm-card-1', display_name='Coreless axial PM 4:3 (3-phase) - pm_card export',
       motor_ref='axf-pm-r4to3', model_family='pm-dq', revision='pm-card-1',
       engine_ref='motors.custom.axial_flux:pm_card (2026-12-15)',
       parameters_json=dict(phases=3, pole_pairs=6, R_ohm_20c=5.0383, R_ohm_hot=5.6323, Ld_h=0.9369e-3,
                            Lq_h=0.9369e-3, psi_pm_wb=0.022037, kt_nm_a=0.13222,
                            harmonics={'h3': 0.0022, 'h5': 0.0001, 'h7': 0.0001}, coreless=True),
       domain_json=dict(i_max_a=0.5102, bus_v=24.0), angle_convention='electrical = 6 x mechanical',
       phase_convention='A, B, C at 120 deg electrical', units_json=dict(R='ohm', L='H', psi='Wb'),
       calibration_json=['electrical zero (sensor align)', 'R'], fallback_modes_json=['open-loop voltage'],
       evidence='simulated'),
    _r(name='mm:srm-6-4-base:psi-map-1', display_name='Axial 6/4 SRM (base) - psi(theta, i) map',
       motor_ref='axf-srm-6s4r-lam05-mild', model_family='srm-psi-map', revision='psi-map-1',
       engine_ref='motors.custom.axf_srm:flux_linkage (phi=) + srm_drive_sim.FluxMap',
       parameters_json=dict(phases=3, stator_teeth=6, rotor_teeth=4, R_ohm_hot=0.7959, stroke_deg=30.0,
                            psi_map='aligned / unaligned (screen) + 0..45 deg x 5 currents (finalists)'),
       domain_json=dict(angle_deg=[0, 45], current='up to 1.3 x rated (beyond: flagged, not clipped)'),
       angle_convention='MECHANICAL deg from each phase\'s aligned position; electrical period 90 deg mech',
       phase_convention='A, B, C at 0, 30, 60 deg mechanical', units_json=dict(psi='Wb', i='A'),
       calibration_json=['aligned offset per phase', 'R'],
       fallback_modes_json=['two-position map: screening only'], evidence='simulated'),
    _r(name='mm:solenoid-latch-r2:psi-x-1', display_name='Latch solenoid r2 - psi(i, x) table',
       motor_ref='latch-r2', model_family='solenoid-psi-x', revision='psi-x-1',
       engine_ref='motors.custom.campaign_solenoid (saturating axisym table)',
       parameters_json=dict(phases=1, R_ohm_hot='per corner (winding fit + thermal)', psi_map_x='7 x 4 refine',
                            stroke_mm=6.0, position_map=None),
       domain_json=dict(x_mm=[0, 6]), angle_convention='n/a: x = plunger travel from open',
       phase_convention='single coil', units_json=dict(psi='Wb', x='m'), evidence='simulated'),
    _r(name='mm:lavet-m0:pulse-1', display_name='Lavet M0 clock stepper - pulse model',
       motor_ref='clock-lavet-m0', model_family='lavet-pulse', revision='pulse-1',
       engine_ref='motors.custom.inductance:pulse_response',
       parameters_json=dict(phases=1, R_ohm='from the M0 design row', pulse_ms='from pulse_response',
                            step='180 deg per alternating pulse'),
       angle_convention='rotor 2-pole, steps of 180 deg', phase_convention='single coil, polarity alternates',
       evidence='simulated'),
    _r(name='mm:stepper-bipolar-generic:catalogue-1', display_name='Bipolar hybrid stepper (generic, 200 step)',
       motor_ref='stepper-bipolar-200', model_family='stepper-bipolar', revision='catalogue-1',
       engine_ref='catalogue / datasheet row (commercial motors allowed, D-mbl-7)',
       parameters_json=dict(phases=2, pole_pairs=50, R_ohm_hot=None, Ld_h=None, Lq_h=None, psi_pm_wb=None),
       notes='R / L / torque constant come from the chosen stepper\'s datasheet row; absent here, so estimated-'
             'current FOC reports missing parameters', evidence='derived'),
]

# ------------------------------------------------------------------ control algorithms
_FOC = dict(waveform='sinusoidal', needs_sensors_json=['rotor angle (encoder / magnetic sensor)'],
            timing_basis='electrical frequency = pole_pairs x speed; angle error tolerance from the torque-angle '
                         'sensitivity')
SEED_ALGORITHMS = [
    _r(name='alg:foc-voltage-bldc', algorithm='foc-voltage', version='simplefoc-' + SIMPLEFOC_PIN,
       model_families_json=['pm-dq'], needs_parameters_json=['pole_pairs'],
       needs_stage_json=dict(phases=[3], topology=['3-half-bridge']), torque_credit='none',
       notes='SimpleFOC BLDCMotor, torque mode voltage: no current sensing (' + SOURCES['simplefoc-torque'] + ')',
       **_FOC),
    _r(name='alg:foc-estimated-current-bldc', algorithm='foc-estimated-current', version='simplefoc-' + SIMPLEFOC_PIN,
       model_families_json=['pm-dq'], needs_parameters_json=['pole_pairs', 'R_ohm_hot', 'psi_pm_wb', 'Ld_h', 'Lq_h'],
       needs_stage_json=dict(phases=[3], topology=['3-half-bridge']), torque_credit='modelled',
       notes='needs R, KV (here psi_pm) and Ld / Lq set; no current sensing (' + SOURCES['simplefoc-torque'] + ')',
       **_FOC),
    _r(name='alg:foc-current-bldc', algorithm='foc-current', version='simplefoc-' + SIMPLEFOC_PIN,
       model_families_json=['pm-dq'], needs_parameters_json=['pole_pairs'],
       needs_stage_json=dict(phases=[3], topology=['3-half-bridge'], current_sense=['inline', 'low-side']),
       torque_credit='measured current (torque through the modelled kt)',
       notes='current sensing hardware required (' + SOURCES['simplefoc-torque'] + ')', **_FOC),
    _r(name='alg:foc-voltage-stepper', algorithm='foc-voltage', version='simplefoc-' + SIMPLEFOC_PIN,
       model_families_json=['pm-dq', 'stepper-bipolar'], needs_parameters_json=['pole_pairs'],
       needs_stage_json=dict(phases=[2], topology=['dual-h-bridge', 'dual-h-bridge-inline']), torque_credit='none',
       notes='SimpleFOC StepperMotor (2-phase), encoder closed loop (' + SOURCES['simplefoc-stepper'] + ')', **_FOC),
    _r(name='alg:foc-current-stepper', algorithm='foc-current', version='simplefoc-' + SIMPLEFOC_PIN,
       model_families_json=['pm-dq', 'stepper-bipolar'], needs_parameters_json=['pole_pairs'],
       needs_stage_json=dict(phases=[2], topology=['dual-h-bridge-inline'], current_sense=['inline', 'low-side']),
       torque_credit='measured current (torque through the modelled kt)',
       notes='StepperMotor current sensing since v2.3.4 (' + SOURCES['simplefoc-releases'] + ')', **_FOC),
    _r(name='alg:step-dir-chopper', algorithm='step-dir-chopper', version='1',
       model_families_json=['stepper-bipolar'], needs_parameters_json=[],
       needs_stage_json=dict(phases=[2], topology=['dual-h-bridge-chopper']),
       needs_sensors_json=[], waveform='step', torque_credit='none',
       timing_basis='step rate = speed x steps per rev; open loop, missed steps undetected',
       notes='open-loop step / dir into a driver with its own current chopper; no FOC'),
    _r(name='alg:srm-angle-chop', algorithm='srm-angle-chop', version='sds-1',
       model_families_json=['srm-psi-map'], needs_parameters_json=['R_ohm_hot', 'psi_map'],
       needs_stage_json=dict(phases=[3], topology=['asymmetric-half-bridge'], voltage_states=['+V', '0', '-V'],
                             current_sense=['low-side', 'inline']),
       needs_sensors_json=['rotor angle (timer capture)', 'phase current per phase'], waveform='unipolar-pulsed',
       torque_credit='modelled (co-energy map)',
       timing_basis='commutation angle tolerance from dT/dtheta_on at the workload speed; current band from V / '
                    'L_min; fault deadline from the current headroom over V / L_min',
       notes='v = R i + dpsi(theta, i)/dt; torque = dW\'/dtheta; angle commutation + independent hysteresis '
             'current chopping per phase (motors.custom.srm_drive_sim)'),
    _r(name='alg:peak-and-hold', algorithm='peak-and-hold', version='1', model_families_json=['solenoid-psi-x'],
       needs_parameters_json=['R_ohm_hot', 'psi_map_x'],
       needs_stage_json=dict(phases=[1], topology=['low-side-switch-flyback', 'half-bridge']),
       needs_sensors_json=['coil current (or a timed peak)'], waveform='pulse', torque_credit='modelled',
       timing_basis='peak time from the current rise and the seat time; hold level from the held force',
       notes='v = R i + dpsi(i, x)/dt, force from co-energy. A position map is NOT needed for a latch'),
    _r(name='alg:peak-and-hold-proportional', algorithm='peak-and-hold-proportional', version='1',
       model_families_json=['solenoid-psi-x'], needs_parameters_json=['R_ohm_hot', 'psi_map_x', 'position_map'],
       needs_stage_json=dict(phases=[1], topology=['half-bridge']),
       needs_sensors_json=['coil current', 'plunger position'], waveform='pulse', torque_credit='modelled',
       notes='proportional mode only: needs the position map and a position sensor'),
    _r(name='alg:lavet-alternating-pulse', algorithm='lavet-alternating-pulse', version='1',
       model_families_json=['lavet-pulse'], needs_parameters_json=['R_ohm', 'pulse_ms'],
       needs_stage_json=dict(phases=[1], topology=['h-bridge'], voltage_states=['+V', '-V']),
       needs_sensors_json=['optional: missed-step sense (coil back-EMF after the pulse)'], waveform='pulse',
       torque_credit='none', timing_basis='pulse width from the step-completion solve; hardware timer',
       notes='hardware-timed alternating pulses; step completion from the pulse solve'),
]

# ------------------------------------------------------------------ firmware builds (pinned)
_SF_ALG = ['alg:foc-voltage-bldc', 'alg:foc-estimated-current-bldc', 'alg:foc-current-bldc',
           'alg:foc-voltage-stepper', 'alg:foc-current-stepper']
_SF_CAP = dict(loop_hz=None, compute_s=None, jitter_s=None, adc_conversion_s=None, adc_filter_s=None,
               angle_events='loop-polled', critical_path='arduino loop() polled (no Linux / RPC / logging)',
               pwm_hz=20000.0)
SEED_FIRMWARE = [
    _r(name='fw:simplefoc-%s-esp32c3-inline' % SIMPLEFOC_PIN, library='SimpleFOC (Arduino-FOC)',
       library_version=SIMPLEFOC_PIN, mode='inline current sense', target_soc='esp32c3', algorithms_json=_SF_ALG,
       capabilities_json=_SF_CAP, source=SOURCES['simplefoc-current-sense'], status='documented'),
    _r(name='fw:simplefoc-%s-esp32c3-lowside' % SIMPLEFOC_PIN, library='SimpleFOC (Arduino-FOC)',
       library_version=SIMPLEFOC_PIN, mode='low-side current sense', target_soc='esp32c3', algorithms_json=_SF_ALG,
       capabilities_json=_SF_CAP, source=SOURCES['simplefoc-current-sense'], status='documented'),
    _r(name='fw:simplefoc-%s-stm32g4-lowside' % SIMPLEFOC_PIN, library='SimpleFOC (Arduino-FOC)',
       library_version=SIMPLEFOC_PIN, mode='low-side current sense', target_soc='stm32g4', algorithms_json=_SF_ALG,
       capabilities_json=dict(_SF_CAP, pwm_hz=25000.0), source=SOURCES['simplefoc-low-side'], status='documented'),
    _r(name='fw:polari-srm-mcu-timer-adc-trip', library='polari-srm-fw', library_version='design-1',
       mode='timer-capture commutation + PWM-synchronous current chop + comparator trip', target_soc='stm32g4',
       algorithms_json=['alg:srm-angle-chop'],
       capabilities_json=dict(loop_hz=40000.0, compute_s=4e-6, jitter_s=0.5e-6, adc_conversion_s=0.5e-6,
                              adc_filter_s=1e-6, angle_events='timer-capture', angle_pwm_sync=False,
                              encoder_capture=True, encoder_counts_per_rev=4096, timer_hz=1.7e8, pwm_hz=40000.0,
                              critical_path='timer-adc-comparator'),
       source='DESIGN TARGET: numbers are what the firmware must achieve, not measured or built',
       status='design-target'),
    _r(name='fw:polari-srm-mcu-timer-adc-trip-80k', library='polari-srm-fw', library_version='design-1b',
       mode='as design-1 with an 80 kHz PWM-synchronous chop and loop', target_soc='stm32g4',
       algorithms_json=['alg:srm-angle-chop'],
       capabilities_json=dict(loop_hz=80000.0, compute_s=4e-6, jitter_s=0.5e-6, adc_conversion_s=0.5e-6,
                              adc_filter_s=1e-6, angle_events='timer-capture', angle_pwm_sync=False,
                              encoder_capture=True, encoder_counts_per_rev=4096, timer_hz=1.7e8, pwm_hz=80000.0,
                              critical_path='timer-adc-comparator'),
       source='DESIGN TARGET B: faster chop for the low-speed current-limit misses of design-1 (replay); switching '
              'loss of the stage at 80 kHz not assessed here', status='design-target'),
    _r(name='fw:beaglev-fire-fabric-srm', library='polari-srm-fabric', library_version='design-1',
       mode='commutation + chop in FPGA fabric; MPU (Linux) only supervises, outside the critical path',
       target_soc='beaglev-fire-fabric', algorithms_json=['alg:srm-angle-chop'],
       capabilities_json=dict(loop_hz=None, compute_s=None, jitter_s=None, adc_conversion_s=None, adc_filter_s=None,
                              angle_events='timer-capture', angle_pwm_sync=False, encoder_capture=True,
                              critical_path='fabric'),
       source='OPTIONAL profile, unbuilt: ADC path (external converter) and fabric timing unknown; not claimed to '
              'pass', status='design-target'),
    _r(name='fw:polari-peak-hold-mcu', library='polari-solenoid-fw', library_version='design-1',
       mode='timed peak then current-regulated hold', target_soc='esp32c3', algorithms_json=['alg:peak-and-hold'],
       capabilities_json=dict(loop_hz=None, angle_events='n/a', critical_path='timer-adc-comparator'),
       source='DESIGN TARGET, unbuilt', status='design-target'),
    _r(name='fw:polari-lavet-hw-timer', library='polari-clock-fw', library_version='design-1',
       mode='hardware timer alternating pulse', target_soc='atmega328p',
       algorithms_json=['alg:lavet-alternating-pulse'],
       capabilities_json=dict(angle_events='n/a', critical_path='timer-adc-comparator'),
       source='DESIGN TARGET; the HAL catom fit (hal.custom.isotopes) applies when its isotope is written',
       status='design-target'),
    _r(name='fw:step-dir-generic', library='step/dir generator', library_version='1', mode='step / dir',
       target_soc='atmega328p', algorithms_json=['alg:step-dir-chopper'],
       capabilities_json=dict(angle_events='n/a', critical_path='timer-adc-comparator'), status='documented'),
]

# ------------------------------------------------------------------ board / pin bindings
_C3_PWM = dict(pwm_a='GPIO6', pwm_b='GPIO7', pwm_c='GPIO8')
_C3_T = dict(pwm_a='LEDC-timer0', pwm_b='LEDC-timer0', pwm_c='LEDC-timer0')
SEED_BINDINGS = [
    _r(name='bind:esp32c3-inline', board='esp32c3 devkit + inline shield', soc='esp32c3',
       firmware_ref='fw:simplefoc-%s-esp32c3-inline' % SIMPLEFOC_PIN,
       pins_json=dict(_C3_PWM, current_a='GPIO0', current_b='GPIO1'), timers_json=_C3_T),
    _r(name='bind:esp32c3-lowside', board='esp32c3 devkit + low-side stage', soc='esp32c3',
       firmware_ref='fw:simplefoc-%s-esp32c3-lowside' % SIMPLEFOC_PIN,
       pins_json=dict(_C3_PWM, current_a='GPIO0', current_b='GPIO1'), timers_json=_C3_T),
    _r(name='bind:esp32c3-inline-adc2', board='esp32c3 devkit + inline shield', soc='esp32c3',
       firmware_ref='fw:simplefoc-%s-esp32c3-inline' % SIMPLEFOC_PIN,
       pins_json=dict(_C3_PWM, current_a='GPIO0', current_b='GPIO5'), timers_json=_C3_T),
    _r(name='bind:stm32g4-lowside-same-adc', board='stm32g4 board + low-side stage', soc='stm32g4',
       firmware_ref='fw:simplefoc-%s-stm32g4-lowside' % SIMPLEFOC_PIN,
       pins_json=dict(pwm_a='PA8', pwm_b='PA9', pwm_c='PA10', current_a='PA0', current_b='PA1'),
       adc_units_json=dict(PA0='ADC1', PA1='ADC1'), timers_json=dict(pwm_a='TIM1', pwm_b='TIM1', pwm_c='TIM1'),
       notes='ADC unit per pin from the part\'s pin map (binding row data, re-check per part)'),
    _r(name='bind:stm32g4-lowside-split-adc', board='stm32g4 board + low-side stage', soc='stm32g4',
       firmware_ref='fw:simplefoc-%s-stm32g4-lowside' % SIMPLEFOC_PIN,
       pins_json=dict(pwm_a='PA8', pwm_b='PA9', pwm_c='PA10', current_a='PA0', current_b='PA6'),
       adc_units_json=dict(PA0='ADC1', PA6='ADC2'), timers_json=dict(pwm_a='TIM1', pwm_b='TIM1', pwm_c='TIM1')),
    _r(name='bind:stm32g4-srm', board='stm32g4 board + asymmetric bridge', soc='stm32g4',
       firmware_ref='fw:polari-srm-mcu-timer-adc-trip',
       pins_json=dict(enc_a='PA15', enc_b='PB3', current_a='PA0', current_b='PA1', current_c='PA6'),
       adc_units_json=dict(PA0='ADC1', PA1='ADC1', PA6='ADC2'), timers_json=dict(enc_a='TIM2', enc_b='TIM2')),
    _r(name='bind:beaglev-fire-fabric', board='BeagleV-Fire', soc='beaglev-fire-fabric',
       firmware_ref='fw:beaglev-fire-fabric-srm', pins_json={}, notes='cape pin plan not written'),
    _r(name='bind:esp32c3-peak-hold', board='esp32c3 devkit + low-side switch', soc='esp32c3',
       firmware_ref='fw:polari-peak-hold-mcu', pins_json=dict(gate='GPIO6', current_a='GPIO0')),
    _r(name='bind:atmega328p-lavet', board='uno-class', soc='atmega328p', firmware_ref='fw:polari-lavet-hw-timer',
       pins_json=dict(in1='PB1', in2='PB2'), timers_json=dict(in1='TIMER1', in2='TIMER1')),
    _r(name='bind:atmega328p-step-dir', board='uno-class', soc='atmega328p', firmware_ref='fw:step-dir-generic',
       pins_json=dict(step='PD2', dir='PD3')),
]

# ------------------------------------------------------------------ power stages
SEED_STAGES = [
    _r(name='ps:3-half-bridge-inline', topology='3-half-bridge', phases=3,
       voltage_states_json=['line-referenced +V / 0 per terminal (no per-phase -V)'], current_sense='inline',
       source='SimpleFOC-class 3-PWM stage with inline sense; ratings per board (not stated here)'),
    _r(name='ps:3-half-bridge-lowside', topology='3-half-bridge', phases=3,
       voltage_states_json=['line-referenced +V / 0 per terminal (no per-phase -V)'], current_sense='low-side'),
    _r(name='ps:dual-h-bridge-inline', topology='dual-h-bridge-inline', phases=2,
       voltage_states_json=['+V', '0', '-V'], current_sense='inline'),
    _r(name='ps:dual-h-bridge-chopper', topology='dual-h-bridge-chopper', phases=2,
       voltage_states_json=['+V', '0', '-V'], current_sense='chopper-internal',
       source='step / dir driver with internal current chopper'),
    _r(name='ps:asym-half-bridge-3ph', topology='asymmetric-half-bridge', phases=3,
       voltage_states_json=['+V', '0', '-V'], bus_v_max=24.0, i_max_a=3.0, current_sense='low-side',
       gate_delay_s=0.2e-6, dead_time_s=0.0, fault_trip_s=1e-6,
       source='DESIGN TARGET (unbuilt): comparator trip 1 us to gates off, gate delay 0.2 us'),
    _r(name='ps:low-side-switch-flyback', topology='low-side-switch-flyback', phases=1,
       voltage_states_json=['+V', '0 (diode)', '-Vz (zener fast demag, optional)'], current_sense='low-side'),
    _r(name='ps:h-bridge-lavet', topology='h-bridge', phases=1, voltage_states_json=['+V', '-V', '0'],
       current_sense='none'),
]

SEED_ENVELOPES = [
    _r(name='env:srm-6-4-base:mcu-design:sim', model_ref='mm:srm-6-4-base:psi-map-1',
       algorithm_ref='alg:srm-angle-chop', firmware_ref='fw:polari-srm-mcu-timer-adc-trip',
       binding_ref='bind:stm32g4-srm', stage_ref='ps:asym-half-bridge-3ph',
       envelope_json=dict(speed_rpm=[0, 3000], bus_v=24.0), evidence='simulated', status='unverified',
       notes='the timing replay (motors-srm-timing-replay) is the only evidence; no bench run'),
]

MOTOR_CONTROL_SEED_PAIRS = [
    ('MotorModelRevision', MotorModelRevision, SEED_MODELS),
    ('ControlAlgorithmDefinition', ControlAlgorithmDefinition, SEED_ALGORITHMS),
    ('FirmwareBuildProfile', FirmwareBuildProfile, SEED_FIRMWARE),
    ('BoardPinBinding', BoardPinBinding, SEED_BINDINGS),
    ('PowerStageProfile', PowerStageProfile, SEED_STAGES),
    ('ValidatedOperatingEnvelope', ValidatedOperatingEnvelope, SEED_ENVELOPES),
]
