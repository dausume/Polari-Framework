"""
@module motors.custom.dspm_drive_sim

The HYBRID (doubly-salient PM) drive in time (srx-6, Dustin 2026-12-23: "yes" to a step-by-step hybrid drive
simulation, so the hybrid finalists are judged like the pure SRM ones - srm_drive_sim). Every phase on its own full
H-bridge; current in both directions; rotor-angle commutation plus phase-current chopping. Ideal timing (the SRM
sim's controller-timing model is not carried over yet).

Equations (per phase k, rotor at constant mechanical speed omega):
    v_k = R i_k + d psi_k / dt,   psi_k = psi(phi_k, i_k)    (flux linkage state; i from the INVERSE map)
    W'(theta, i_1..i_m) = W'_0(theta) + sum_k integral_0^{i_k} psi(phi_k, i') di'      (co-energy)
    T = d W' / d theta at constant currents = T_cog(theta) + sum_k d/dphi integral_0^{i_k} psi(phi_k, i') di'
psi(phi, 0) is the magnet's flux linkage; T_cog = dW'_0/dtheta the zero-current (cogging) torque, counted ONCE for
the machine. Phases are superposed (no mutual coupling, each phase's map solved alone - as the SRM sim).

Bridge states: +1 (+V), -1 (-V), 0 (freewheel, v = 0: current keeps flowing), OPEN (all four switches off). An open
phase carries no current. Every sample where a phase's magnet back-EMF exceeds the supply is COUNTED (emf_over_bus):
there the bridge can no longer push current against the magnet (and an open phase's diodes would conduct -
uncontrolled generation, not modelled). A run with any such event is past the field-weakening edge: not qualified.

Commutation (reference policy): positive current while the magnet's flux linkage rises with angle (d psi_0 / d phi
> 0: magnet torque motoring for i > 0), negative while it falls; turn-on / turn-off advances (deg mechanical,
+ = earlier) shift both windows. Outside its window a phase is driven to zero current (-V sign(i)), then opened.

Checks in every result: energy closure (E_in = E_cu + W_mech + delta W_field), periodicity (mean torque and copper
loss of the last period against the one before: the chop pattern itself need not repeat), inverse-lookup excursions
outside the solved current range (extrapolated on the last incremental inductance and counted), and when asked
timestep convergence. The map's cogging mean over a pitch is removed (so W'_0 is periodic) and REPORTED.
"""
import math

import numpy as np

VERSION = 'dds-1'
OPEN = 2


