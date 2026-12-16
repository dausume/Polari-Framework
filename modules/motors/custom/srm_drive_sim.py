"""
@module motors.custom.srm_drive_sim

The SRM drive in time (task 2026-12-15): every phase on its own asymmetric half-bridge, rotor-angle commutation plus
independent phase-current chopping, and the controller's timing as it would really run (encoder quantization, PWM
update granularity, sample-to-output delay, jitter, ADC quantization). Used by the 6/4 SRM campaign (screening and
finalists) and the timing replay (motors.custom.srm_timing_replay).

Equations (per phase k, rotor at constant mechanical speed omega):
    v_k = R i_k + d psi_k / dt,   psi_k = psi(phi_k, i_k)        (flux linkage state; i from the INVERSE map)
    T_k = d W'(phi_k, i) / d phi  at constant i,   W'(phi, i) = integral_0^i psi(phi, i') di'   (co-energy)
    bridge: +V (both switches on), 0 (soft chop: one switch, diode freewheel), -V (both off: demagnetise through the
    diodes while i > 0); i never goes negative.
phi_k = rotor angle from phase k's aligned position (rad, mechanical), folded into (-pitch/2, pitch/2]; psi is even in
phi and the torque odd (motoring while phi < 0, approaching alignment).

Flux maps (FluxMap):
  two-position   psi between the aligned and unaligned curves through the pole-overlap profile (axf_srm_waveform):
                 SCREENING only (the shape between the two positions is assumed)
  fem-map        psi(phi, i) solved at intermediate angles (axf_srm.flux_linkage(phi=...)): the finalists' map
Both are PCHIP in angle and current on a fine grid, the co-energy by quadrature of that same psi, the torque by
differentiating that co-energy: one function, so the energy closes. An inverse lookup outside the solved current range
is EXTRAPOLATED on the last incremental inductance and COUNTED (out_of_domain), never clipped; a run with any such
event is not a qualified result.

Checks in every result: energy closure over the reported window (E_in = E_cu + W_mech + delta W_field), periodicity
(phase current at the window ends), and - when asked - timestep convergence (the same run at dt / 2). Losses: copper
from the current waveform (winding heat), classical eddy from the tooth flux-density waveform (steel heat), kept apart;
hysteresis only where the grade has open coefficients inside their fit domain, else missing (never zero).
"""
import math

import numpy as np

VERSION = 'sds-1'


