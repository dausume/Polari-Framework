"""
@module materialsScience.engines.solenoid_actuator

mpe-9 (MULTIPHYSICS_ENGINE_PLAN.md, weave points W4 force table -> motion, W5 current waveform, W7 coil heating):
the solenoid linear actuator as one lumped transient, driven by an inductance table L(x) from the axisymmetric field
solve (engines/lookup_tables.solenoid_inductance_table). The field solve is NOT repeated in time; the table carries it.

State y = [lam, x, v, T]: flux linkage (Wb-turn), plunger position (m, +z = into the coil), speed, coil temperature.
Equations (derived; linear magnetics, so lam = L(x) I and the co-energy is 1/2 L I^2):
    circuit      d lam / dt = V(t) - R(T) I,   I = lam / L(x)           (voltage drive; back-EMF I dL/dx v is inside)
                 current drive: I = I(t) imposed, lam follows L(x) I     (an ideal current source; used for checks)
    force        F_mag = 1/2 I^2 dL/dx                                  (virtual work at constant current)
    motion       m dv/dt = F_mag - k (x - x_free) - F_preload - F_ext,  dx/dt = v,  between the stops x_min..x_max
    coil heat    C_th dT/dt = I^2 R(T) - (T - T_amb) / R_th,   R(T) = R_ref (1 + alpha (T - T_ref))
Energy (closes to the solver tolerance, reported as balanceError):
    integral V I dt = integral I^2 R dt + [1/2 L I^2] + [1/2 m v^2] + [1/2 k (x - x_free)^2 + F_preload x + F_ext x]
                      + impact losses
L(x) is a monotone cubic (PCHIP) through the table's L values and dL/dx is ITS derivative, so force and inductance
are consistent and the energy closes exactly (central-difference force columns of the table are not used here).

Stops are hard and perfectly inelastic: on reaching x_max (seated) or x_min (released) the speed is set to zero and
the kinetic energy at impact is reported (impactJ, impactSpeed — the input for the stop-stress check, W9). The plunger
stays at a stop while the net force pushes it into the stop.

Two time scales: the electrical (L/R, ms) and mechanical (ms) transients and the thermal one (C_th R_th, s to min)
are integrated together with a stiff solver (scipy solve_ivp, Radau), split at every drive switch and stop event.

Validity (carried in the result): linear magnetic material (no saturation) inherited from the table; lumped coil
temperature (one node); no eddy currents in the core (a solid or laminated core delays the flux; see
lamination_eddy_loss for the classical sheet estimate); x must stay inside the table (refused otherwise).
"""
import math

import numpy as np

STATE_FIELDS = ('t_s', 'q', 'q_dot', 'q_ddot', 'drive', 'current_A', 'voltage_V', 'flux_linkage_Wb', 'inductance_H',
                'force_N', 'coil_T_K', 'coil_R_ohm', 'power_W', 'at_limit', 'case_T_K', 'hot_spot_T_K',
                'magnetizing_current_A', 'eddy_current_A', 'eddy_power_W')


def coil_from_winding(turns, r_inner, r_outer, wire_d, resistivity=1.724e-8, alpha=0.00393, t_ref=293.15,
                      wire_d_tol=0.0):
    """Coil resistance from its winding (derived): mean turn length 2 pi r_mean, wire area pi d^2 / 4,
    R = rho N 2 pi r_mean / (pi d^2 / 4). Copper defaults: rho 1.724e-8 ohm m at 20 C (IEC 60028 annealed copper
    standard, 1/58 ohm mm^2/m), alpha 0.00393 / K (the same standard's 20 C coefficient).
    wire_d_tol (m, +/-) gives the resistance corners: a thinner wire is the high-R corner.
    -> {'R_ohm', 'R_corners': {'thin': R(d - tol), 'nominal', 'thick': R(d + tol)}, 'wire_length_m', 'alpha', 't_ref'}"""
    if not (turns > 0 and 0 <= r_inner < r_outer and wire_d > 0 and wire_d > wire_d_tol >= 0):
        raise ValueError('need turns > 0, 0 <= r_inner < r_outer, wire_d > wire_d_tol >= 0')
    length = turns * 2 * math.pi * 0.5 * (r_inner + r_outer)

    def r_of(d):
        return resistivity * length / (math.pi * d * d / 4)
    return {'R_ohm': r_of(wire_d), 'R_corners': {'thin': r_of(wire_d - wire_d_tol), 'nominal': r_of(wire_d),
                                                 'thick': r_of(wire_d + wire_d_tol)},
            'wire_length_m': length, 'alpha': alpha, 't_ref': t_ref}


def lamination_eddy_loss(thickness_m, resistivity_ohm_m, b_peak_t, frequency_hz):
    """Classical eddy loss per unit volume of a thin sheet in a sinusoidal field along it (derived from the sheet's
    induced current, skin depth >> thickness): p = (pi d f B)^2 / (6 rho) W/m^3. Refuses without a resistivity (no
    default: electrical-steel:note:3 — the rows hold none yet). It scales as d^2 f^2 / rho, so at equal thickness mild
    steel (rho about a third of silicon steel's) loses about three times as much."""
    if not resistivity_ohm_m or resistivity_ohm_m <= 0:
        raise ValueError('lamination_eddy_loss needs a cited resistivity (none is defaulted)')
    return (math.pi * thickness_m * frequency_hz * b_peak_t) ** 2 / (6.0 * resistivity_ohm_m)