class PMFluxMap:
    def __init__(self, phis, currents, psi, t_cog, nr, kind='fem-map', n_phi=241, n_i=241):
        """phis: angles 0 .. < pitch (rad, increasing, one rotor pitch, periodic); currents: increasing, spanning
        negative to positive and including 0; psi[len(phis)][len(currents)] (Wb-turn); t_cog[len(phis)]: the
        machine's zero-current torque (N m) at those angles."""
        from scipy.interpolate import PchipInterpolator, CubicSpline
        self.kind, self.nr = kind, int(nr)
        self.pitch = 2 * math.pi / self.nr
        ph = np.asarray(phis, float)
        cu = np.asarray(currents, float)
        P = np.asarray(psi, float)
        if not (cu[0] < 0.0 < cu[-1]) or 0.0 not in cu:
            raise ValueError('currents must span negative to positive and include 0')
        self.i_min, self.i_max = float(cu[0]), float(cu[-1])
        self.ig = np.linspace(self.i_min, self.i_max, n_i)
        self.i0 = int(np.argmin(np.abs(self.ig)))
        self.ig[self.i0] = 0.0
        self.pg = np.linspace(0.0, self.pitch, n_phi)
        Pi = np.array([PchipInterpolator(cu, row)(self.ig) for row in P])          # [phis][ig], monotone in i
        php = np.concatenate([ph, [ph[0] + self.pitch]])
        Pp = np.concatenate([Pi, Pi[:1]], axis=0)
        self.psi_g = CubicSpline(php, Pp, axis=0, bc_type='periodic')(self.pg)       # [pg][ig]
        # co-energy from i = 0: W'_i(phi, i) = integral_0^i psi di' (signed)
        cum = np.concatenate([np.zeros((n_phi, 1)), np.cumsum(
            0.5 * (self.psi_g[:, 1:] + self.psi_g[:, :-1]) * np.diff(self.ig)[None, :], axis=1)], axis=1)
        self.w_g = cum - cum[:, [self.i0]]
        self.t_g = np.gradient(self.w_g, self.pg, axis=0, edge_order=2)              # [pg][ig]
        tc = np.asarray(t_cog, float)
        self.cogging_mean_removed_nm = float(np.mean(tc))
        tcp = np.concatenate([tc, tc[:1]]) - self.cogging_mean_removed_nm
        cs = CubicSpline(php, tcp, bc_type='periodic')
        self.tcog_g = cs(self.pg)
        self.w0_g = cs.antiderivative()(self.pg) - cs.antiderivative()(0.0)          # periodic: mean removed
        self.dphi = self.pg[1] - self.pg[0]
        self.dpsi0_g = np.gradient(self.psi_g[:, self.i0], self.pg, edge_order=2)     # back-EMF per rad/s
        self.out_of_domain = 0
        self.max_excess = 0.0
        self.solved = dict(phis_deg=[round(math.degrees(p), 3) for p in ph], currents_a=[float(c) for c in cu])

    def _w(self, phi):
        a = phi % self.pitch
        x = a / self.dphi
        j = min(int(x), len(self.pg) - 2)
        return j, x - j

    def _row(self, grid, phi):
        j, w = self._w(phi)
        return grid[j] * (1 - w) + grid[j + 1] * w

    def _val(self, arr, phi):
        j, w = self._w(phi)
        return float(arr[j] * (1 - w) + arr[j + 1] * w)

    def psi(self, phi, i):
        return float(np.interp(i, self.ig, self._row(self.psi_g, phi)))

    def psi0(self, phi):
        return self._val(self.psi_g[:, self.i0], phi)

    def emf_per_rad_s(self, phi):
        return self._val(self.dpsi0_g, phi)

    def current(self, phi, psi):
        row = self._row(self.psi_g, phi)
        if row[0] <= psi <= row[-1]:
            return float(np.interp(psi, row, self.ig))
        if psi > row[-1]:
            l_inc = (row[-1] - row[-2]) / (self.ig[-1] - self.ig[-2])
            i = self.i_max + (psi - row[-1]) / max(l_inc, 1e-12)
            ex = i / self.i_max - 1.0
        else:
            l_inc = (row[1] - row[0]) / (self.ig[1] - self.ig[0])
            i = self.i_min + (psi - row[0]) / max(l_inc, 1e-12)
            ex = i / self.i_min - 1.0
        self.out_of_domain += 1
        self.max_excess = max(self.max_excess, ex)
        return float(i)

    def torque_phase(self, phi, i):
        """one phase's share at constant current (no cogging): d/dphi integral_0^i psi di'"""
        row = self._row(self.t_g, phi)
        if i > self.i_max:
            return float(row[-1] * i / self.i_max)
        if i < self.i_min:
            return float(row[0] * i / self.i_min)
        return float(np.interp(i, self.ig, row))

    def cogging(self, theta):
        return self._val(self.tcog_g, theta)

    def coenergy_phase(self, phi, i):
        return float(np.interp(min(max(i, self.i_min), self.i_max), self.ig, self._row(self.w_g, phi)))

    def coenergy0(self, theta):
        return self._val(self.w0_g, theta)

    def windows(self):
        """the reference commutation windows from the magnet flux: (rise_start, rise_end) in rad over one pitch,
        i > 0 while d psi_0 / d phi > 0"""
        d = self.dpsi0_g[:-1]
        n = len(d)
        up = [j for j in range(n) if d[j - 1] <= 0 < d[j]]
        dn = [j for j in range(n) if d[j - 1] > 0 >= d[j]]
        if not up or not dn:
            return None
        return float(self.pg[up[0]]), float(self.pg[dn[0]])