class FluxMap:
    def __init__(self, phis, currents, psi, nr, kind, n_phi=181, n_i=241):
        """phis: angles from aligned, 0 .. pitch / 2 (rad, increasing); currents: increasing, starting at 0;
        psi[len(phis)][len(currents)] (Wb-turn), psi[.][0] = 0."""
        from scipy.interpolate import PchipInterpolator
        self.kind, self.nr = kind, int(nr)
        self.pitch = 2 * math.pi / self.nr
        P = np.asarray(psi, float)
        ph = np.asarray(phis, float)
        cu = np.asarray(currents, float)
        if cu[0] != 0.0:
            cu = np.concatenate([[0.0], cu])
            P = np.concatenate([np.zeros((P.shape[0], 1)), P], axis=1)
        self.i_max = float(cu[-1])
        self.ig = np.linspace(0.0, self.i_max, n_i)
        self.pg = np.linspace(0.0, self.pitch / 2, n_phi)
        # PCHIP in current (monotone), then in angle
        Pi = np.array([PchipInterpolator(cu, row)(self.ig) for row in P])            # [phis][ig]
        self.psi_g = np.array([PchipInterpolator(ph, Pi[:, j])(self.pg) for j in range(n_i)]).T   # [pg][ig]
        self.w_g = np.concatenate([np.zeros((n_phi, 1)), np.cumsum(
            0.5 * (self.psi_g[:, 1:] + self.psi_g[:, :-1]) * np.diff(self.ig)[None, :], axis=1)], axis=1)
        self.t_g = np.gradient(self.w_g, self.pg, axis=0)                              # dW'/d|phi| [pg][ig]
        self.dphi = self.pg[1] - self.pg[0]
        self.out_of_domain = 0
        self.max_excess = 0.0
        self.solved = dict(phis_deg=[round(math.degrees(p), 3) for p in ph], currents_a=[float(c) for c in cu])

    def _fold(self, phi):
        p = (phi + self.pitch / 2) % self.pitch - self.pitch / 2
        return abs(p), (1.0 if p >= 0 else -1.0)

    def _row(self, grid, a):
        x = a / self.dphi
        j = min(int(x), len(self.pg) - 2)
        w = x - j
        return grid[j] * (1 - w) + grid[j + 1] * w

    def psi(self, phi, i):
        a, _ = self._fold(phi)
        return float(np.interp(i, self.ig, self._row(self.psi_g, a)))

    def current(self, phi, psi):
        if psi <= 0.0:
            return 0.0
        a, _ = self._fold(phi)
        row = self._row(self.psi_g, a)
        if psi <= row[-1]:
            return float(np.interp(psi, row, self.ig))
        # beyond the solved current: extrapolate on the last incremental inductance, and COUNT it
        l_inc = (row[-1] - row[-2]) / (self.ig[-1] - self.ig[-2])
        i = self.i_max + (psi - row[-1]) / max(l_inc, 1e-12)
        self.out_of_domain += 1
        self.max_excess = max(self.max_excess, i / self.i_max - 1.0)
        return float(i)

    def torque(self, phi, i):
        a, s = self._fold(phi)
        row = self._row(self.t_g, a)
        if i > self.i_max:
            # co-energy slope beyond the map: the last current's torque per amp held (flagged by current())
            return s * float(row[-1] * i / self.i_max)
        return s * float(np.interp(i, self.ig, row))

    def coenergy(self, phi, i):
        a, _ = self._fold(phi)
        return float(np.interp(min(i, self.i_max), self.ig, self._row(self.w_g, a)))

    def stroke_check(self):
        """consistency: integral of torque from unaligned to aligned at constant i = W'(aligned) - W'(unaligned)"""
        j = len(self.ig) - 1
        integ = -np.trapz(self.t_g[:, j], self.pg)
        diff = self.w_g[0, j] - self.w_g[-1, j]
        return dict(integral_j=float(integ), coenergy_difference_j=float(diff),
                    rel=float(abs(integ - diff) / max(abs(diff), 1e-15)))


def two_position_map(currents, psi_a, psi_u, beta_s, beta_r, nr, n_phi_solved=31):
    """the screening map: psi between the aligned and unaligned curves through the pole-overlap profile"""
    from motors.custom.axf_srm_waveform import overlap_profile
    f, _df, geo = overlap_profile(beta_s, beta_r, nr)
    phis = np.linspace(0.0, math.pi / nr, n_phi_solved)
    fa = np.asarray([float(f(p)) for p in phis])
    pa, pu = np.asarray(psi_a, float), np.asarray(psi_u, float)
    psi = pu[None, :] + (pa - pu)[None, :] * fa[:, None]
    return FluxMap(phis, currents, psi, nr, 'two-position')


IDEAL = dict(encoder_counts_per_rev=0, pwm_hz=0.0, loop_hz=0.0, delay_s=0.0, jitter_s=0.0, adc_bits=0,
             angle_events='ideal', angle_delay_s=None, angle_pwm_sync=True, trip_a=0.0, trip_s=0.0)