def _drive(drive):
    kind = drive.get('kind', 'voltage')
    if kind not in ('voltage', 'current'):
        raise ValueError("drive.kind must be 'voltage' or 'current'")
    level = float(drive.get('value', 0.0))
    on_s = drive.get('on_s')
    period = drive.get('period_s')
    delay = float(drive.get('delay_s', 0.0))

    def value(t):
        if t < delay:
            return 0.0
        if on_s is None:
            return level
        tt = (t - delay) % float(period) if period else (t - delay)
        return level if tt < float(on_s) else 0.0

    def switches(t_end):
        out = [delay] if delay > 0 else []
        if on_s is None:
            return out
        if not period:
            return out + [delay + float(on_s)]
        k = 0
        while delay + k * float(period) < t_end:
            out += [delay + k * float(period), delay + k * float(period) + float(on_s)]
            k += 1
        return out
    return kind, value, switches


class _LinearMagnetics:
    """lambda = L(x) I; PCHIP L(x), force = 1/2 I^2 dL/dx from the same curve (module docstring)."""
    kind = 'linear'

    def __init__(self, table):
        from scipy.interpolate import PchipInterpolator
        self.xs = np.asarray(table['positions_m'], float)
        ls = np.asarray(table['inductance_H'], float)
        if len(self.xs) < 2 or np.any(np.diff(self.xs) <= 0) or np.any(ls <= 0):
            raise ValueError('table needs increasing positions_m and positive inductance_H')
        self.L = PchipInterpolator(self.xs, ls)
        self.dL = self.L.derivative()
        self.warnings = []

    def flux(self, i, x):
        return float(self.L(x)) * i

    def current(self, lam, x, clamp=False):
        return lam / float(self.L(x))

    def force(self, i, x):
        return 0.5 * i * i * float(self.dL(x))

    def energy(self, i, x):
        return 0.5 * float(self.L(x)) * i * i

    def inductance(self, i, x):
        return float(self.L(x))


def _pchip_eval(xs, y, x):
    """PCHIP (scipy's Fritsch-Butland slopes and end rule) through (xs, y) at x -> (value, d value / dx). Written out
    so it also runs on COMPLEX y: the branch tests use the real parts, the arithmetic carries the imaginary part, so a
    complex step through the data gives the exact derivative of the interpolant with respect to its data."""
    n = len(xs)
    h = np.diff(xs)
    dl = np.diff(y) / h
    d = np.zeros(n, dtype=complex if np.iscomplexobj(y) else float)
    for k in range(1, n - 1):
        a, b = dl[k - 1], dl[k]
        if a.real * b.real > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            d[k] = (w1 + w2) / (w1 / a + w2 / b)

    def edge(h0, h1, m0, m1):
        dd = ((2 * h0 + h1) * m0 - h0 * m1) / (h0 + h1)
        if np.sign(dd.real) != np.sign(m0.real):
            return 0.0 * dd
        if np.sign(m0.real) != np.sign(m1.real) and abs(dd.real) > abs(3 * m0.real):
            return 3.0 * m0
        return dd
    d[0] = edge(h[0], h[1], dl[0], dl[1])
    d[-1] = edge(h[-1], h[-2], dl[-1], dl[-2])
    k = int(min(max(np.searchsorted(xs, x, side='right') - 1, 0), n - 2))
    t = (x - xs[k]) / h[k]
    h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
    g00, g10, g01, g11 = 6 * t ** 2 - 6 * t, 3 * t ** 2 - 4 * t + 1, -6 * t ** 2 + 6 * t, 3 * t ** 2 - 2 * t
    val = h00 * y[k] + h10 * h[k] * d[k] + h01 * y[k + 1] + h11 * h[k] * d[k + 1]
    der = (g00 * y[k] + g10 * h[k] * d[k] + g01 * y[k + 1] + g11 * h[k] * d[k + 1]) / h[k]
    return val, der


def _hermite_eval(xs, y, d, x):
    """Cubic Hermite through (xs, y) with slopes d at x -> (value, d value / dx). Linear in (y, d)."""
    n = len(xs)
    k = int(min(max(np.searchsorted(xs, x, side='right') - 1, 0), n - 2))
    h = xs[k + 1] - xs[k]
    t = (x - xs[k]) / h
    h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
    g00, g10, g01, g11 = 6 * t ** 2 - 6 * t, 3 * t ** 2 - 4 * t + 1, -6 * t ** 2 + 6 * t, 3 * t ** 2 - 2 * t
    val = h00 * y[k] + h10 * h * d[k] + h01 * y[k + 1] + h11 * h * d[k + 1]
    der = (g00 * y[k] + g10 * h * d[k] + g01 * y[k + 1] + g11 * h * d[k + 1]) / h
    return val, der