def _in(phi, a, b, pitch):
    """phi inside [a, b) on the circle of one pitch"""
    x, a_, b_ = phi % pitch, a % pitch, b % pitch
    return a_ <= x < b_ if a_ <= b_ else (x >= a_ or x < b_)


def simulate(fmap, R, V, rpm, m, on_adv_deg, off_adv_deg, i_ref, dt=1e-6, periods=6, i_limit=None, band=0.05,
             record=False):
    """all m phases at constant speed (phase k's map at theta - k stroke). on_adv / off_adv: degrees mechanical
    by which turn-on / turn-off move EARLIER than the magnet-flux zero crossings (both windows). Reports the
    LAST electrical period (one rotor pitch)."""
    omega = 2 * math.pi * rpm / 60.0
    stroke = 2 * math.pi / (m * fmap.nr)
    t_elec = fmap.pitch / omega
    n_steps = int(round(periods * t_elec / dt))
    ws = fmap.windows()
    if ws is None:
        return dict(ok=False, error='the magnet flux linkage does not rise and fall over the pitch: no windows')
    rise, fall = ws
    a_on, a_off = math.radians(on_adv_deg), math.radians(off_adv_deg)
    win_p = (rise - a_on, fall - a_off)
    win_n = (fall - a_on, rise + fmap.pitch - a_off)
    i_lim = i_limit if i_limit is not None else 1.25 * i_ref
    psi = np.array([fmap.psi0(-k * stroke) for k in range(m)])
    cur = np.zeros(m)
    state = np.full(m, OPEN)
    periods = max(int(periods), 2)
    t0 = (periods - 1) * t_elec
    tp = (periods - 2) * t_elec
    prev = dict(T_sum=0.0, n=0, e_cu=0.0)
    acc = dict(e_in=0.0, e_cu=0.0, w_mech=0.0, n=0, T_sum=0.0, T_min=1e9, T_max=-1e9, i2=np.zeros(m), misses=0,
               i_peak=0.0, emf=0)
    ood0 = fmap.out_of_domain
    trace = [] if record else None

    def wfield(theta):
        return (sum(psi[k] * cur[k] - fmap.coenergy_phase(theta - k * stroke, cur[k]) for k in range(m))
                - fmap.coenergy0(theta))

    wf0 = None
    for n in range(n_steps):
        t = n * dt
        theta = omega * t
        if wf0 is None and t >= t0:
            wf0 = wfield(theta)
        # ---- controller: window sign, then chop the magnitude ----
        for k in range(m):
            phi = theta - k * stroke
            s = 1 if _in(phi, *win_p, fmap.pitch) else (-1 if _in(phi, *win_n, fmap.pitch) else 0)
            i = cur[k]
            if s != 0 and i * s >= 0:
                mag = abs(i)
                if mag < i_ref * (1 - band):
                    state[k] = s
                elif mag > i_ref * (1 + band):
                    state[k] = 0
                elif state[k] not in (0, s):
                    state[k] = s
            elif abs(i) > 0.0:                       # wrong sign or outside the window: force it to zero
                state[k] = -1 if i > 0 else 1
            else:
                state[k] = OPEN
        # ---- the plant: Heun on psi; an open phase has i = 0 and psi = psi_0 ----
        th1 = theta + omega * dt
        T_n = fmap.cogging(theta)
        T_1 = fmap.cogging(th1)
        p_in = p_cu = 0.0
        for k in range(m):
            phi0, phi1 = theta - k * stroke, th1 - k * stroke
            i0 = cur[k]
            if t >= t0 and abs(fmap.emf_per_rad_s(phi1) * omega) > V:
                acc['emf'] += 1
            if state[k] == OPEN:
                psi[k], cur[k] = fmap.psi0(phi1), 0.0
                continue
            v = V * state[k]
            k1 = v - R * i0
            ps = psi[k] + k1 * dt
            i_s = fmap.current(phi1, ps)
            k2 = v - R * i_s
            pn = psi[k] + 0.5 * (k1 + k2) * dt
            i1 = fmap.current(phi1, pn)
            if state[k] in (-1, 1) and i0 * i1 < 0 and i0 * state[k] < 0:
                # a forced decay crossed zero within the step: stop at zero (the bridge opens, the diodes block)
                i1, pn = 0.0, fmap.psi0(phi1)
                state[k] = OPEN
            T_n += fmap.torque_phase(phi0, i0)
            T_1 += fmap.torque_phase(phi1, i1)
            p_in += v * 0.5 * (i0 + i1)
            p_cu += R * 0.5 * (i0 * i0 + i1 * i1)
            psi[k], cur[k] = pn, i1
        if tp <= t < t0:
            prev['T_sum'] += T_1
            prev['n'] += 1
            prev['e_cu'] += p_cu * dt
        if t >= t0:
            acc['e_in'] += p_in * dt
            acc['e_cu'] += p_cu * dt
            acc['w_mech'] += 0.5 * (T_n + T_1) * omega * dt
            acc['T_sum'] += T_1
            acc['n'] += 1
            acc['T_min'] = min(acc['T_min'], T_1)
            acc['T_max'] = max(acc['T_max'], T_1)
            acc['i2'] += cur * cur
            pk = float(np.max(np.abs(cur)))
            acc['i_peak'] = max(acc['i_peak'], pk)
            if pk > i_lim:
                acc['misses'] += 1
            if record and n % 10 == 0:
                trace.append((t, theta, cur.copy(), T_1, state.copy()))
    theta_end = omega * n_steps * dt
    closure = acc['e_in'] - acc['e_cu'] - acc['w_mech'] - (wfield(theta_end) - wf0)
    T_mean = acc['T_sum'] / max(acc['n'], 1)
    T_prev = prev['T_sum'] / max(prev['n'], 1)
    per = max(abs(T_mean - T_prev) / max(abs(T_mean), 1e-15),
              abs(acc['e_cu'] - prev['e_cu']) / max(acc['e_cu'], 1e-15))
    out = dict(ok=True, version=VERSION, map_kind=fmap.kind, rpm=rpm, on_advance_deg=on_adv_deg,
               off_advance_deg=off_adv_deg, windows_deg=dict(positive=[round(math.degrees(x), 3) for x in win_p],
                                                            negative=[round(math.degrees(x), 3) for x in win_n]),
               i_ref_a=i_ref, dt_s=dt, t_elec_s=t_elec, T_mean_nm=T_mean, T_min_nm=acc['T_min'],
               T_max_nm=acc['T_max'],
               ripple_pp_over_mean=(acc['T_max'] - acc['T_min']) / abs(T_mean) if T_mean else None,
               i_peak_a=acc['i_peak'], i_rms_a=[float(x) for x in np.sqrt(acc['i2'] / max(acc['n'], 1))],
               p_cu_w=acc['e_cu'] / t_elec, p_in_w=acc['e_in'] / t_elec, p_mech_w=acc['w_mech'] / t_elec,
               energy_closure_rel=abs(closure) / max(abs(acc['e_in']), abs(acc['w_mech']), 1e-15),
               periodic_rel=per, periodic=per < 2e-2, current_limit_misses=acc['misses'], current_limit_a=i_lim,
               emf_over_bus=acc['emf'], out_of_domain=fmap.out_of_domain - ood0, domain_excess_max=fmap.max_excess,
               cogging_mean_removed_nm=fmap.cogging_mean_removed_nm)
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
