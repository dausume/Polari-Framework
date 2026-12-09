"""
@module materialsScience.engines.eddy_lumped

mpe-9 eddy currents: a lumped, PASSIVE eddy network per plunger position, fitted to time-harmonic field solves
(engines/fem_axisym_eddy), for the actuator transient (engines/solenoid_actuator, eddy=...).

Model (derived). The eddy currents in the solid iron are loops linked by the same flux as the coil. Referred to the
coil they draw a current from the coil's EMF e = d lambda / dt, in parallel with the magnetizing branch:
    I = i_m + sum_k i_k,     lambda = lambda(x, i_m)  (the magnetostatic table, at the magnetizing current)
    L_k di_k/dt = e - R_k i_k,   i.e.  di_k/dt = (g_k e - i_k) / tau_k,   g_k = 1/R_k,  tau_k = L_k / R_k
so the coil's impedance less R_dc is
    Z(w) = 1 / ( 1/(j w L0) + Y_e(w) ),   Y_e(w) = sum_k g_k / (1 + j w tau_k)        (a Foster admittance)
One branch cannot follow solid iron: diffusion makes the branch parameters drift ~ sqrt(w) (measured on the demo:
R_b 72 -> 376 ohm over 5 -> 200 Hz). The fit therefore FIXES log-spaced time constants tau_k over the band and
solves the conductances g_k by non-negative least squares on the complex Y_e of the solves, each frequency weighted
by 1/|Y_e| (relative error). g_k >= 0 makes the network passive (every branch dissipates). Fit quality is reported
as the worst relative error, across the band, of the eddy resistance Re Z and of the inductance drop L0 - Re(Z)/jw.

Validity: linear (constant mu_r, sigma) per the harmonic solves; band-limited (outside the fitted band the network
extrapolates as RL branches do); the saturating transient uses it at the magnetizing current, with the field
solve's mu_r — bracketed by the caller with a second, lower mu_r.
"""
import math


def fit_foster(freqs_hz, y_e, taus):
    """NNLS fit of g_k for fixed tau_k to complex Y_e(f) (relative weighting) -> (g list, worst relative error of
    |Y_e|)."""
    import numpy as np
    from scipy.optimize import nnls
    w = 2 * math.pi * np.asarray(freqs_hz, float)
    y = np.asarray(y_e, complex)
    basis = 1.0 / (1.0 + 1j * np.outer(w, np.asarray(taus, float)))         # [f][k]
    wt = 1.0 / np.maximum(np.abs(y), 1e-300)
    a = np.vstack([(basis.real.T * wt).T, (basis.imag.T * wt).T])
    b = np.concatenate([y.real * wt, y.imag * wt])
    scale = np.maximum(np.abs(a).max(axis=0), 1e-300)
    g, _ = nnls(a / scale, b)
    g = g / scale
    fit = basis @ g
    return g.tolist(), float(np.max(np.abs(fit - y) / np.abs(y)))


def eddy_network_table(r_max, z_max, coils, regions_at, positions_m, freqs_hz, turns, taus=None, refine=12,
                       cell_m=5e-4):
    """Harmonic solves at each position and frequency, the static L0 (f = 0), and the Foster fit.
    regions_at(x) -> the region list with mu_r and sigma_S_m at plunger position x.
    -> {'ok', 'positions_m', 'tau_s', 'g_S' [x][k], 'L0_H' [x], 'fit': [per x: worst rel. errors, solves]}"""
    import numpy as np
    from materialsScience.engines.fem_axisym_eddy import solve_axisym_eddy
    freqs = sorted(float(f) for f in freqs_hz)
    if len(freqs) < 3 or freqs[0] <= 0:
        return {'ok': False, 'error': 'need at least 3 positive frequencies'}
    if taus is None:            # three per decade, half a decade past each end of the band (fit 1.7 % on the demo)
        lo, hi = 1.0 / (2 * math.pi * freqs[-1]), 1.0 / (2 * math.pi * freqs[0])
        lo, hi = lo / math.sqrt(10), hi * math.sqrt(10)
        taus = list(np.geomspace(lo, hi, int(math.ceil(3 * math.log10(hi / lo))) + 1))
    kw = dict(turns=turns, refine=refine, mesh_focus={'cell_m': cell_m} if cell_m else None)
    g_all, l0_all, fits, warnings = [], [], [], []
    for x in positions_m:
        regs = regions_at(x)
        st = solve_axisym_eddy(r_max, z_max, coils, regs, freq_hz=0.0, **kw)
        if not st['ok']:
            return {'ok': False, 'error': 'x = %g m static: %s' % (x, st['error'])}
        l0 = st['inductanceH']
        ye, rows = [], []
        for f in freqs:
            r = solve_axisym_eddy(r_max, z_max, coils, regs, freq_hz=f, **kw)
            if not r['ok']:
                return {'ok': False, 'error': 'x = %g m, %g Hz: %s' % (x, f, r['error'])}
            w = 2 * math.pi * f
            z = complex(r['eddyResistanceOhm'], w * r['inductanceH'])
            ye.append(1.0 / z - 1.0 / (1j * w * l0))
            rows.append({'f_hz': f, 'R_eddy_ohm': r['eddyResistanceOhm'], 'L_H': r['inductanceH'],
                         'loss_W_per_A2': r['eddyLossW'] / (0.5 * 1.0), 'minCellsPerSkinDepth':
                         min([c for c in r['cellsPerSkinDepth'] if c] or [None]) if any(r['cellsPerSkinDepth']) else None})
            warnings += ['x = %g m: %s' % (x, wn) for wn in r['warnings']]
        g, yerr = fit_foster(freqs, ye, taus)
        # back to the measured quantities: eddy resistance and inductance drop
        er, el = 0.0, 0.0
        for f, row in zip(freqs, rows):
            w = 2 * math.pi * f
            ym = sum(gk / (1 + 1j * w * tk) for gk, tk in zip(g, taus))
            zm = 1.0 / (1.0 / (1j * w * l0) + ym)
            er = max(er, abs(zm.real - row['R_eddy_ohm']) / max(row['R_eddy_ohm'], 1e-300))
            drop_fem = l0 - row['L_H']
            drop_m = l0 - zm.imag / w
            el = max(el, abs(drop_m - drop_fem) / max(abs(drop_fem), 1e-300))
        g_all.append(g)
        l0_all.append(l0)
        fits.append({'x_m': x, 'admittanceRelErrMax': yerr, 'eddyResistanceRelErrMax': er,
                     'inductanceDropRelErrMax': el, 'solves': rows})
    return {'ok': True, 'positions_m': [float(x) for x in positions_m], 'freqs_hz': freqs, 'tau_s': list(taus),
            'g_S': g_all, 'L0_H': l0_all, 'fit': fits, 'warnings': sorted(set(warnings))[:12],
            'method': 'time-harmonic solves (fem_axisym_eddy) per position; Foster admittance with fixed log-spaced '
                      'tau_k, g_k by NNLS on Y_e = 1/Z - 1/(j w L0), relative weighting',
            'validity': 'linear harmonic solves (constant mu_r, sigma; solid conductors); band %g..%g Hz'
                        % (freqs[0], freqs[-1])}