class _SaturatingMagnetics:
    """lambda(x, I) from a saturating table (lookup_tables.saturating_flux_table). ONE co-energy function W'(x, I)
    through the nodal co-energies W'_j(I) = integral_0^I lambda_j dI' (lambda_j(I) a PCHIP in I, integrated exactly):
      with force_N in the table (Maxwell-shell force per solve): cubic HERMITE in x with the solved forces F_j(I) as
          the x-slopes (F_j(I) a PCHIP in I). Hermite is linear in (W'_j, F_j), so
              lambda = dW'/dI = Hermite(lambda_j(I), dF_j/dI),   F = dW'/dx = the Hermite's x-derivative,
          and at every node the force is the solved force (no secant slopes, no one-sided end);
      without force_N: PCHIP in x through W'_j(I) (shape-preserving; slopes from neighbouring nodes) and lambda by a
          complex step through the PCHIP formula.
    Either way flux and force come from one function and the energy balance closes (W = lambda I - W'). lambda is
    odd in I (no hysteresis), W' even. Currents above the table's last current are REFUSED (no extrapolation)."""
    kind = 'saturating'
    _STEP = 1e-30

    def __init__(self, table):
        from scipy.interpolate import PchipInterpolator
        self.xs = np.asarray(table['positions_m'], float)
        self.ig = np.asarray(table['currents_A'], float)
        lam = np.asarray(table['flux_linkage_Wb'], float)            # [x][I]
        if len(self.xs) < 3 or np.any(np.diff(self.xs) <= 0) or self.ig[0] != 0 or np.any(np.diff(self.ig) <= 0):
            raise ValueError('saturating table needs increasing positions_m and currents_A starting at 0')
        if lam.shape != (len(self.xs), len(self.ig)) or np.any(lam[:, 0] != 0) or np.any(np.diff(lam, axis=1) <= 0):
            raise ValueError('flux_linkage_Wb must be [x][I], zero at I = 0 and increasing in I')
        self.i_max = float(self.ig[-1])
        self.P = PchipInterpolator(self.ig, lam.T, axis=0)           # each column x_j: lambda_j(I), monotone
        self.dP = self.P.derivative()
        self.W = self.P.antiderivative()
        self.warnings = []
        self.hermite = table.get('force_N') is not None
        if self.hermite:
            fo = np.asarray(table['force_N'], float)
            if fo.shape != lam.shape or np.any(fo[:, 0] != 0) or not np.all(np.isfinite(fo)):
                raise ValueError('force_N must be [x][I] like flux_linkage_Wb, zero at I = 0')
            # F_j is even in I and ~ I^2 near 0, so it is interpolated in u = I^2 (PCHIP, no overshoot between solved
            # currents): F = G(I^2), dF/dI = 2 I G'(I^2) -> exactly 0 at I = 0, so lambda(x, 0) = 0 between nodes too
            self._G = PchipInterpolator(self.ig ** 2, fo.T, axis=0)
            self._dG = self._G.derivative()
            self.method = 'hermite-maxwell'
            # lambda must stay increasing in I between position nodes too (the transient inverts it): checked on
            # interval midpoints and quarter points over a fine current grid; refused, not smoothed, if it is not
            fine = np.linspace(0.0, self.i_max, 401)
            for k in range(len(self.xs) - 1):
                for q in (0.25, 0.5, 0.75):
                    xq = self.xs[k] + q * (self.xs[k + 1] - self.xs[k])
                    lq = np.array([self._lam_at(a, xq) for a in fine])
                    if np.any(np.diff(lq) <= 0):
                        raise ValueError('the co-energy interpolation gives a flux linkage that is not increasing '
                                         'in current at x = %.4g m: add positions there' % xq)
        else:
            self.method = 'pchip-secant'
            wtop = self.W(self.i_max)
            if np.any(np.diff(wtop) < 0):
                self.warnings.append('the co-energy falls with x somewhere in the table at full current: the force '
                                     'changes sign there (physical for some geometries; check the positions)')

    def F(self, a):
        return self._G(a * a)

    def dF(self, a):
        return 2.0 * a * self._dG(a * a)

    def _lam_at(self, a, x):
        if self.hermite:
            val, _ = _hermite_eval(self.xs, self.P(a), self.dF(a), x)
            return float(val)
        val, _ = _pchip_eval(self.xs, self.W(a) + 1j * self._STEP * self.P(a), x)
        return val.imag / self._STEP

    def _co(self, a, x):
        if self.hermite:
            return _hermite_eval(self.xs, self.W(a), self.F(a), x)
        return _pchip_eval(self.xs, self.W(a), x)

    def _abs_i(self, i):
        a = abs(i)
        if a > self.i_max * (1 + 1e-9):
            raise ValueError('current %.4g A is above the saturating table (%.4g A): no extrapolation of a field '
                             'solve; extend currents_A' % (a, self.i_max))
        return min(a, self.i_max)

    def flux(self, i, x):
        return math.copysign(self._lam_at(self._abs_i(i), x), i) if i else 0.0

    def force(self, i, x):
        _, der = self._co(self._abs_i(i), x)
        return float(der)

    def current(self, lam, x, clamp=False):
        """I from lambda at x. clamp=True (the integrator's trial states only): a flux above the table returns the
        table's top current instead of refusing; accepted states are always evaluated strictly, so a run whose real
        state leaves the table is still refused."""
        from scipy.optimize import brentq
        if lam == 0:
            return 0.0
        target = abs(lam)
        top = self._lam_at(self.i_max, x)
        if target > top * (1 + 1e-12) and clamp:
            return math.copysign(self.i_max, lam)
        if target > top * (1 + 1e-12):
            raise ValueError('flux linkage %.4g Wb at x = %.4g m needs a current above the saturating table (%.4g A)'
                             % (target, x, self.i_max))
        if target >= top:
            return math.copysign(self.i_max, lam)
        # near lambda = 0 the inverse must be RELATIVELY accurate: an absolute tolerance made i(lambda) noisy for the
        # decaying flux after release and stalled Radau (seen with eddy branches); below 1e-9 of the top flux the
        # table is linear in I to the integrator's precision, so lambda / L_inc(x, 0)
        l_inc = self.inductance(0.0, x)
        if target < 1e-9 * top:
            return math.copysign(target / l_inc, lam)
        guess = target / l_inc
        a = brentq(lambda ii: self._lam_at(ii, x) - target, 0.0, self.i_max,
                   xtol=max(1e-14 * guess, 1e-300), rtol=1e-13)
        return math.copysign(a, lam)

    def energy(self, i, x):
        a = self._abs_i(i)
        w, _ = self._co(a, x)
        return a * self._lam_at(a, x) - float(w)

    def inductance(self, i, x):
        """Secant lambda / I (the incremental dlambda/dI at I = 0)."""
        if abs(i) < 1e-12:
            if self.hermite:
                return float(_hermite_eval(self.xs, self.dP(0.0), 2.0 * self._dG(0.0), x)[0])
            val, _ = _pchip_eval(self.xs, self.W(0.0) + 1j * self._STEP * self.dP(0.0), x)
            return val.imag / self._STEP
        return self.flux(i, x) / i