def simulate(fmap, R, V, rpm, m, theta_on_deg, theta_off_deg, i_ref, dt=1e-6, periods=6, timing=None,
             i_limit=None, band=0.05, seed=1, i_adc_fullscale=None, record=False):
    """all m phases at constant speed. theta_on / theta_off: degrees MECHANICAL from each phase's aligned position
    (negative = before alignment: motoring). Reports the LAST electrical period.
    timing (IDEAL when None): encoder_counts_per_rev (angle quantization, 0 = exact), pwm_hz (switch states change
    only on PWM edges, 0 = continuous), loop_hz (current comparator evaluated at this rate, 0 = every step), delay_s
    (sample-to-output: ADC + filter + compute + gate driver), jitter_s (uniform 0..jitter added per decision, fixed
    seed), adc_bits (current quantization over i_adc_fullscale), angle_events 'ideal' | 'timer-capture' (commutation
    from the quantized angle, exact time) | 'loop-polled' (commutation decided at loop instants only), angle_delay_s
    (compare -> gate latency of commutation events; None = delay_s), trip_a / trip_s (independent hardware
    over-current trip: comparator level and its gates-off deadline; 0 = none), angle_pwm_sync (commutation waits
    for the next PWM edge; False = timer compare drives the gates directly)."""
    tm = dict(IDEAL, **(timing or {}))
    rng = np.random.default_rng(seed)
    omega = 2 * math.pi * rpm / 60.0
    stroke = 2 * math.pi / (m * fmap.nr)
    t_elec = 2 * math.pi / (fmap.nr * omega)
    n_steps = int(round(periods * t_elec / dt))
    on, off = math.radians(theta_on_deg), math.radians(theta_off_deg)
    i_lim = i_limit if i_limit is not None else 1.25 * i_ref
    q_ang = 2 * math.pi / tm['encoder_counts_per_rev'] if tm['encoder_counts_per_rev'] else 0.0
    pwm_T = 1.0 / tm['pwm_hz'] if tm['pwm_hz'] else 0.0
    loop_T = 1.0 / tm['loop_hz'] if tm['loop_hz'] else 0.0
    fs = i_adc_fullscale or 2.0 * i_lim
    q_i = fs / (2 ** tm['adc_bits']) if tm['adc_bits'] else 0.0
    psi = np.zeros(m)
    cur = np.zeros(m)
    state = np.zeros(m, int)            # +1 = +V, 0 = freewheel, -1 = -V (demag)
    cmd = np.zeros(m, int)
    pending = []                         # (t_apply, phase, state, source)
    next_loop = 0.0
    fired = np.zeros(m, bool)
    win = np.zeros(m, bool)
    tripping = np.zeros(m, bool)
    trip_a = tm['trip_a']
    a_lat_fixed = tm['delay_s'] if tm['angle_delay_s'] is None else tm['angle_delay_s']

    def a_lat():
        return a_lat_fixed + (rng.uniform(0, tm['jitter_s']) if tm['jitter_s'] else 0.0)

    def c_lat():
        return tm['delay_s'] + (rng.uniform(0, tm['jitter_s']) if tm['jitter_s'] else 0.0)

    def _order(k, want, t, lat, sync=True, src='loop'):
        if want == cmd[k]:
            return
        cmd[k] = want
        ta = t + lat()
        if pwm_T and sync:
            ta = math.ceil(ta / pwm_T - 1e-9) * pwm_T
        pending.append((ta, k, want, src))
    t0 = (periods - 1) * t_elec
    acc = dict(e_in=0.0, e_cu=0.0, w_mech=0.0, n=0, T_sum=0.0, T_min=1e9, T_max=-1e9, i2=np.zeros(m),
               misses=0, i_peak=0.0, trips=0)
    psi0_win = cur0_win = None
    ood0 = fmap.out_of_domain
    trace = [] if record else None
    for n in range(n_steps):
        t = n * dt
        theta = omega * t
        if psi0_win is None and t >= t0:
            psi0_win, cur0_win = psi.copy(), cur.copy()
            wf0 = sum(psi[k] * cur[k] - fmap.coenergy(theta - k * stroke, cur[k]) for k in range(m))
        # ---- controller decisions (sampled, quantized, delayed) ----
        # the current loop runs at loop instants; angle (commutation) events run every step when they are hardware
        # timer-capture / compare events ('ideal' | 'timer-capture') and only at loop instants when 'loop-polled'.
        # Each kind has its own latency: delay_s (ADC + filter + compute + gate) for the current loop, angle_delay_s
        # (compare -> gate) for commutation.
        loop_tick = loop_T == 0.0 or t >= next_loop - 1e-15
        if loop_tick and loop_T:
            next_loop += loop_T
        ang_tick = loop_tick or tm['angle_events'] != 'loop-polled'
        if ang_tick:
            th_s = theta
            if q_ang:
                th_s = math.floor(th_s / q_ang) * q_ang
            for k in range(m):
                phi = (th_s - k * stroke + fmap.pitch / 2) % fmap.pitch - fmap.pitch / 2
                w = on <= phi < off
                if w != win[k]:
                    win[k] = w
                    _order(k, 1 if w else (-1 if cur[k] > 0 else 0), t, a_lat, tm['angle_pwm_sync'], 'angle')
        if loop_tick:
            for k in range(m):
                i_s = cur[k]
                if q_i:
                    i_s = math.floor(i_s / q_i) * q_i
                if win[k]:
                    if i_s < i_ref * (1 - band):
                        want = 1
                    elif i_s > i_ref * (1 + band):
                        want = 0
                    else:
                        want = cmd[k] if cmd[k] >= 0 else 1
                else:
                    want = -1 if cur[k] > 0 else 0
                _order(k, want, t, c_lat)
        if trip_a:
            for k in range(m):
                if cur[k] > trip_a and not tripping[k]:
                    tripping[k] = True
                    acc['trips'] += 1
                    pending.append((t + tm['trip_s'], k, 0, 'trip'))
                    cmd[k] = 0
                elif cur[k] < trip_a * 0.9:
                    tripping[k] = False
        if pending:
            # applied in time order; a current-loop +V order that lands after its window closed is blocked (the
            # gates are ANDed with the commutation window in hardware), so a stale chop order never re-energizes
            keep = []
            for ta, k, s_, src in sorted(pending, key=lambda x: x[0]):
                if ta <= t + 1e-15:
                    if not (src == 'loop' and s_ == 1 and not win[k]):
                        state[k] = s_
                else:
                    keep.append((ta, k, s_, src))
            pending = keep
        # ---- the plant: Heun on psi ----
        th1 = theta + omega * dt
        T_n = T_1 = 0.0
        p_in = p_cu = 0.0
        for k in range(m):
            phi0, phi1 = theta - k * stroke, th1 - k * stroke
            i0 = cur[k]
            v = V * state[k] if (state[k] != -1 or i0 > 0) else 0.0
            if state[k] == -1 and psi[k] <= 0:
                v = 0.0
            k1 = v - R * i0
            ps = max(psi[k] + k1 * dt, 0.0)
            i_s = fmap.current(phi1, ps)
            k2 = v - R * i_s
            pn = max(psi[k] + 0.5 * (k1 + k2) * dt, 0.0)
            i1 = fmap.current(phi1, pn)
            T_n += fmap.torque(phi0, i0)
            T_1 += fmap.torque(phi1, i1)
            p_in += v * 0.5 * (i0 + i1)
            p_cu += R * 0.5 * (i0 * i0 + i1 * i1)
            psi[k], cur[k] = pn, i1
        if t >= t0:
            acc['e_in'] += p_in * dt
            acc['e_cu'] += p_cu * dt
            acc['w_mech'] += 0.5 * (T_n + T_1) * omega * dt
            acc['T_sum'] += T_1
            acc['n'] += 1
            acc['T_min'] = min(acc['T_min'], T_1)
            acc['T_max'] = max(acc['T_max'], T_1)
            acc['i2'] += cur * cur
            pk = float(cur.max())
            acc['i_peak'] = max(acc['i_peak'], pk)
            if pk > i_lim:
                acc['misses'] += 1
            if record and n % 10 == 0:
                trace.append((t, theta, cur.copy(), T_1, state.copy()))
        fired |= cur > 0
    theta_end = omega * n_steps * dt
    wf1 = sum(psi[k] * cur[k] - fmap.coenergy(theta_end - k * stroke, cur[k]) for k in range(m))
    T_mean = acc['T_sum'] / max(acc['n'], 1)
    closure = acc['e_in'] - acc['e_cu'] - acc['w_mech'] - (wf1 - wf0)
    i_rms = np.sqrt(acc['i2'] / max(acc['n'], 1))
    per = float(np.max(np.abs(cur - cur0_win))) / max(acc['i_peak'], 1e-12)
    out = dict(ok=True, version=VERSION, map_kind=fmap.kind, rpm=rpm, theta_on_deg=theta_on_deg,
               theta_off_deg=theta_off_deg, i_ref_a=i_ref, dt_s=dt, t_elec_s=t_elec, timing=tm,
               T_mean_nm=T_mean, T_min_nm=acc['T_min'], T_max_nm=acc['T_max'],
               ripple_pp_over_mean=(acc['T_max'] - acc['T_min']) / abs(T_mean) if T_mean else None,
               i_peak_a=acc['i_peak'], i_rms_a=[float(x) for x in i_rms], p_cu_w=acc['e_cu'] / t_elec,
               p_in_w=acc['e_in'] / t_elec, p_mech_w=acc['w_mech'] / t_elec,
               energy_closure_rel=abs(closure) / max(abs(acc['e_in']), 1e-15),
               periodic_rel=per, periodic=per < 2e-2, current_limit_misses=acc['misses'],
               current_limit_a=i_lim, limit_miss_fraction=acc['misses'] / max(acc['n'], 1),
               hardware_trips=acc['trips'], out_of_domain=fmap.out_of_domain - ood0,
               domain_excess_max=fmap.max_excess, phases_fired=int(fired.sum()))
    if record:
        out['trace'] = trace
    return out


