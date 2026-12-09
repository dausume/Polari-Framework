"""Selftest for iron eddy currents: the time-harmonic solver (engines/fem_axisym_eddy), the fitted passive network
(engines/eddy_lumped) and the network inside the actuator transient (engines/solenoid_actuator, eddy=...).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_eddy_currents

Hand references:
  - a conducting, permeable cylinder (radius a) filling an infinite solenoid's bore: H_z(r) = H0 J0(kr) / J0(ka),
    k^2 = -j w mu sigma; the loss per length is pi a Re(E_phi(a) H0*), E = J / sigma, J = H0 k J1(ka) / J0(ka)
    (Bessel functions of complex argument, scipy); and its low-frequency limit sigma w^2 B0^2 pi a^4 / 16
  - the solver's loss equals 1/2 |I|^2 Re Z (Poynting) and f = 0 gives the magnetostatic inductance
  - the Foster fit recovers a synthetic two-branch network exactly (g_k at the true tau_k)
  - the transient with one fast branch is the circuit R + (L0 || R_b): i_m = V/R (1 - e^(-t/tau')),
    tau' = L0 (1 + R/R_b) / R, eddy energy (V/(1+R/R_b))^2 / R_b tau'/2 (1 - e^(-2t/tau'))
  - a fitted g_k(x) that reaches 0 at a stop does not stall the integrator (the branch-flux form)
"""
import math

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def main():
    import numpy as np
    from scipy.special import jv
    from materialsScience.engines import solenoid_actuator as sa
    from materialsScience.engines.eddy_lumped import fit_foster
    from materialsScience.engines.fem_axisym_eddy import MU0, solve_axisym_eddy
    from materialsScience.engines.fem_axisym_magnetostatic import solve_axisym_magnetostatic

    a, rc0, rc1, h, n_t, mur, sig = 0.01, 0.012, 0.013, 0.05, 500, 100.0, 5e6
    h0 = n_t / h
    coil = [dict(r0=rc0, z0=0, r1=rc1, z1=h)]
    core = [dict(r0=0, z0=0, r1=a, z1=h, mu_r=mur, sigma_S_m=sig)]
    for f in (50.0, 500.0):
        r = solve_axisym_eddy(rc1, h, coil, core, turns=n_t, freq_hz=f, refine=32, dirichlet_edges=())
        k = np.sqrt(-1j * 2 * math.pi * f * MU0 * mur * sig)
        e_a = h0 * k * jv(1, k * a) / jv(0, k * a) / sig
        p = abs(math.pi * a * (e_a * np.conj(h0)).real) * h
        check('cylinder in a solenoid, %g Hz (skin depth %.2f mm): loss %.4f W = Bessel %.4f W (0.5 %%)'
              % (f, r['skinDepthM'][0] * 1e3, r['eddyLossW'], p), abs(r['eddyLossW'] / p - 1) < 5e-3)
    f = 0.2
    r = solve_axisym_eddy(rc1, h, coil, core, turns=n_t, freq_hz=f, refine=16, dirichlet_edges=())
    lf = sig * (2 * math.pi * f) ** 2 * (MU0 * mur * h0) ** 2 * math.pi * a ** 4 / 16 * h
    check('low-frequency limit sigma w^2 B0^2 pi a^4 / 16 (skin depth >> a; 1 %)', abs(r['eddyLossW'] / lf - 1) < 0.01,
          (r['eddyLossW'], lf))
    check('Poynting: loss = 1/2 |I|^2 Re Z (1e-9)', r['powerBalanceRel'] < 1e-9)
    st = solve_axisym_eddy(0.4, 1.0, [dict(r0=.012, z0=.40, r1=.020, z1=.46)],
                           [dict(r0=0, z0=.33, r1=.01, z1=.41, mu_r=1000.0, sigma_S_m=sig)], turns=800, freq_hz=0.0,
                           refine=12, mesh_focus={'cell_m': 1e-3})
    lin = solve_axisym_magnetostatic(0.4, 1.0, [dict(r0=.012, z0=.40, r1=.020, z1=.46)],
                                     [dict(r0=0, z0=.33, r1=.01, z1=.41, mu_r=1000.0)], turns=800, refine=12,
                                     mesh_focus={'cell_m': 1e-3})
    check('f = 0 gives the magnetostatic inductance (1e-9) and no loss',
          abs(st['inductanceH'] / lin['inductanceH'] - 1) < 1e-9 and st['eddyLossW'] == 0)
    coarse = solve_axisym_eddy(rc1, h, coil, core, turns=n_t, freq_hz=5000.0, refine=4, dirichlet_edges=())
    check('an unresolved skin depth is warned (cells per skin depth < 2)', any('under-' in w for w in coarse['warnings']))

    taus = [1e-3, 2e-2]
    g_true = [0.004, 0.02]
    fr = list(np.geomspace(1, 300, 12))
    ye = [sum(g / (1 + 1j * 2 * math.pi * f_ * t) for g, t in zip(g_true, taus)) for f_ in fr]
    g_fit, err = fit_foster(fr, ye, [3e-4, 1e-3, 5e-3, 2e-2, 1e-1])
    check('Foster fit recovers a synthetic two-branch network (g at the true tau, others ~0; err < 1e-6)',
          err < 1e-6 and abs(g_fit[1] - 0.004) < 1e-8 and abs(g_fit[3] - 0.02) < 1e-8 and
          max(g_fit[0], g_fit[2], g_fit[4]) < 1e-9, (g_fit, err))
    check('the fit is passive (every g_k >= 0) even on data no RL network can match exactly',
          all(g >= 0 for g in fit_foster(fr, [1 / (1 + 0.1j) * (1 + 0.3j * math.sin(i)) for i in range(12)],
                                         [1e-3, 1e-2])[0]))

    l0, r_c, r_b, v = 0.05, 5.0, 20.0, 10.0
    tab = {'positions_m': [0, 0.01, 0.02], 'inductance_H': [l0, l0, l0]}
    pl = {'mass_kg': 0.1, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': 0.02, 'fixed': True}
    run = sa.simulate_actuator(tab, {'R_ohm': r_c}, pl, {'kind': 'voltage', 'value': v}, 0.05, record_dt=1e-4,
                               eddy={'positions_m': [0, 0.02], 'tau_s': [1e-7], 'g_S': [[1 / r_b], [1 / r_b]]})
    tau = l0 * (1 + r_c / r_b) / r_c
    worst = 0.0
    for row in run['series'][1::40]:
        im = v / r_c * (1 - math.exp(-row['t_s'] / tau))
        e = (v - r_c * im) / (1 + r_c / r_b)
        worst = max(worst, abs(row['current_A'] - (im + e / r_b)), abs(row['magnetizing_current_A'] - im))
    check('transient, one fast branch = R + (L0 || R_b): coil and magnetizing currents (1e-5 A)',
          run['ok'] and worst < 1e-5, worst)
    e0 = v / (1 + r_c / r_b)
    ej = e0 ** 2 / r_b * tau / 2 * (1 - math.exp(-2 * 0.05 / tau))
    check('eddy energy = (V/(1+R/R_b))^2 / R_b tau\'/2 (1 - e^(-2t/tau\')) (1e-4)',
          abs(run['summary']['eddyLossJ'] / ej - 1) < 1e-4, (run['summary']['eddyLossJ'], ej))
    check('energy closes with the eddy network (rel < 1e-10)', run['summary']['balanceErrorRel'] < 1e-10)
    # g_k(x) reaching 0 at the seat, plunger moving fast into it (the case that stalled the branch-current form)
    tab2 = {'positions_m': [0.0, 0.01, 0.02, 0.03, 0.04], 'inductance_H': [0.008, 0.011, 0.015, 0.022, 0.04]}
    pl2 = {'mass_kg': 0.05, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': 0.04, 'spring_N_m': 10.0, 'preload_N': 0.3}
    ed2 = {'positions_m': [0.0, 0.02, 0.04], 'tau_s': [1e-3, 8e-3, 6e-2],
           'g_S': [[0.002, 0.0005, 0.005], [0.008, 0.001, 0.02], [0.008, 0.0, 0.02]]}
    run2 = sa.simulate_actuator(tab2, {'R_ohm': 7.0}, pl2, {'kind': 'voltage', 'value': 24.0, 'on_s': 0.2,
                                                            'period_s': 0.6}, 0.6, eddy=ed2)
    check('a branch whose g reaches 0 at the seat: runs through seat and release, energy closes (1e-8)',
          run2['ok'] and run2['summary']['pullInTimeS'] and run2['summary']['balanceErrorRel'] < 1e-8,
          run2.get('error'))
    plain = sa.simulate_actuator(tab2, {'R_ohm': 7.0}, pl2, {'kind': 'voltage', 'value': 24.0, 'on_s': 0.2,
                                                             'period_s': 0.6}, 0.6)
    rel_e = [e for e in run2['events'] if e['event'] == 'released']
    rel_p = [e for e in plain['events'] if e['event'] == 'released']
    check('eddy currents delay both pull-in and release (the flux lags the drive)',
          run2['summary']['pullInTimeS'] > plain['summary']['pullInTimeS'] and rel_e and rel_p and
          rel_e[0]['t_s'] > rel_p[0]['t_s'], (run2['summary']['pullInTimeS'], plain['summary']['pullInTimeS']))
    check('eddy network with a current drive is refused (the EMF is not a state then)',
          not sa.simulate_actuator(tab2, {'R_ohm': 7.0}, pl2, {'kind': 'current', 'value': 1.0}, 0.1, eddy=ed2)['ok'])
    check('a negative conductance (an active network) is refused',
          not sa.simulate_actuator(tab2, {'R_ohm': 7.0}, pl2, {'kind': 'voltage', 'value': 1.0}, 0.1,
                                   eddy=dict(ed2, g_S=[[-0.001, 0, 0]] * 3))['ok'])
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