def magnetics_of(table):
    """The magnetic model a table describes: saturating (flux_linkage_Wb [x][I]) or linear (inductance_H)."""
    if table.get('magnetics') == 'saturating' or 'flux_linkage_Wb' in table:
        return _SaturatingMagnetics(table)
    return _LinearMagnetics(table)


def simulate_actuator(table, coil, plunger, drive, t_end, thermal=None, record_dt=None, rtol=1e-9, atol=None,
                      eddy=None):
    """Integrate the actuator (module docstring).

    table    {'positions_m': [...], 'inductance_H': [...]} (lookup_tables output, or any increasing x with L), or a
             saturating table {'positions_m', 'currents_A', 'flux_linkage_Wb' [x][I]} (saturating_flux_table)
    coil     {'R_ohm', 'alpha' (default 0), 't_ref' (default T_amb)}  — coil_from_winding output fits
    plunger  {'mass_kg', 'x0_m', 'x_min_m', 'x_max_m', 'spring_N_m' (0), 'x_free_m' (x_min), 'preload_N' (0),
              'external_N' (0, constant, opposing +x), 'fixed' (False: hold x at x0, a blocked-plunger test)}
    drive    {'kind': 'voltage' | 'current', 'value', 'on_s'?, 'period_s'?, 'delay_s'?}
    eddy     None, or an eddy network (engines/eddy_lumped.eddy_network_table: 'positions_m', 'tau_s', 'g_S' [x][k])
             covering the stops: branch currents i_k from the coil EMF e (branch flux psi_k: d psi_k/dt = e -
             psi_k / tau_k, i_k = g_k(x) psi_k / tau_k, i.e. di_k/dt = (g_k e - i_k) / tau_k at fixed x), coil
             current I = i_m + sum i_k with the magnetic table at the magnetizing current i_m; voltage drive only
    thermal  {'R_th_K_W', 'C_th_J_K', 'T_amb_K'}  one node (coil_T_K), or
             {'network': winding_thermal.WindingThermal, 'T_amb_K'}  two nodes (coil_T_K = winding mean, case_T_K,
             hot_spot_T_K; derived from the geometry), or None = isothermal at t_ref
    -> {'ok', 'series': [state rows in STATE_FIELDS], 'summary', 'events', 'warnings', 'validity', 'method'}"""
    from scipy.integrate import solve_ivp
    try:
        mag = magnetics_of(table)
    except (KeyError, TypeError, ValueError) as e:
        return {'ok': False, 'error': str(e)}
    xs = mag.xs
    m = float(plunger.get('mass_kg', 0.0))
    x_lo, x_hi = float(plunger['x_min_m']), float(plunger['x_max_m'])
    if not (xs[0] - 1e-12 <= x_lo < x_hi <= xs[-1] + 1e-12):
        return {'ok': False, 'error': 'stops [%g, %g] m must lie inside the table [%g, %g] m (no extrapolation of a '
                                      'field solve)' % (x_lo, x_hi, xs[0], xs[-1])}
    fixed = bool(plunger.get('fixed'))
    if m <= 0 and not fixed:
        return {'ok': False, 'error': 'plunger.mass_kg must be > 0'}
    x0 = float(plunger.get('x0_m', x_lo))
    if not (x_lo <= x0 <= x_hi):
        return {'ok': False, 'error': 'x0_m must lie between the stops'}
    k = float(plunger.get('spring_N_m', 0.0))
    x_free = float(plunger.get('x_free_m', x_lo))
    f_pre = float(plunger.get('preload_N', 0.0))
    f_ext = float(plunger.get('external_N', 0.0))
    th = thermal or {}
    t_amb = float(th.get('T_amb_K', coil.get('t_ref', 293.15)))
    r_ref, alpha = float(coil['R_ohm']), float(coil.get('alpha', 0.0))
    t_ref = float(coil.get('t_ref', t_amb))
    r_th, c_th = th.get('R_th_K_W'), th.get('C_th_J_K')
    net = th.get('network')
    if thermal and net is None and not (r_th and c_th and r_th > 0 and c_th > 0):
        return {'ok': False, 'error': 'thermal needs R_th_K_W > 0 and C_th_J_K > 0, or a network'}
    try:
        kind, value, switches = _drive(drive)
    except (TypeError, ValueError) as e:
        return {'ok': False, 'error': str(e)}
    n_b, taus, g_of = 0, [], None
    if eddy:
        if kind != 'voltage':
            return {'ok': False, 'error': 'the eddy network needs a voltage drive (with a current source the EMF is '
                                          'not a state)'}
        from scipy.interpolate import PchipInterpolator
        ex = np.asarray(eddy['positions_m'], float)
        if not (ex[0] - 1e-12 <= x_lo and x_hi <= ex[-1] + 1e-12) or len(ex) < 2:
            return {'ok': False, 'error': 'the eddy network positions must cover the stops'}
        taus = [float(tk) for tk in eddy['tau_s']]
        gs = np.asarray(eddy['g_S'], float)
        if gs.shape != (len(ex), len(taus)) or np.any(gs < 0) or min(taus) <= 0:
            return {'ok': False, 'error': 'eddy g_S must be [x][k] >= 0 with tau_s > 0 (a passive network)'}
        n_b = len(taus)
        g_interp = PchipInterpolator(ex, gs, axis=0)       # shape-preserving: stays >= 0 between the nodes

        def g_of(xx):
            # the integrator's trial states may step a hair past a stop: the cubic's own continuation there (smooth,
            # unlike a clamp, whose kink stalled Radau at the seat), floored at 0; accepted states lie inside
            return np.maximum(g_interp(xx), 0.0)
    tau_arr = np.asarray(taus, float)

    def res(temp):
        r = r_ref * (1.0 + alpha * (temp - t_ref))
        if r <= 0:
            raise ValueError('R(T) <= 0: the linear resistance law is out of its range')
        return r

    def current(t, y, clamp=False):
        return value(t) if kind == 'current' else mag.current(y[0], y[1], clamp=clamp)

    def force(i, x):
        return mag.force(i, x)

    def mech(x, i):
        return force(i, x) - k * (x - x_free) - f_pre - f_ext

    def rhs_full(t, y, mode):
        """State [lam, x, v, T, E_in, E_R, T_case, E_eddy_in, E_eddy_loss, psi_1..psi_n]. i (magnetizing current)
        sets flux and force; the coil current is I = i + sum i_k. Each eddy branch is carried by its flux
        psi_k = L_k i_k: d psi_k/dt = e - R_k i_k = e - psi_k / tau_k (no x in it), i_k = psi_k g_k(x) / tau_k,
        loss R_k i_k^2 = psi_k^2 g_k / tau_k^2 — all smooth where a fitted g_k(x) reaches 0 (the branch current form
        divided by g there and stalled the integrator at the seat)."""
        lam, x, v, temp = y[:4]
        i = current(t, y, clamp=True)            # trial states may probe past the table; accepted ones are strict
        r = res(temp)
        psi = y[9:9 + n_b]
        if n_b:
            g = g_of(x)
            ib = psi * g / tau_arr
        i_coil = i + float(ib.sum()) if n_b else i
        if kind == 'current':
            dlam = 0.0                      # lam is recomputed from lambda(x, I); not integrated
            emf = 0.0
        else:
            emf = value(t) - r * i_coil
            dlam = emf
        if mode == 'free':
            dx, dv = v, mech(x, i) / m
        else:
            dx = dv = 0.0
        if n_b:
            dib = emf - psi / tau_arr
            p_eddy = float(np.sum(psi * psi * g / (tau_arr * tau_arr)))
            e_eddy_in = emf * float(ib.sum())
        else:
            dib, p_eddy, e_eddy_in = [], 0.0, 0.0
        if net is not None:
            dtemp, dcase = net.derivatives(temp, y[6], i_coil * i_coil * r, t_amb, p_c=p_eddy)
        else:
            dtemp = (i_coil * i_coil * r - (temp - t_amb) / r_th) / c_th if thermal else 0.0
            dcase = 0.0
        v_in = value(t) if kind == 'voltage' else (r * i_coil)     # current source: report the resistive voltage
        return [dlam, dx, dv, dtemp, v_in * i_coil if kind == 'voltage' else 0.0, i_coil * i_coil * r, dcase,
                e_eddy_in, p_eddy] + list(dib)

    record_dt = record_dt or t_end / 2000.0
    breaks = sorted({b for b in switches(t_end) if 0 < b < t_end} | {t_end})
    i0 = value(0.0) if kind == 'current' else 0.0
    try:
        y = np.array([mag.flux(i0, x0), x0, 0.0, t_amb if thermal else t_ref, 0.0, 0.0, t_amb, 0.0, 0.0] +
                     [0.0] * n_b)
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    if fixed:
        mode = 'fixed'
    elif x0 >= x_hi and mech(x0, i0) >= 0:
        mode = 'hi'
    elif x0 <= x_lo and mech(x0, i0) <= 0:
        mode = 'lo'
    else:
        mode = 'free'
    t = 0.0
    rows, events, impacts = [], [], []
    atol = atol or [1e-12, 1e-12, 1e-10, 1e-9, 1e-12, 1e-12, 1e-9, 1e-12, 1e-12] + [1e-13] * n_b
    # Jacobian sparsity: the bookkeeping integrals (E_in, E_R, E_eddy_in, E_eddy_loss) feed nothing back. Leaving
    # those columns out of the numerical Jacobian matters: the
    # finite-difference factor of an all-zero column grows until it overflows and Radau stalls (seen at the seat).
    from scipy.sparse import lil_matrix
    n_y = 9 + n_b
    sparsity = lil_matrix((n_y, n_y))
    live = [0, 1, 2, 3, 6] + [9 + kk for kk in range(n_b)]
    for col in live:
        sparsity[:, col] = 1
    sparsity = sparsity.tocsc()

    def ev_hi(tt, yy, *_):
        return yy[1] - x_hi
    ev_hi.terminal, ev_hi.direction = True, 1

    def ev_lo(tt, yy, *_):
        return yy[1] - x_lo
    ev_lo.terminal, ev_lo.direction = True, -1

    def ev_leave_hi(tt, yy, *_):              # seated at x_hi: leaves when the net force pulls back (< 0)
        return mech(yy[1], current(tt, yy[:4], clamp=True))
    ev_leave_hi.terminal, ev_leave_hi.direction = True, -1

    def ev_leave_lo(tt, yy, *_):
        return mech(yy[1], current(tt, yy[:4], clamp=True))
    ev_leave_lo.terminal, ev_leave_lo.direction = True, 1

    def sample(ts, ys, md):
        for tt, yy in zip(ts, ys.T):
            i = current(tt, yy[:4])
            r = res(yy[3])
            psi = yy[9:9 + n_b]
            if n_b:
                g = g_of(yy[1])
                ib = psi * g / tau_arr
            i_e = float(ib.sum()) if n_b else 0.0
            ic = i + i_e
            a = mech(yy[1], i) / m if md == 'free' else 0.0
            vv = value(tt) if kind == 'voltage' else r * ic
            if n_b:
                p_e = float(np.sum(psi * psi * g / (tau_arr * tau_arr)))
            else:
                p_e = 0.0
            rows.append({'t_s': float(tt), 'q': float(yy[1]) * 1e3, 'q_dot': float(yy[2]) * 1e3,
                         'q_ddot': a * 1e3, 'drive': force(i, yy[1]), 'current_A': float(ic), 'voltage_V': float(vv),
                         'magnetizing_current_A': float(i), 'eddy_current_A': i_e, 'eddy_power_W': p_e,
                         'flux_linkage_Wb': mag.flux(i, yy[1]) if kind == 'current' else float(yy[0]),
                         'inductance_H': mag.inductance(i, yy[1]), 'force_N': force(i, yy[1]),
                         'coil_T_K': float(yy[3]),
                         'coil_R_ohm': r, 'power_W': ic * ic * r, 'at_limit': md in ('hi', 'lo'),
                         'case_T_K': float(yy[6]) if net is not None else None,
                         'hot_spot_T_K': net.hot_spot(float(yy[3]), float(yy[6]), t_amb) if net is not None
                         else None})

    next_rec = 0.0
    guard = 0
    fallbacks = [0]
    try:
        while t < t_end - 1e-15:
            guard += 1
            if guard > 100000:
                return {'ok': False, 'error': 'too many events (chattering at a stop?)'}
            t_seg = min(b for b in breaks if b > t + 1e-15)
            evs = {'free': [ev_hi, ev_lo], 'hi': [ev_leave_hi], 'lo': [ev_leave_lo], 'fixed': []}[mode]
            t_eval = np.arange(next_rec, t_seg, record_dt)
            t_eval = t_eval[(t_eval >= t) & (t_eval <= t_seg)]
            n_grid = len(t_eval)
            if not n_grid or t_eval[-1] < t_seg:
                t_eval = np.append(t_eval, t_seg)          # always reach the segment end (not a recorded row)
            sol = solve_ivp(rhs_full, (t, t_seg), y, method='Radau', events=evs or None, args=(mode,),
                            rtol=rtol, atol=atol, t_eval=t_eval, max_step=record_dt, jac_sparsity=sparsity)
            if sol.status == -1 and 'spacing between numbers' in sol.message:
                # Radau can land a float-rounding hair short of a segment end with tiny decaying states (its last
                # step then falls below the spacing of floats at t). The segment is rerun with BDF (same tolerances,
                # events and output grid); counted in the warnings.
                sol = solve_ivp(rhs_full, (t, t_seg), y, method='BDF', events=evs or None, args=(mode,),
                                rtol=rtol, atol=atol, t_eval=t_eval, max_step=record_dt, jac_sparsity=sparsity)
                fallbacks[0] += 1
            if sol.status == -1:
                return {'ok': False, 'error': 'integration failed: %s' % sol.message}
            keep = min(len(sol.t), n_grid)
            if keep:
                sample(sol.t[:keep], sol.y[:, :keep], mode)
                next_rec = sol.t[keep - 1] + record_dt
            hit = sol.status == 1
            t, y = float(sol.t_events[[len(e) > 0 for e in sol.t_events].index(True)][0]) if hit else float(sol.t[-1]),\
                None
            if hit:
                which = [len(e) > 0 for e in sol.t_events].index(True)
                y = np.array(sol.y_events[which][0], float)
                name = evs[which].__name__
                if name in ('ev_hi', 'ev_lo'):
                    speed = abs(y[2])
                    impacts.append({'t_s': t, 'stop': 'seated' if name == 'ev_hi' else 'released',
                                    'speed_m_s': speed, 'energy_J': 0.5 * m * speed * speed})
                    y[1] = x_hi if name == 'ev_hi' else x_lo
                    y[2] = 0.0
                    i_now = current(t, y[:4])
                    held = mech(y[1], i_now) >= 0 if name == 'ev_hi' else mech(y[1], i_now) <= 0
                    mode = ('hi' if name == 'ev_hi' else 'lo') if held else 'free'
                    events.append({'t_s': t, 'event': impacts[-1]['stop'], 'speed_m_s': speed})
                else:
                    mode = 'free'
                    events.append({'t_s': t, 'event': 'leaves seat' if name == 'ev_leave_hi' else 'leaves rest'})
            else:
                y = np.array(sol.y[:, -1], float)
                if t < t_end - 1e-15:                # a drive switch: re-check a held plunger
                    i_now = current(t, y[:4])
                    if mode == 'hi' and mech(y[1], i_now) < 0:
                        mode = 'free'
                    elif mode == 'lo' and mech(y[1], i_now) > 0:
                        mode = 'free'
                    events.append({'t_s': t, 'event': 'drive switch', 'drive': value(t + 1e-12)})
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    sample(np.array([t]), y.reshape(-1, 1), mode)
    i_end = current(t, y[:4])
    w_mag = mag.energy(i_end, y[1])
    w_mech = 0.5 * m * y[2] ** 2 + 0.5 * k * ((y[1] - x_free) ** 2 - (x0 - x_free) ** 2) + (f_pre + f_ext) * (y[1] - x0)
    w_imp = sum(d['energy_J'] for d in impacts)
    e_in, e_r = y[4], y[5]
    w_mag0 = mag.energy(i0, x0)
    e_eddy_in, e_eddy_loss = float(y[7]), float(y[8])
    if kind == 'voltage':
        # the eddy network takes integral e sum(i_k) dt: dissipated (E_eddy_loss) + still stored in its branches
        balance = e_in - (e_r + e_eddy_in + (w_mag - w_mag0) + w_mech + w_imp)
        bal_rel = abs(balance) / max(abs(e_in), 1e-30)
    else:
        balance = bal_rel = None                  # an ideal current source's input is not V I of the coil model
    seated = [e for e in impacts if e['stop'] == 'seated']
    temps = [r['coil_T_K'] for r in rows]
    warnings = list(mag.warnings)
    if not thermal:
        warnings.append('isothermal coil: no thermal block given, R stays at R_ref')
    if fallbacks[0]:
        warnings.append('%d segment(s) integrated with BDF after Radau stalled on float spacing at a segment end'
                        % fallbacks[0])
    if any(abs(r['q'] * 1e-3 - xs[0]) < 1e-12 or abs(r['q'] * 1e-3 - xs[-1]) < 1e-12 for r in rows) and \
            (x_lo == xs[0] or x_hi == xs[-1]):
        warnings.append('a stop sits on the table edge: dL/dx there is one-sided')
    peak_b = None
    if mag.kind == 'linear' and table.get('peakB_T') and table.get('current_A'):
        # linear magnetics: B scales with I, so the table's peak B at its solve current scales to the run's current
        pb = np.interp([rw['q'] * 1e-3 for rw in rows], xs, np.asarray(table['peakB_T'], float))
        peak_b = float(max(b * abs(rw['current_A']) / float(table['current_A']) for b, rw in zip(pb, rows)))
        knee = float(table.get('b_knee_T', 1.2))
        if peak_b > knee:
            warnings.append('peak B in the run reaches %.2f T, past the %.1f T knee: the linear table overstates '
                            'force and inductance there (saturation not modelled)' % (peak_b, knee))
    summary = {'pullInTimeS': seated[0]['t_s'] if seated else None, 'peakBT': peak_b,
               'impactSpeedMS': seated[0]['speed_m_s'] if seated else None,
               'impactEnergyJ': seated[0]['energy_J'] if seated else None,
               'peakCurrentA': max(abs(r['current_A']) for r in rows),
               'finalCurrentA': rows[-1]['current_A'], 'finalPositionM': float(y[1]), 'finalTempK': float(y[3]),
               'peakTempK': max(temps), 'energyInJ': e_in if kind == 'voltage' else None, 'resistiveJ': e_r,
               'impactLossJ': w_imp, 'balanceErrorJ': balance, 'balanceErrorRel': bal_rel,
               'finalCaseTempK': float(y[6]) if net is not None else None,
               'eddyLossJ': e_eddy_loss if n_b else None, 'eddyStoredEndJ': (e_eddy_in - e_eddy_loss) if n_b else None,
               'peakEddyPowerW': max(r['eddy_power_W'] for r in rows) if n_b else None,
               'peakHotSpotK': max(r['hot_spot_T_K'] for r in rows) if net is not None else None}
    summary = {kk: (float(vv) if isinstance(vv, (np.floating, np.integer)) else vv) for kk, vv in summary.items()}
    for d in impacts + events:
        for kk, vv in list(d.items()):
            if isinstance(vv, (np.floating, np.integer)):
                d[kk] = float(vv)
    return {'ok': True, 'series': rows, 'summary': summary, 'events': events, 'impacts': impacts,
            'warnings': warnings,
            'validity': ('linear magnetics from the L(x) table (no saturation)' if mag.kind == 'linear' else
                         'saturating magnetics from the lambda(x, I) table (anhysteretic B-H, no hysteresis loss)') +
                        ('; two-node thermal (winding mean + case, derived from the geometry)' if net is not None else
                         '; one-node coil temperature') +
                        ('; iron eddy currents by a fitted passive network (linear harmonic solves, band-limited)'
                         if n_b else '; no core eddy currents') + '; hard inelastic stops; x inside the table',
            'method': ('flux-linkage state, PCHIP L(x) with its own derivative for the force' if mag.kind == 'linear'
                       else 'flux-linkage state, co-energy W\'(x, I) in x (cubic Hermite with the solved Maxwell '
                            'forces as slopes, or PCHIP) of PCHIP-integrated lambda(I); lambda and force are its '
                            'derivatives') +
                      ', Radau (scipy) split at drive switches and stop events',
            'magnetics': mag.kind,
            'honesty_labels': [('linear magnetics (no saturation)' if mag.kind == 'linear' else
                                'saturating magnetics (anhysteretic B-H curves, no hysteresis loss; eddy currents: see the eddy label)'),
                               ('two-node lumped thermal (winding mean + case)' if net is not None
                                else 'lumped coil temperature'),
                               ('iron eddy currents from a fitted passive network (linear harmonic solves)' if n_b
                                else 'no iron eddy currents'),
                               'force from an axisymmetric field table (revolved axisymmetric field)']}