def converged(fmap, *a, rel=0.01, **kw):
    """the same run at dt and dt / 2: mean torque and copper loss within rel -> (coarse, fine, verdict)"""
    dt = kw.pop('dt', 1e-6)
    r1 = simulate(fmap, *a, dt=dt, **kw)
    r2 = simulate(fmap, *a, dt=dt / 2, **kw)
    d_t = abs(r1['T_mean_nm'] - r2['T_mean_nm']) / max(abs(r2['T_mean_nm']), 1e-15)
    d_p = abs(r1['p_cu_w'] - r2['p_cu_w']) / max(abs(r2['p_cu_w']), 1e-15)
    return r1, r2, dict(dt_s=dt, torque_rel=d_t, p_cu_rel=d_p, converged=d_t < rel and d_p < rel)


def iron_loss_from_waveform(fmap, sim_trace, turns_per_coil, coils_per_phase, tooth_area_m2, tooth_volume_m3,
                            lam_m, rho_ohm_m, stroke, m):
    """classical eddy loss in the teeth from the tooth B(t) waveform: B = psi / (coils N A_tooth),
    p = d^2 / (12 rho) <(dB/dt)^2> W/m^3 (thin-sheet, skin depth >> d). Steel heat, separate from the winding."""
    if not sim_trace or len(sim_trace) < 3:
        return dict(status='missing', note='no recorded trace')
    ts = np.array([x[0] for x in sim_trace])
    th = np.array([x[1] for x in sim_trace])
    cur = np.array([x[2] for x in sim_trace])
    p = 0.0
    bpk = 0.0
    for k in range(m):
        psi = np.array([fmap.psi(a - k * stroke, i) for a, i in zip(th, cur[:, k])])
        b = psi / (coils_per_phase * turns_per_coil * tooth_area_m2)
        dbdt = np.gradient(b, ts)
        p += lam_m ** 2 / (12 * rho_ohm_m) * float(np.mean(dbdt ** 2)) * tooth_volume_m3 * coils_per_phase
        bpk = max(bpk, float(np.max(np.abs(b))))
    return dict(status='derived', eddy_w=p, tooth_b_peak_t=bpk, lamination_m=lam_m,
                basis='classical thin-sheet eddy loss from the simulated tooth B(t); back disc and rotor not included')
