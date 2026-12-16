"""
@module motors.custom.control_compat

Motor / controller / firmware / hardware compatibility (task 2026-12-15). Six versioned records are kept apart
(motors/objects/motor_control): the motor MODEL an engine exported (MotorModelRevision), the CONTROL ALGORITHM
(ControlAlgorithmDefinition), the FIRMWARE build / mode at a pinned version (FirmwareBuildProfile), the BOARD / PIN
binding (BoardPinBinding), the POWER STAGE (PowerStageProfile) and the VALIDATED ENVELOPE
(ValidatedOperatingEnvelope). An assessment (ControllerCompatibilityRun) reports three things SEPARATELY:

  equation match   - does the algorithm's equation family, parameter set, angle convention, waveform and sensor /
                     stage requirement fit the model the engine exported?
  board binding    - does the firmware mode exist on this chip at the pinned version, and do the pins land on the
                     peripherals it needs (same ADC unit, same timer, ...)? A valid pin assignment is NOT a timing pass.
  performance      - the timing budget derived from the WORKLOAD and the motor's sensitivity (never from a FEM
                     timestep or a CPU clock) against the capabilities at each level (chip, board / pin, firmware /
                     bitstream, power stage), and the replayed (simulated) or measured result.

Status, worst first, each step down named in reasons (never a silent downgrade):
  incompatible - a hard mismatch (equation, mode not available at the pinned version, pin / peripheral, timing that
                 cannot be met at any reduced envelope in the replay)
  unverified   - nothing contradicts it, but the performance is not shown: unknown capability numbers, or only a
                 simulated replay (ruling D-mdc-3: simulation alone never makes 'compatible')
  derated      - a simulated replay shows the workload is missed but a REDUCED envelope (named) is met; evidence
                 stays 'simulated' until a bench run
  compatible   - inside a ValidatedOperatingEnvelope with evidence 'measured' covering the workload. None of the
                 seeded combinations is compatible: no bench run exists.

Never a universal claim: every answer is for one (model revision, algorithm, build, binding, stage, workload).
Linux, gRPC and logging are outside the critical path by construction: the capability rows only count the
timer / ADC / comparator / fabric path, and a profile whose critical path runs through an OS is refused.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

VERSION = 'ccp-1'
OFF_CRITICAL_PATH = ('linux-userspace', 'grpc', 'logging', 'linux-kernel-driver')
SIMPLEFOC_PIN = 'v2.4.0'
SOURCES = {
    'simplefoc-current-sense': 'https://docs.simplefoc.com/current_sense (support table; read 2026-12-15)',
    'simplefoc-low-side': 'https://docs.simplefoc.com/low_side_current_sense (MCU table, same-ADC / same-timer '
                          'rules of thumb, ADC triggered at PWM centre; read 2026-12-15)',
    'simplefoc-torque': 'https://docs.simplefoc.com/torque_control (voltage / estimated_current / dc_current / '
                        'foc_current requirements; read 2026-12-15)',
    'simplefoc-stepper': 'https://docs.simplefoc.com/steppermotor (StepperMotor: FOC + current sensing; read '
                         '2026-12-15)',
    'simplefoc-releases': 'https://github.com/simplefoc/Arduino-FOC/releases (v2.4.0 latest at read time, '
                          '2026-12-15; v2.3.4 stepper current sensing)',
    'esp32c3-adc': 'Espressif ESP32-C3 technical reference: SAR ADC1 on GPIO0-4, ADC2 on GPIO5',
}

# ------------------------------------------------------------------------------------------------ catalogue facts
# Per-chip facts used by the binding check, each with its source. 'unknown' is kept as unknown.
CHIPS = {
    'esp32c3': dict(adc_units={'ADC1': ['GPIO0', 'GPIO1', 'GPIO2', 'GPIO3', 'GPIO4'], 'ADC2': ['GPIO5']},
                    pwm_peripheral='LEDC', source=SOURCES['esp32c3-adc']),
    'stm32g4': dict(adc_units='per-part pin map (datasheet), checked from the binding row',
                    pwm_peripheral='advanced timers', source='ST datasheet (per part)'),
}
# SimpleFOC current-sense support at the pinned version, from the docs support table (rows quoted in SOURCES)
SIMPLEFOC_CS = {
    'esp32c3': dict(inline=True, low_side=False, row='esp32s2/esp32c3: in-line yes, low-side no'),
    'esp32': dict(inline=True, low_side=True, row='esp32/esp32s3/esp32c6: in-line yes, low-side yes (MCPWM)'),
    'stm32g4': dict(inline=True, low_side=True, row='stm32 g4: in-line yes, low-side yes (one motor)',
                    low_side_rule='current-sense pins on the same ADC, PWM pins on the same timer'),
    'stm32f4': dict(inline=True, low_side=True, row='stm32 f4: in-line yes, low-side yes (one motor)',
                    low_side_rule='current-sense pins on the same ADC, PWM pins on the same timer'),
}


def _j(v, default):
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v or '') if v not in (None, '') else default
    except (TypeError, ValueError):
        return default


def _get(row, k, default=None):
    return row.get(k, default) if isinstance(row, dict) else getattr(row, k, default)


# ------------------------------------------------------------------------------------------------ model export
def model_from_pm_card(card, motor_ref, revision='pm-card'):
    """a MotorModelRevision dict from an axial_flux.pm_card result (2- or 3-phase PM, sinusoidal assumption checked
    against the linkage harmonics when the card carries them)"""
    p = int(card['pole_pairs'])
    L = float(card['phase_inductance_mh']) * 1e-3
    h = ((card.get('checks') or {}).get('linkage_harmonics') or {})
    return dict(name='mm:%s:%s' % (motor_ref, revision), motor_ref=motor_ref, model_family='pm-dq', revision=revision,
                engine_ref='motors.custom.axial_flux:pm_card',
                parameters_json=json.dumps(dict(phases=int(card['phases']), pole_pairs=p,
                                                R_ohm_20c=card['phase_resistance_ohm_20c'],
                                                R_ohm_hot=card['phase_resistance_ohm_hot'], Ld_h=L, Lq_h=L,
                                                psi_pm_wb=card.get('psi1_wb'),
                                                kt_nm_a=card.get('torque_constant_nm_a'),
                                                harmonics=h, coreless=True)),
                domain_json=json.dumps(dict(i_max_a=card.get('rated_current_a'), bus_v=card.get('bus_v'))),
                angle_convention='electrical = pole_pairs x mechanical; zero = phase A linkage maximum; '
                                 'positive = A leads B',
                phase_convention='A, B (2-phase, 90 deg electrical)' if int(card['phases']) == 2
                else 'A, B, C (120 deg electrical)',
                units_json=json.dumps(dict(R='ohm', L='H', psi='Wb', kt='N m / A')),
                calibration_json=json.dumps(['electrical zero offset (sensor align)', 'R at bench temperature']),
                fallback_modes_json=json.dumps(['open-loop voltage (no sensor): no torque credit']),
                evidence='simulated')


def model_srm(motor_ref, fmap_meta, R_hot, revision='srm-psi'):
    return dict(name='mm:%s:%s' % (motor_ref, revision), motor_ref=motor_ref, model_family='srm-psi-map',
                revision=revision, engine_ref='motors.custom.axf_srm:flux_linkage + srm_drive_sim.FluxMap',
                parameters_json=json.dumps(dict(phases=3, stator_teeth=6, rotor_teeth=4, R_ohm_hot=R_hot,
                                                stroke_deg=30.0, psi_map=fmap_meta)),
                domain_json=json.dumps(fmap_meta.get('domain', {})),
                angle_convention='MECHANICAL degrees from each phase\'s aligned position (negative = before '
                                 'alignment); electrical period = 90 deg mechanical (Nr = 4)',
                phase_convention='A, B, C at 0, 30, 60 deg mechanical (stroke 30 deg)',
                units_json=json.dumps(dict(psi='Wb', i='A', angle='rad mechanical')),
                calibration_json=json.dumps(['aligned-position offset per phase', 'R']),
                fallback_modes_json=json.dumps(['two-position map only (screening) when no intermediate map']),
                evidence='simulated')


# ------------------------------------------------------------------------------------------------ equation match
def equation_match(model, algorithm, stage):
    """[{check, ok, why}] + verdict 'match' | 'partial' | 'mismatch'"""
    fam = _get(model, 'model_family')
    par = _j(_get(model, 'parameters_json'), {})
    fams = _j(_get(algorithm, 'model_families_json'), [])
    need_p = _j(_get(algorithm, 'needs_parameters_json'), [])
    need_s = _j(_get(algorithm, 'needs_stage_json'), {})
    out = [dict(check='model family', ok=fam in fams,
                why='%s %s the algorithm\'s families %s' % (fam, 'is in' if fam in fams else 'is NOT in', fams))]
    miss = [p for p in need_p if par.get(p) in (None, '')]
    out.append(dict(check='parameters', ok=not miss,
                    why='all of %s exported' % need_p if not miss else 'model does not export %s' % miss))
    ph = need_s.get('phases')
    if ph:
        out.append(dict(check='phase count', ok=int(par.get('phases', 0)) in ph,
                        why='model %s phase(s), algorithm drives %s' % (par.get('phases'), ph)))
    st = need_s.get('topology')
    if st:
        out.append(dict(check='power stage', ok=_get(stage, 'topology') in st,
                        why='stage %s, algorithm needs one of %s' % (_get(stage, 'topology'), st)))
    vs = need_s.get('voltage_states')
    if vs:
        have = _j(_get(stage, 'voltage_states_json'), [])
        out.append(dict(check='per-phase voltage states', ok=all(v in have for v in vs),
                        why='needs %s per phase, stage gives %s' % (vs, have)))
    if need_s.get('current_sense'):
        cs = _get(stage, 'current_sense')
        out.append(dict(check='current sensing', ok=cs in need_s['current_sense'],
                        why='stage sensing %s, algorithm needs %s' % (cs or 'none', need_s['current_sense'])))
    wf = _get(algorithm, 'waveform')
    if wf == 'sinusoidal' and fam == 'pm-dq':
        h = par.get('harmonics') or {}
        dist = math.sqrt(sum(float(v) ** 2 for v in h.values())) if h else None
        out.append(dict(check='waveform', ok=True, partial=dist is None or dist > 0.05,
                        why='sinusoidal back-EMF assumed; linkage harmonics %s' % (
                            'not exported (unknown)' if dist is None else 'THD %.1f %% (ripple %s)' % (
                                100 * dist, 'expected' if dist > 0.05 else 'small'))))
    ok = all(c['ok'] for c in out)
    verdict = 'mismatch' if not ok else ('partial' if any(c.get('partial') for c in out) else 'match')
    return dict(verdict=verdict, checks=out, torque_credit=_get(algorithm, 'torque_credit'))


# ------------------------------------------------------------------------------------------------ board binding
def binding_check(binding, firmware, stage):
    soc = _get(binding, 'soc')
    mode = _get(firmware, 'mode') or ''
    lib = _get(firmware, 'library') or ''
    out = []
    kind = 'low_side' if 'low-side' in mode else ('inline' if 'inline' in mode else None)
    if kind and _get(stage, 'current_sense') not in (None, '', kind.replace('_', '-')):
        out.append(dict(check='stage sensing = firmware mode', ok=False,
                        why='stage senses %s, firmware mode is %s' % (_get(stage, 'current_sense'), mode)))
    if lib.startswith('SimpleFOC') and kind:
        sup = SIMPLEFOC_CS.get(soc)
        if sup is None:
            out.append(dict(check='mode at pinned version', ok=None, why='%s not in the support table read for '
                            'SimpleFOC %s: unknown' % (soc, _get(firmware, 'library_version'))))
        else:
            out.append(dict(check='mode at pinned version', ok=bool(sup[kind]),
                            why='SimpleFOC %s %s current sensing on %s: %s (%s)' % (
                                _get(firmware, 'library_version'), kind.replace('_', '-'), soc,
                                'supported' if sup[kind] else 'NOT supported', sup['row'])))
    units = (CHIPS.get(soc) or {}).get('adc_units')
    adc = _j(_get(binding, 'adc_units_json'), {})
    pins = _j(_get(binding, 'pins_json'), {})
    cs_pins = [p for r, p in pins.items() if r.startswith('current_')]
    if cs_pins:
        if isinstance(units, dict):
            where = {p: next((u for u, ps in units.items() if p in ps), None) for p in cs_pins}
            bad = [p for p, u in where.items() if u is None]
            out.append(dict(check='current-sense pins are ADC inputs', ok=not bad,
                            why='%s' % where if not bad else '%s not on any ADC unit of %s' % (bad, soc)))
            adc = {p: u for p, u in where.items() if u} or adc
        if 'same ADC' in (SIMPLEFOC_CS.get(soc, {}).get('low_side_rule') or '') and 'low-side' in mode:
            us = sorted(set(adc.get(p) for p in cs_pins))
            out.append(dict(check='low-side pins on one ADC', ok=len(us) == 1,
                            why='units %s; SimpleFOC low-side samples at the PWM centre from one ADC (docs: '
                                '"all belong to the same ADC", a rule of thumb; ruling D-mdc-4: refused, not '
                                'guessed)' % us))
        if soc == 'esp32c3' and isinstance(units, dict):
            on2 = [p for p in cs_pins if p in units.get('ADC2', [])]
            if on2:
                out.append(dict(check='ADC unit mix', ok=None, why='%s on ADC2, the rest on ADC1: not shown to '
                                'sample together (unverified)' % on2))
    tim = _j(_get(binding, 'timers_json'), {})
    pwm_t = sorted(set(t for r, t in tim.items() if r.startswith('pwm_')))
    if pwm_t:
        out.append(dict(check='PWM pins on one timer', ok=len(pwm_t) == 1,
                        why='timers %s' % pwm_t))
    hard = [c for c in out if c['ok'] is False]
    unk = [c for c in out if c['ok'] is None]
    return dict(verdict='mismatch' if hard else ('unknown' if unk else 'valid'), checks=out,
                note='a valid pin assignment is NOT a timing pass')


# ------------------------------------------------------------------------------------------------ timing budget
def timing_budget(workload, model_quantities):
    """derive the controller timing requirement from the WORKLOAD and the motor's sensitivity.
    workload: speed_rpm, angle_tolerance_deg (from the torque sensitivity: tolerated torque loss / dT/dtheta),
              encoder_share_deg, i_ref_a, chop_band (fraction), i_abs_max_a (stage / winding limit), i_trip_a
    model_quantities: L_min_h (smallest incremental inductance in the window), bus_v, R_ohm
    returns per-item budgets (seconds) and what each item is derived from"""
    w, q = workload, model_quantities
    deg_s = 6.0 * float(w['speed_rpm'])
    tol = float(w['angle_tolerance_deg'])
    enc = float(w.get('encoder_share_deg', 0.0))
    out = dict(angle_rate_deg_s=deg_s, angle_window_s=tol / deg_s,
               angle_after_encoder_s=max(tol - enc, 0.0) / deg_s,
               angle_basis='%.3g deg tolerance at %g rpm (%.0f deg/s); encoder takes %.3g deg' % (
                   tol, w['speed_rpm'], deg_s, enc))
    didt = float(q['bus_v']) / float(q['L_min_h'])
    band = 2 * float(w.get('chop_band', 0.05)) * float(w['i_ref_a'])
    out.update(di_dt_max_a_s=didt, chop_band_traverse_s=band / didt,
               current_basis='band %.3g A crossed in %.3g us at V/L_min' % (band, 1e6 * band / didt))
    if w.get('i_abs_max_a') and w.get('i_trip_a'):
        head = float(w['i_abs_max_a']) - float(w['i_trip_a'])
        out.update(fault_to_gates_off_s=head / didt,
                   fault_basis='(i_abs_max %.3g - trip %.3g A) / (V/L_min): independent comparator path' % (
                       float(w['i_abs_max_a']), float(w['i_trip_a'])))
    return out


def timing_capability(firmware, binding, stage):
    """latencies per level; unknown stays None"""
    cap = _j(_get(firmware, 'capabilities_json'), {})
    lv = dict(chip=dict(adc_conversion_s=cap.get('adc_conversion_s'), timer_hz=cap.get('timer_hz')),
              board=dict(encoder_capture=cap.get('encoder_capture'), adc_filter_s=cap.get('adc_filter_s')),
              firmware=dict(loop_hz=cap.get('loop_hz'), compute_s=cap.get('compute_s'), jitter_s=cap.get('jitter_s'),
                            angle_events=cap.get('angle_events'), pwm_hz=cap.get('pwm_hz'),
                            critical_path=cap.get('critical_path', 'unknown')),
              stage=dict(gate_delay_s=_get(stage, 'gate_delay_s') or None, dead_time_s=_get(stage, 'dead_time_s'),
                         fault_trip_s=_get(stage, 'fault_trip_s') or None))

    def s(*xs):
        return None if any(x is None for x in xs) else sum(xs)
    loop_T = 1.0 / lv['firmware']['loop_hz'] if lv['firmware']['loop_hz'] else None
    cur_lat = s(lv['chip']['adc_conversion_s'], lv['board']['adc_filter_s'], lv['firmware']['compute_s'],
                lv['stage']['gate_delay_s'])
    ang_lat = (lv['stage']['gate_delay_s'] if lv['firmware']['angle_events'] == 'timer-capture'
               else s(loop_T, lv['firmware']['compute_s'], lv['stage']['gate_delay_s']))
    return dict(levels=lv, current_latency_s=cur_lat, angle_latency_s=ang_lat, loop_period_s=loop_T,
                angle_pwm_sync=cap.get('angle_pwm_sync', True),
                pwm_period_s=1.0 / lv['firmware']['pwm_hz'] if lv['firmware']['pwm_hz'] else None)


def timing_check(budget, cap):
    out = []
    crit = cap['levels']['firmware']['critical_path']
    if crit in OFF_CRITICAL_PATH:
        out.append(dict(item='critical path', ok=False, why='critical path through %s (Linux / RPC / logging '
                                                             'must stay out)' % crit))
    a = cap['angle_latency_s']
    j = cap['levels']['firmware']['jitter_s']
    pw = cap['pwm_period_s'] if cap['angle_pwm_sync'] else 0.0
    tot = None if a is None or j is None else a + j + (pw or 0.0)
    out.append(dict(item='angle events', ok=None if tot is None else tot <= budget['angle_after_encoder_s'],
                    need_s=budget['angle_after_encoder_s'], have_s=tot,
                    why='latency + jitter + PWM granularity vs the angle budget after the encoder'
                    if tot is not None else 'latency or jitter unknown'))
    c = cap['current_latency_s']
    lp = cap['loop_period_s']
    tc = None if c is None or lp is None else c + lp
    out.append(dict(item='current loop', ok=None if tc is None else tc <= budget['chop_band_traverse_s'] * 2,
                    need_s=budget['chop_band_traverse_s'] * 2, have_s=tc,
                    why='sample + filter + compute + gate + loop period vs 2 x band traverse (overshoot <= one '
                        'band)' if tc is not None else 'ADC / filter / compute / gate latency unknown'))
    if 'fault_to_gates_off_s' in budget:
        ft = cap['levels']['stage']['fault_trip_s']
        out.append(dict(item='fault to gates off', ok=None if ft is None else ft <= budget['fault_to_gates_off_s'],
                        need_s=budget['fault_to_gates_off_s'], have_s=ft,
                        why='independent comparator path' if ft else 'no hardware trip path stated (unknown)'))
    return out


# ------------------------------------------------------------------------------------------------ assessment
def assess(model, algorithm, firmware, binding, stage, workload=None, model_quantities=None, replay=None,
           envelopes=()):
    """one ControllerCompatibilityRun dict. replay: {'workload_met': bool, 'reduced_envelope': {...} | None,
    'evidence': 'simulated'} from the timing replay; envelopes: ValidatedOperatingEnvelope rows (measured ones count)"""
    reasons = []
    em = equation_match(model, algorithm, stage)
    alg_fw = _j(_get(firmware, 'algorithms_json'), [])
    implemented = _get(algorithm, 'name') in alg_fw
    if not implemented:
        em['checks'].append(dict(check='firmware implements algorithm', ok=False,
                                 why='%s %s does not implement %s' % (_get(firmware, 'library'),
                                                                      _get(firmware, 'library_version'),
                                                                      _get(algorithm, 'name'))))
        em['verdict'] = 'mismatch'
    bd = binding_check(binding, firmware, stage)
    tm = None
    if workload and model_quantities:
        bud = timing_budget(workload, model_quantities)
        cap = timing_capability(firmware, binding, stage)
        tm = dict(budget=bud, capability=cap, checks=timing_check(bud, cap))
    status = 'unverified'
    if em['verdict'] == 'mismatch':
        status = 'incompatible'
        reasons += ['equation: ' + c['why'] for c in em['checks'] if not c['ok']]
    if bd['verdict'] == 'mismatch':
        status = 'incompatible'
        reasons += ['binding: ' + c['why'] for c in bd['checks'] if c['ok'] is False]
    if tm and any(c['ok'] is False for c in tm['checks']):
        bad = [c for c in tm['checks'] if c['ok'] is False]
        reasons += ['timing (static budget): %s needs %s s, has %s s' % (
            c['item'], _fmt(c.get('need_s')), _fmt(c.get('have_s'))) for c in bad]
        if status != 'incompatible' and replay is None:
            status = 'incompatible'
            reasons.append('static budget exceeded and no replay to show otherwise')
        elif status != 'incompatible':
            reasons.append('static budget exceeded: the replay decides')
    if status not in ('incompatible',):
        if replay is not None and not replay.get('workload_met'):
            if replay.get('reduced_envelope'):
                status = 'derated'
                reasons.append('replay (simulated) misses the workload; reduced envelope %s' % (
                    json.dumps(replay['reduced_envelope'], sort_keys=True)))
            else:
                status = 'incompatible'
                reasons.append('replay (simulated) misses the workload at every reduced envelope tried')
        meas = [e for e in envelopes if _get(e, 'evidence') == 'measured' and _get(e, 'status') == 'compatible']
        if status == 'unverified':
            if meas:
                status = 'compatible'
                reasons.append('inside a measured validated envelope: %s' % _get(meas[0], 'name'))
            else:
                if bd['verdict'] == 'unknown':
                    reasons.append('binding: ' + '; '.join(c['why'] for c in bd['checks'] if c['ok'] is None))
                if tm and any(c['ok'] is None for c in tm['checks']):
                    reasons.append('timing unknown: ' + '; '.join(c['item'] for c in tm['checks'] if c['ok'] is None))
                reasons.append('no measured validated envelope (simulation alone never makes compatible, '
                               'D-mdc-3)' + (': the simulated replay meets the workload' if replay else ''))
    return dict(version=VERSION, status=status, reasons=reasons, equation_match=em, board_binding=bd,
                timing=tm, performance=dict(replay=replay, evidence=(replay or {}).get('evidence', 'none'),
                                            torque_credit=em['torque_credit']))


def _fmt(x):
    return 'unknown' if x is None else '%.3g' % x


def run_row(name, model, algorithm, firmware, binding, stage, res, workload=None):
    return dict(name=name, model_ref=_get(model, 'name'), algorithm_ref=_get(algorithm, 'name'),
                firmware_ref=_get(firmware, 'name'), binding_ref=_get(binding, 'name'), stage_ref=_get(stage, 'name'),
                workload_json=json.dumps(workload or {}), equation_match_json=json.dumps(res['equation_match']),
                binding_json=json.dumps(res['board_binding']), timing_json=json.dumps(res['timing'], default=str),
                performance_json=json.dumps(res['performance'], default=str), status=res['status'],
                reasons_json=json.dumps(res['reasons']), evidence=res['performance']['evidence'])


# ------------------------------------------------------------------------------------------------ analysis
def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls, {}) if manager is not None else {}
    return {getattr(r, 'name', k): r for k, r in t.items()}


@read_only
def controller_compatibility(manager=None, model='', algorithm='', firmware='', binding='', stage='',
                             workload='', model_quantities='', **_):
    """analysis motors-controller-compatibility: assess one seeded combination (row names)"""
    from motors import motor_control_seed as MS
    tabs = dict(MotorModelRevision=MS.SEED_MODELS, ControlAlgorithmDefinition=MS.SEED_ALGORITHMS,
                FirmwareBuildProfile=MS.SEED_FIRMWARE, BoardPinBinding=MS.SEED_BINDINGS,
                PowerStageProfile=MS.SEED_STAGES)
    got = {}
    for cls, want in (('MotorModelRevision', model), ('ControlAlgorithmDefinition', algorithm),
                      ('FirmwareBuildProfile', firmware), ('BoardPinBinding', binding),
                      ('PowerStageProfile', stage)):
        rows = _rows(manager, cls) or {r['name']: r for r in tabs[cls]}
        if want not in rows:
            return dict(ok=False, error='%s %r not found' % (cls, want))
        got[cls] = rows[want]
    res = assess(got['MotorModelRevision'], got['ControlAlgorithmDefinition'], got['FirmwareBuildProfile'],
                 got['BoardPinBinding'], got['PowerStageProfile'], _j(workload, None), _j(model_quantities, None),
                 envelopes=list(_rows(manager, 'ValidatedOperatingEnvelope').values()))
    res['ok'] = True
    return res