def corner_sweep(table, coil_corners, plunger, drive, t_end, thermal=None, alpha=0.0, t_ref=293.15, eddy=None):
    """Run simulate_actuator at each coil-resistance corner (coil_from_winding R_corners) and report the band of
    pull-in time, peak current and final temperature. Corners are worst/best cases, not a distribution."""
    out = {}
    for name, r in coil_corners.items():
        res = simulate_actuator(table, {'R_ohm': r, 'alpha': alpha, 't_ref': t_ref}, plunger, drive, t_end,
                                thermal=thermal, eddy=eddy)
        if not res['ok']:
            return {'ok': False, 'error': 'corner %s: %s' % (name, res['error'])}
        out[name] = res['summary']
    keys = ('pullInTimeS', 'peakCurrentA', 'finalTempK')
    band, missing = {}, {}
    for key in keys:
        vals = [s[key] for s in out.values() if s[key] is not None]
        band[key] = (min(vals), max(vals)) if vals else None
        gone = sorted(n for n, s in out.items() if s[key] is None)
        if gone:
            missing[key] = gone            # e.g. a corner that never pulls in: the band does NOT cover it
    if missing:
        band['missing'] = missing
    return {'ok': True, 'corners': out, 'band': band,
            'note': 'corners of the wire-diameter tolerance (a band, not a distribution)'}
