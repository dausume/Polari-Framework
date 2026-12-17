"""
@module motors.custom.srm_timing_replay

SRM 6/4 controller TIMING REPLAY (task 2026-12-15). The drive in time (srm_drive_sim) replays one flux map under
controller timing as it would run, so a controller is judged on the torque, ripple, current-limit misses and the
speed / load coverage it delivers - not on a pin list or a clock rate.

  1. ideal baseline (exact angle, continuous current comparator, no latency)
  2. the timing REQUIREMENT, derived from the workload and the motor's sensitivity: dT/dtheta_on and dT/dtheta_off
     at the workload speed give the angle tolerance for a stated torque loss (default 10 %); the encoder takes its
     quantum, the rest is the latency budget; the current band and the fault deadline come from V / L_min
     (control_compat.timing_budget). Never from the FEM timestep or a CPU clock.
  3. ONE impairment at a time on the ideal baseline: encoder quantization, PWM granularity, current-loop delay,
     jitter, ADC quantization; then ANGLE EVENTS tested apart from the current loop (timer-capture vs loop-polled
     commutation at the profile's loop rate, current loop ideal; and the current loop at its rate with ideal angle)
  4. each controller profile with all its numbers together (FirmwareBuildProfile + PowerStageProfile); a profile
     with unknown numbers is NOT replayed and says which are missing (the BeagleV-Fire fabric profile today)
  5. speed / load coverage per replayed profile, and the reduced envelope when the workload is missed
  6. the reference control policy, then an EQUAL tuning budget (same number of drive runs) per controller that is
     not incompatible; both reported

Everything is SIMULATED (evidence 'simulated'); no hardware, no flashing, no ASIC.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

from motors.custom import control_compat as C
from motors.custom import srm_drive_sim as D

VERSION = 'str-1'


def profile_timing(firmware, stage, i_trip_a=None):
    """srm_drive_sim timing dict from a firmware + stage row; (timing, missing[])"""
    cap = C._j(C._get(firmware, 'capabilities_json'), {})
    need = ('loop_hz', 'compute_s', 'jitter_s', 'adc_conversion_s', 'adc_filter_s')
    missing = [k for k in need if cap.get(k) is None]
    gate = C._get(stage, 'gate_delay_s') or 0.0
    if not gate:
        missing.append('stage gate_delay_s')
    if missing:
        return None, missing
    t = dict(encoder_counts_per_rev=int(cap.get('encoder_counts_per_rev') or 0), pwm_hz=float(cap.get('pwm_hz') or 0),
             loop_hz=float(cap['loop_hz']), jitter_s=float(cap['jitter_s']), adc_bits=int(cap.get('adc_bits', 12)),
             delay_s=float(cap['adc_conversion_s'] + cap['adc_filter_s'] + cap['compute_s'] + gate),
             angle_events=cap.get('angle_events', 'loop-polled'),
             angle_delay_s=gate if cap.get('angle_events') == 'timer-capture' else None,
             angle_pwm_sync=bool(cap.get('angle_pwm_sync', True)))
    if C._get(stage, 'fault_trip_s') and i_trip_a:
        t.update(trip_a=float(i_trip_a), trip_s=float(C._get(stage, 'fault_trip_s')))
    return t, []


def _summ(r, load):
    return dict(T_mean_nm=r['T_mean_nm'], ripple_pp_over_mean=r['ripple_pp_over_mean'], i_peak_a=r['i_peak_a'],
                limit_misses=r['current_limit_misses'], limit_miss_fraction=r['limit_miss_fraction'],
                hardware_trips=r['hardware_trips'], out_of_domain=r['out_of_domain'], periodic=r['periodic'],
                energy_closure_rel=r['energy_closure_rel'], p_cu_w=r['p_cu_w'],
                meets_load=r['T_mean_nm'] >= load and r['limit_miss_fraction'] < 0.01)


def sensitivity(fmap, R, V, rpm, on, off, i_ref, d_deg=1.0, **kw):
    T = {}
    for k, (a, b) in dict(base=(on, off), on_p=(on + d_deg, off), on_m=(on - d_deg, off),
                          off_p=(on, off + d_deg), off_m=(on, off - d_deg)).items():
        T[k] = D.simulate(fmap, R, V, rpm, 3, a, b, i_ref, **kw)['T_mean_nm']
    return dict(T_nm=T['base'], dT_dtheta_on_nm_deg=(T['on_p'] - T['on_m']) / (2 * d_deg),
                dT_dtheta_off_nm_deg=(T['off_p'] - T['off_m']) / (2 * d_deg))


def replay(fmap, R, V, rpm, on, off, i_ref, load_nm, controllers, workload=None, L_min_h=None, speeds=None,
           loads=None, tune_budget=8, dt=1e-6, periods=3, i_limit=None, torque_loss_allowed=0.10):
    """controllers: [(name, firmware_row, stage_row, status_from_compat)] ; returns the full replay record"""
    kw = dict(dt=dt, periods=periods, i_limit=i_limit)
    out = dict(version=VERSION, evidence='simulated', rpm=rpm, bus_v=V, load_nm=load_nm, reference_policy=dict(
        theta_on_deg=on, theta_off_deg=off, i_ref_a=i_ref))
    base = D.simulate(fmap, R, V, rpm, 3, on, off, i_ref, **kw)
    out['ideal'] = _summ(base, load_nm)
    sens = sensitivity(fmap, R, V, rpm, on, off, i_ref, **kw)
    worst = max(abs(sens['dT_dtheta_on_nm_deg']), abs(sens['dT_dtheta_off_nm_deg']), 1e-12)
    tol = torque_loss_allowed * abs(sens['T_nm']) / worst
    out['sensitivity'] = dict(sens, angle_tolerance_deg=tol,
                              basis='%.0f %% torque loss allowed / worst |dT/dtheta|' % (100 * torque_loss_allowed))
    if L_min_h is None:
        u = fmap.pitch / 2
        L_min_h = (fmap.psi(u, 0.2 * i_ref) - fmap.psi(u, 0.1 * i_ref)) / (0.1 * i_ref)
    out['L_min_h'] = L_min_h
    wl = dict(speed_rpm=rpm, angle_tolerance_deg=tol, i_ref_a=i_ref, chop_band=0.05, **(workload or {}))
    out['controllers'] = {}
    for name, fw, st, status in controllers:
        cap = C._j(C._get(fw, 'capabilities_json'), {})
        enc = cap.get('encoder_counts_per_rev')
        w = dict(wl, encoder_share_deg=360.0 / enc if enc else 0.0)
        bud = C.timing_budget(w, dict(L_min_h=L_min_h, bus_v=V, R_ohm=R)) if L_min_h else None
        tm, missing = profile_timing(fw, st, w.get('i_trip_a'))
        rec = dict(compat_status=status, budget=bud)
        if status == 'incompatible':
            rec['replay'] = 'not replayed: incompatible (%s)' % name
            out['controllers'][name] = rec
            continue
        if tm is None:
            rec['replay'] = 'not replayed: unknown %s (not claimed to pass)' % ', '.join(missing)
            out['controllers'][name] = rec
            continue
        one = {}
        for label, inj in (('encoder', dict(encoder_counts_per_rev=tm['encoder_counts_per_rev'])),
                           ('pwm granularity', dict(pwm_hz=tm['pwm_hz'], angle_pwm_sync=True)),
                           ('current-loop delay', dict(delay_s=tm['delay_s'], angle_delay_s=0.0)),
                           ('jitter', dict(jitter_s=tm['jitter_s'])),
                           ('adc quantization', dict(adc_bits=tm['adc_bits'])),
                           ('angle events %s at loop rate' % tm['angle_events'],
                            dict(loop_hz=0.0, angle_events=tm['angle_events'])),
                           ('angle events loop-polled at loop rate (comparison)',
                            dict(loop_hz=tm['loop_hz'], angle_events='loop-polled', delay_s=0.0)),
                           ('current loop at loop rate, angle ideal',
                            dict(loop_hz=tm['loop_hz'], angle_events='ideal', delay_s=tm['delay_s'],
                                 angle_delay_s=0.0))):
            if label.startswith('angle events') and 'loop-polled' not in label and tm['angle_events'] != 'loop-polled':
                inj = dict(angle_events='timer-capture', encoder_counts_per_rev=tm['encoder_counts_per_rev'],
                           angle_delay_s=tm['angle_delay_s'] or 0.0)
            r = D.simulate(fmap, R, V, rpm, 3, on, off, i_ref, timing=inj, **kw)
            one[label] = dict(_summ(r, load_nm), dT_vs_ideal=r['T_mean_nm'] / base['T_mean_nm'] - 1.0)
        rec['one_at_a_time'] = one
        full = D.simulate(fmap, R, V, rpm, 3, on, off, i_ref, timing=tm, **kw)
        rec['all_together'] = dict(_summ(full, load_nm), dT_vs_ideal=full['T_mean_nm'] / base['T_mean_nm'] - 1.0,
                                   timing=tm)
        rec['coverage'] = coverage(fmap, R, V, on, off, i_ref, tm, speeds or (1000.0, 2000.0, rpm),
                                   loads or (0.5 * load_nm, load_nm), **kw)
        rec['tuning'] = tune(fmap, R, V, rpm, on, off, i_ref, tm, load_nm, tune_budget, **kw)
        out['controllers'][name] = rec
    out['ideal_coverage'] = coverage(fmap, R, V, on, off, i_ref, None, speeds or (1000.0, 2000.0, rpm),
                                     loads or (0.5 * load_nm, load_nm), **kw)
    out['ideal_tuning'] = tune(fmap, R, V, rpm, on, off, i_ref, None, load_nm, tune_budget, **kw)
    return out


def coverage(fmap, R, V, on, off, i_ref, timing, speeds, loads, **kw):
    pts = []
    for s in speeds:
        r = D.simulate(fmap, R, V, s, 3, on, off, i_ref, timing=timing, **kw)
        for L in loads:
            pts.append(dict(speed_rpm=s, load_nm=L, T_mean_nm=r['T_mean_nm'],
                            limit_miss_fraction=r['limit_miss_fraction'],
                            met=r['T_mean_nm'] >= L and r['limit_miss_fraction'] < 0.01))
    met = [p for p in pts if p['met']]
    red = {'%g' % L: [p['speed_rpm'] for p in pts if p['load_nm'] == L and p['met']] for L in loads}
    return dict(points=pts, fraction_met=len(met) / len(pts), speeds_met_per_load=red)


def tune(fmap, R, V, rpm, on, off, i_ref, timing, load_nm, budget, **kw):
    """EQUAL budget: exactly `budget` drive runs, coordinate search over (theta_on, theta_off) at the reference
    chop level (the thermal allowance is not raised by tuning)"""
    best = dict(on=on, off=off, T=D.simulate(fmap, R, V, rpm, 3, on, off, i_ref, timing=timing, **kw)['T_mean_nm'])
    used, step = 1, 4.0
    while used < budget:
        improved = False
        for d_on, d_off in ((step, 0), (-step, 0), (0, step), (0, -step)):
            if used >= budget:
                break
            a, b = best['on'] + d_on, best['off'] + d_off
            if b <= a + 1.0:
                continue
            T = D.simulate(fmap, R, V, rpm, 3, a, b, i_ref, timing=timing, **kw)['T_mean_nm']
            used += 1
            if T > best['T']:
                best, improved = dict(on=a, off=b, T=T), True
        if not improved:
            step /= 2
    return dict(budget_runs=budget, runs_used=used, theta_on_deg=best['on'], theta_off_deg=best['off'],
                T_mean_nm=best['T'], meets_load=best['T'] >= load_nm)


def design_map(design, refine=True, speeds=(1000.0, 2000.0, 3000.0), ambient_c=25.0, fixed=None):
    """flux map + hot R + reference policy for an SRM campaign design (FEM; minutes). The chop level is the
    campaign's hot-spot-limited one (adapter srm-3), the LOWEST over the workload speeds at the nominal bus and
    ambient_c: one fixed level the whole speed range can hold without the winding hot spot passing its limit."""
    from motors.custom import campaign_srm as S
    FX = S.fixed_for(fixed)                      # a named family sets the winding limit (adapter srm-7)
    g, der = S.gates(design, fixed or {})
    if not all(x['ok'] for x in g):
        return None, dict(error='gates: ' + '; '.join(x['why'] for x in g if not x['ok']))
    P = der['params']
    card = S._card(P, FX['bus_v'], 25.0, full=True)
    geo = S.fmap_geo(P)
    if refine:
        tab, err = S._psi_table(P, card['rated_current_a'], angles_deg=S.MAP_ANGLES_DEG, fractions=S.MAP_FRACTIONS)
        fm = None if err else D.FluxMap([math.radians(a) for a in S.MAP_ANGLES_DEG], tab['currents'], tab['psi'], 4,
                                        'fem-map')
    else:
        tab, err = S._psi_table(P, card['rated_current_a'])
        fm = None if err else D.two_position_map(tab['currents'], tab['psi'][0], tab['psi'][1], geo['bs'], geo['br'],
                                                 4)
    if err:
        return None, dict(error=err)
    on, off = S._policy(geo)
    ccard = S._card(P, FX['bus_v'], ambient_c)          # the rating at this ambient (no FEM)
    i_mean = min(ccard['rated_current_a'], FX['driver_i_max_a'])
    hs_pts = []
    i_ref = i_mean
    if fm is not None:
        for sp in speeds:
            corner = dict(speed_rpm=float(sp), supply_v=FX['bus_v'], ambient_c=ambient_c)
            _r, i_s, _sl, _hs, dr = S._hot_spot_derate(fm, ccard, geo, P, design, corner, FX, float(sp), on,
                                                       off, i_mean)
            hs_pts.append(dict(speed_rpm=float(sp), **dr))
            i_ref = min(i_ref, i_s)
    cur = tab['currents']
    psi_u = tab['psi'][-1]                      # last row = unaligned (two-position) / 45 deg (map)
    L_min = min((psi_u[k + 1] - psi_u[k]) / (cur[k + 1] - cur[k]) for k in range(len(cur) - 1))
    return fm, dict(R=card['phase_resistance_ohm_hot'], i_ref=i_ref, i_ref_mean_rated=i_mean, hot_spot=hs_pts,
                    on=on, off=off, L_min_h=L_min, card_rated_a=card['rated_current_a'], params=P,
                    allowed_copper_loss_w=card['allowed_copper_loss_w'])


COMBOS = (('MCU timer/ADC/trip (design target)', 'alg:srm-angle-chop', 'fw:polari-srm-mcu-timer-adc-trip',
           'bind:stm32g4-srm', 'ps:asym-half-bridge-3ph'),
          ('MCU timer/ADC/trip, 80 kHz chop (design target B)', 'alg:srm-angle-chop',
           'fw:polari-srm-mcu-timer-adc-trip-80k', 'bind:stm32g4-srm', 'ps:asym-half-bridge-3ph'),
          ('BeagleV-Fire fabric (optional)', 'alg:srm-angle-chop', 'fw:beaglev-fire-fabric-srm',
           'bind:beaglev-fire-fabric', 'ps:asym-half-bridge-3ph'),
          ('stock SimpleFOC BLDC (foc-current)', 'alg:foc-current-bldc', 'fw:simplefoc-v2.4.0-esp32c3-inline',
           'bind:esp32c3-inline', 'ps:3-half-bridge-inline'))
MODEL = 'mm:srm-6-4-base:psi-map-1'


def _index():
    from motors import motor_control_seed as MS
    return {r['name']: r for t in (MS.SEED_MODELS, MS.SEED_ALGORITHMS, MS.SEED_FIRMWARE, MS.SEED_BINDINGS,
                                   MS.SEED_STAGES) for r in t}


def run(fm, R, V, rpm, on, off, i_ref, load, L_min_h, i_abs_max_a=3.0, i_trip_a=None, tune_budget=8, **kw):
    """the whole replay for the seeded SRM controllers + the separate per-controller assessments"""
    idx = _index()
    wl = dict(i_abs_max_a=i_abs_max_a, i_trip_a=i_trip_a or min(1.5 * i_ref, 0.95 * i_abs_max_a))
    pre = {n: C.assess(idx[MODEL], idx[a], idx[f], idx[b], idx[s]) for n, a, f, b, s in COMBOS}
    ctl = [(n, idx[f], idx[s], 'incompatible' if pre[n]['status'] == 'incompatible' else 'replay')
           for n, a, f, b, s in COMBOS]
    rec = replay(fm, R, V, rpm, on, off, i_ref, load, ctl, workload=wl, L_min_h=L_min_h, tune_budget=tune_budget,
                 **kw)
    tol = rec['sensitivity']['angle_tolerance_deg']
    L_min_h = rec['L_min_h']
    out = {}
    for n, a, f, b, s in COMBOS:
        c = rec['controllers'][n]
        rp = None
        if isinstance(c.get('all_together'), dict):
            # the workload is the whole speed range at the load (start-up and acceleration included)
            pts = [p for p in c['coverage']['points'] if p['load_nm'] == load]
            ok = [p['speed_rpm'] for p in pts if p['met']]
            met = len(ok) == len(pts) and c['all_together']['meets_load']
            miss = ['%g rpm (T %.3g N m, limit misses %.1f %%)' % (p['speed_rpm'], p['T_mean_nm'],
                                                                   100 * p['limit_miss_fraction'])
                    for p in pts if not p['met']]
            rp = dict(workload_met=met, evidence='simulated', missed_points=miss,
                      reduced_envelope=None if met or not ok else dict(speeds_met_rpm=ok, load_nm=load))
        enc = C._j(idx[f]['capabilities_json'], {}).get('encoder_counts_per_rev')
        w = dict(speed_rpm=rpm, angle_tolerance_deg=tol, i_ref_a=i_ref, chop_band=0.05,
                 encoder_share_deg=360.0 / enc if enc else 0.0, **wl)
        v = C.assess(idx[MODEL], idx[a], idx[f], idx[b], idx[s], w, dict(L_min_h=L_min_h, bus_v=V, R_ohm=R),
                     replay=rp)
        out[n] = dict(status=v['status'], reasons=v['reasons'], equation=v['equation_match']['verdict'],
                      binding=v['board_binding']['verdict'], timing=v['timing'], replay=rp)
    rec['assessments'] = out
    return rec


@read_only
def srm_timing_replay(manager=None, radii='', teeth='', steel='', potting='', rpm='', load_nm='', tune_budget='',
                      ambient_c='', scale='', wire_awg='', **_):
    """analysis motors-srm-timing-replay: FEM map of one SRM campaign design (minutes), then the replay"""
    design = dict(radii=radii or 'wide', teeth=teeth or 'B', steel=steel or 'm400-50a-0.5-radial-normal',
                  potting=potting or 'air', scale=float(scale or 1.0), wire_awg=int(float(wire_awg or 24)))
    fm, info = design_map(design, ambient_c=float(ambient_c or 25.0))
    if fm is None:
        return dict(ok=False, error=info['error'])
    rec = run(fm, info['R'], 24.0, float(rpm or 3000), info['on'], info['off'], info['i_ref'],
              float(load_nm or 0.005), info['L_min_h'], tune_budget=int(tune_budget or 8))
    rec.update(ok=True, design=design, ambient_c=float(ambient_c or 25.0), map_info={k: v for k, v in info.items() if k != 'params'})
    return json.loads(json.dumps(rec, default=float))
