"""Saturation slice selftest (mpe-9): B-H curves, the nonlinear axisymmetric solver, the lambda(x, I) table, the
saturating transient and the case wiring.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_saturating_magnetics

Hand references:
  - curves: the M400-50A table passes through its points; past 2.3 T, B = J_s + mu0 H with J_s = 2.3 - mu0 170e3;
    w(B) = integral H dB (numerical quadrature); Frohlich: B(H(B)) = B, dB/dH(0) = mu0 mu_ri, B - mu0 H -> J_s.
  - infinite solenoid (coil and iron the full box height, iron filling the bore, A = 0 only on the axis): H = N I / h
    exactly, so the iron's mean B is the curve's B(N I / h) (both curves, three regimes, 0.5 %).
  - small current: lambda / I equals the linear solver's L with mu_r = the curve's initial mu_ri.
  - a region with only mu_r: the nonlinear solver equals the linear solver.
  - analytic saturating table lambda = (L0 + L1 x) I_s tanh(I / I_s): co-energy (L0 + L1 x) I_s^2 ln cosh(I / I_s),
    force L1 I_s^2 ln cosh(I / I_s) at every x; under a constant current the plunger accelerates uniformly:
    seat time sqrt(2 m d / (F - F_preload)).
  - a saturating table made from linear data (lambda = L_j I) reproduces the linear engine (PCHIP is homogeneous).
"""
import copy
import math
import os
import shutil
import tempfile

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
    from scipy.optimize import brentq
    from materialsScience.engines import solenoid_actuator as sa
    from materialsScience.engines.bh_curves import CURVES, MU0, BHCurve
    from materialsScience.engines.fem_axisym_magnetostatic import solve_axisym_magnetostatic
    from materialsScience.engines.fem_axisym_magnetostatic_nl import solve_axisym_magnetostatic_nl as NL
    from materialsScience.engines.lookup_tables import saturating_flux_table

    # --- curves ------------------------------------------------------------------------------------------------
    m4 = BHCurve('M400-50A')
    pts = CURVES['M400-50A']
    check('M400-50A passes through its 44 points',
          len(pts['B_T']) == 44 and max(abs(float(m4.H(b)) - h) for b, h in zip(pts['B_T'], pts['H_A_m'])) < 1e-6)
    js = 2.3 - MU0 * 170e3
    check('past the last point: B = J_s + mu0 H (J_s = %.5f T)' % js,
          abs(m4.J_s - js) < 1e-12 and abs(float(m4.H(2.6)) - (2.6 - js) / MU0) < 1e-6)
    bb = np.linspace(0, 2.6, 400001)
    check('M400 w(B) = integral H dB', abs(float(m4.w(2.6)) - np.trapezoid(m4.H(bb), bb)) < 1e-6 * float(m4.w(2.6)))
    fh = BHCurve('frohlich-iron', mu_ri=1000.0)
    hs = np.array([10.0, 1e3, 1e5])
    bh = MU0 * hs + fh.J_s * hs / (fh.H_k + hs)
    check('Frohlich: H(B(H)) = H', np.max(np.abs(fh.H(bh) / hs - 1)) < 1e-12)
    check('Frohlich: dB/dH at 0 = mu0 mu_ri', abs(1.0 / float(fh.dHdB(0.0)) / (MU0 * 1000.0) - 1) < 1e-12)
    check('Frohlich: J_s = mu0 x 1707 G of iron = 2.1451 T', abs(fh.J_s - 2.1451) < 1e-4)
    bb = np.linspace(0, 2.4, 400001)
    check('Frohlich w(B) = integral H dB', abs(float(fh.w(2.4)) - np.trapezoid(fh.H(bb), bb)) < 1e-6 * float(fh.w(2.4)))
    for bad in (lambda: BHCurve('frohlich-iron'), lambda: BHCurve('no-such-steel')):
        try:
            bad()
            ok = False
        except ValueError:
            ok = True
        check('a curve without its parameter, or an unknown curve, is refused', ok)
    check('every curve names its source and licence',
          all(c.get('source') and c.get('licence') and c.get('labels') for c in CURVES.values()))

    # --- nonlinear solver: infinite solenoid -----------------------------------------------------------------------
    coil = [dict(r0=0.010, z0=0.0, r1=0.011, z1=0.1)]
    n_t = 1000
    for name, kw in (('M400-50A', {}), ('frohlich-iron', {'mu_ri': 1000.0})):
        cv = BHCurve(name, **kw)
        for h in (100.0, 1000.0, 20000.0):
            r = NL(0.011, 0.1, coil, [dict(r0=0.0, z0=0.0, r1=0.010, z1=0.1, bh=name, **kw)], turns=n_t,
                   current=h * 0.1 / n_t, refine=32, dirichlet_edges=())
            b_exp = brentq(lambda b: float(cv.H(b)) - h, 0.0, 5.0)
            check('infinite solenoid, %s, H = %g A/m: iron B %.4f T = curve %.4f T (0.5 %%)'
                  % (name, h, r['regionMeanBT'][0], b_exp), r['ok'] and abs(r['regionMeanBT'][0] / b_exp - 1) < 5e-3)
    hist = r['newtonHistory']
    check('Newton energy never rises', all(b['energy'] <= a['energy'] + 1e-12 * abs(a['energy'])
                                          for a, b in zip(hist[:-1], hist[1:])))

    # --- small current and linear regions ---------------------------------------------------------------------------
    c_d = [dict(r0=0.012, z0=0.40, r1=0.020, z1=0.46)]
    regs = [dict(r0=0, z0=0.32, r1=0.01, z1=0.40), dict(r0=0.022, z0=0.32, r1=0.028, z1=0.48),
            dict(r0=0, z0=0.46, r1=0.022, z1=0.48)]
    foc = {'cell_m': 1e-3}
    lin = solve_axisym_magnetostatic(0.4, 1.0, c_d, [dict(r, mu_r=m4.mu_ri) for r in regs], turns=800, current=1e-3,
                                     refine=12, mesh_focus=foc)
    nl = NL(0.4, 1.0, c_d, [dict(r, bh='M400-50A') for r in regs], turns=800, current=1e-3, refine=12, mesh_focus=foc)
    check('1 mA: lambda / I = linear L at the initial mu_ri (%.5f vs %.5f mH)'
          % (nl['secantInductanceH'] * 1e3, lin['inductanceH'] * 1e3),
          abs(nl['secantInductanceH'] / lin['inductanceH'] - 1) < 1e-4)
    nl2 = NL(0.4, 1.0, c_d, [dict(r, mu_r=500.0) for r in regs], turns=800, current=2.0, refine=12, mesh_focus=foc)
    lin2 = solve_axisym_magnetostatic(0.4, 1.0, c_d, [dict(r, mu_r=500.0) for r in regs], turns=800, current=2.0,
                                      refine=12, mesh_focus=foc)
    check('mu_r-only regions: the nonlinear solver equals the linear one',
          abs(nl2['secantInductanceH'] / lin2['inductanceH'] - 1) < 1e-8, (nl2['secantInductanceH'], lin2['inductanceH']))
    check('saturation lowers lambda / I at 3.4 A (the same geometry, the M400 curve)',
          NL(0.4, 1.0, c_d, [dict(r, bh='M400-50A') for r in regs], turns=800, current=3.4, refine=12,
             mesh_focus=foc)['secantInductanceH'] < nl['secantInductanceH'])
    bad = NL(0.4, 1.0, c_d, [dict(regs[0], bh='frohlich-iron')], turns=800, current=1.0)
    check('a model curve without mu_ri is refused by the solver', not bad['ok'] and 'mu_ri' in bad['error'])

    # --- the table ------------------------------------------------------------------------------------------------
    rod = dict(r0=0, z0=0.32, r1=0.01, z1=0.40, bh='M400-50A', moves=True)
    tab = saturating_flux_table(0.4, 1.0, c_d, [rod, dict(regs[1], bh='M400-50A'), dict(regs[2], bh='M400-50A')],
                                [0.0, 0.02, 0.04], [0.5 * k for k in range(1, 13)], turns=800, refine=12, cell_m=2e-3)
    check('table: field energy = lambda I - integral lambda dI within 1 %% (%.2e)' % tab.get('energyConsistencyRel', 9),
          tab['ok'] and tab['energyConsistencyRel'] < 0.01)
    check('table: lambda increases with I and lambda / I falls (saturation) at full stroke',
          all(b > a for a, b in zip(tab['flux_linkage_Wb'][2][:-1], tab['flux_linkage_Wb'][2][1:])) and
          tab['flux_linkage_Wb'][2][-1] / 6.0 < tab['flux_linkage_Wb'][2][1] / 0.5)
    bad = saturating_flux_table(0.4, 1.0, c_d, [rod], [0.0, 0.02, 0.04], [1.0, 0.5, 2.0], turns=800)
    check('table: non-increasing currents refused', not bad['ok'])

    # --- engine on an analytic saturating table --------------------------------------------------------------------
    l0, l1, i_s = 0.01, 0.5, 1.0
    xs = [0.0, 0.01, 0.02, 0.03]
    ig = list(np.linspace(0.0, 3.0, 61))
    an = {'magnetics': 'saturating', 'positions_m': xs, 'currents_A': ig,
          'flux_linkage_Wb': [[(l0 + l1 * x) * i_s * math.tanh(i / i_s) for i in ig] for x in xs]}
    mag = sa.magnetics_of(an)
    f_hand = l1 * i_s ** 2 * math.log(math.cosh(2.0 / i_s))
    check('analytic table: force at a non-node x = L1 Is^2 ln cosh(I/Is) (0.1 %%), %.6f N' % f_hand,
          abs(mag.force(2.0, 0.0137) / f_hand - 1) < 1e-3, mag.force(2.0, 0.0137))
    lam_hand = (l0 + l1 * 0.0137) * i_s * math.tanh(2.0 / i_s)
    check('analytic table: flux = dW\'/dI at a non-node x (0.01 %)', abs(mag.flux(2.0, 0.0137) / lam_hand - 1) < 1e-4)
    check('analytic table: current(flux) inverts flux(current)', abs(mag.current(mag.flux(1.3, 0.021), 0.021) - 1.3) < 1e-10)
    try:
        mag.force(3.5, 0.01)
        refused = False
    except ValueError:
        refused = True
    check('a current above the table is refused (no extrapolation)', refused)
    m_kg, pre, d = 0.02, 0.05, 0.03
    pl = {'mass_kg': m_kg, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': d, 'preload_N': pre}
    run = sa.simulate_actuator(an, {'R_ohm': 1.0}, pl, {'kind': 'current', 'value': 2.0}, 0.2)
    t_hand = math.sqrt(2 * m_kg * d / (f_hand - pre))
    check('constant current: seat time sqrt(2 m d / (F - preload)) = %.5f s (0.2 %%)' % t_hand,
          run['ok'] and abs(run['summary']['pullInTimeS'] / t_hand - 1) < 2e-3, run.get('summary'))
    run = sa.simulate_actuator(an, {'R_ohm': 2.0, 'alpha': 0.0039, 't_ref': 293.15},
                               dict(pl, spring_N_m=5.0), {'kind': 'voltage', 'value': 5.0, 'on_s': 0.1, 'period_s': 0.3},
                               0.6, thermal={'R_th_K_W': 20.0, 'C_th_J_K': 2.0, 'T_amb_K': 293.15})
    check('voltage drive with pull-in and release: energy closes (rel < 1e-8)',
          run['ok'] and run['summary']['balanceErrorRel'] < 1e-8 and run['summary']['pullInTimeS'],
          run.get('summary') or run.get('error'))
    check('the run says saturating magnetics', run['magnetics'] == 'saturating' and
          any('saturating' in h for h in run['honesty_labels']))

    # Hermite path: L(x) = l0 + l1 x + 20 x^2 (curved in x), force_N given = dL/dx I_s^2 ln cosh(I / I_s)
    lq = lambda x_: l0 + l1 * x_ + 20 * x_ * x_
    dlq = lambda x_: l1 + 40 * x_
    tab_h = {'magnetics': 'saturating', 'positions_m': xs, 'currents_A': ig,
             'flux_linkage_Wb': [[lq(x_) * i_s * math.tanh(i / i_s) for i in ig] for x_ in xs],
             'force_N': [[dlq(x_) * i_s ** 2 * math.log(math.cosh(i / i_s)) for i in ig] for x_ in xs]}
    mh = sa.magnetics_of(tab_h)
    f_e = dlq(0.0137) * i_s ** 2 * math.log(math.cosh(2.0))
    l_e = lq(0.0137) * i_s * math.tanh(2.0)
    check('Hermite (solved forces as x-slopes): force and flux at a non-node x exact for a quadratic L(x) (1e-6)',
          abs(mh.force(2.0, 0.0137) / f_e - 1) < 1e-6 and abs(mh.flux(2.0, 0.0137) / l_e - 1) < 1e-6,
          (mh.force(2.0, 0.0137), f_e, mh.flux(2.0, 0.0137), l_e))
    run = sa.simulate_actuator(tab_h, {'R_ohm': 2.0, 'alpha': 0.0039, 't_ref': 293.15}, dict(pl, spring_N_m=5.0),
                               {'kind': 'voltage', 'value': 5.0, 'on_s': 0.1, 'period_s': 0.3}, 0.6,
                               thermal={'R_th_K_W': 20.0, 'C_th_J_K': 2.0, 'T_amb_K': 293.15})
    check('Hermite path: energy closes over pull-in and release (rel < 1e-8)',
          run['ok'] and run['summary']['balanceErrorRel'] < 1e-8 and run['summary']['pullInTimeS'], run.get('error'))

    # saturated force reference: fine virtual work (co-energy by 12-point Gauss in I at x +- 0.25 mm) vs the
    # Maxwell shell, framed actuator at x = 39 mm, 3.3987 A, 1 mm mesh
    fr4 = [dict(r0=0.022, z0=0.32, r1=0.028, z1=0.48), dict(r0=0, z0=0.46, r1=0.022, z1=0.48),
           dict(r0=0, z0=0.4405, r1=0.010, z1=0.46), dict(r0=0.0105, z0=0.32, r1=0.022, z1=0.33)]
    foc1 = {'cell_m': 1e-3, 'r0': 0.0, 'r1': 0.028, 'z0': 0.315, 'z1': 0.48}
    rg = lambda x_: [dict(r0=0, z0=0.32 + x_, r1=0.01, z1=0.40 + x_, bh='M400-50A')] + [dict(f_, bh='M400-50A')
                                                                                         for f_ in fr4]
    i_ref = 3.3987
    gx, gw = np.polynomial.legendre.leggauss(12)

    def coenergy(x_):
        tot, a_ = 0.0, None
        for k in np.argsort(gx):
            r_ = NL(0.4, 1.0, c_d, rg(x_), turns=800, current=0.5 * i_ref * (gx[k] + 1), refine=12, mesh_focus=foc1,
                    a_start=a_)
            a_, tot = r_['a'], tot + gw[k] * r_['fluxLinkageWb']
        return 0.5 * i_ref * tot
    vw = (coenergy(0.039 + 2.5e-4) - coenergy(0.039 - 2.5e-4)) / 5e-4
    sh = NL(0.4, 1.0, c_d, rg(0.039), turns=800, current=i_ref, refine=12, mesh_focus=foc1,
            force_bodies={'plunger': [0]})['bodyForceZN']['plunger']
    check('saturated plunger force: Maxwell shell %.1f N = fine virtual work %.1f N (2 %%)' % (sh, vw),
          abs(sh / vw - 1) < 0.02)

    lin_tab = {'positions_m': xs, 'inductance_H': [0.01, 0.013, 0.02, 0.035]}
    sat_tab = {'magnetics': 'saturating', 'positions_m': xs, 'currents_A': [0.0, 1.0, 2.0, 3.0],
               'flux_linkage_Wb': [[l_ * i for i in (0.0, 1.0, 2.0, 3.0)] for l_ in lin_tab['inductance_H']]}
    drv = {'kind': 'voltage', 'value': 4.0}
    r_lin = sa.simulate_actuator(lin_tab, {'R_ohm': 2.0}, dict(pl, preload_N=0.0), drv, 0.3)
    r_sat = sa.simulate_actuator(sat_tab, {'R_ohm': 2.0}, dict(pl, preload_N=0.0), drv, 0.3)
    check('a saturating table of linear data reproduces the linear engine (pull-in to 1e-7)',
          r_lin['ok'] and r_sat['ok'] and abs(r_sat['summary']['pullInTimeS'] / r_lin['summary']['pullInTimeS'] - 1)
          < 1e-7, (r_lin['summary']['pullInTimeS'], r_sat['summary']['pullInTimeS']))

    # --- case wiring --------------------------------------------------------------------------------------------------
    from materialsScience import field_results as fr
    from materialsScience import solenoid_actuator_case as case
    from materialsScience.solenoid_frame_compare import variant_specs
    # the field (and the force cross-check) at an INTERIOR node, where the table's x-slope is two-sided; at the last
    # position it is a one-sided end estimate (kept so by design: no table past pole contact)
    _, framed = variant_specs(positions=[-0.0025, 0.0, 0.02, 0.035, 0.039, 0.04], field_positions=[0.039],
                              cell_m=1e-3)
    framed.pop('eddy', None)                 # eddy networks have their own selftest (solenoid_actuator_case)
    framed.update(magnetics='saturating', t_end_s=0.4, current_fractions=[0.2, 0.6, 1.0])
    framed['cores'] = framed['cores'][:1]
    bad = copy.deepcopy(framed)
    bad['cores'][0].pop('bh')
    check('saturating spec: a core without a B-H curve is refused', any('bh' in p for p in case.spec_problems(bad)))
    check("magnetics other than 'linear' / 'saturating' is refused",
          any('magnetics' in p for p in case.spec_problems(dict(framed, magnetics='cubic'))))
    tmp = tempfile.mkdtemp(prefix='sat-case-')
    try:
        out = case.run_case(framed, tmp, corners=False)
        check('saturating case runs end to end', out.get('ok'), out.get('error'))
        c = out['cores']['electrical-steel']
        check('current grid tops out at 1.25 x the coldest corner current and holds the nominal current',
              abs(c['table']['currents_A'][-1] - 1.25 * 24.0 / min(out['winding']['R_corners'].values())) < 1e-9 and
              any(abs(i - 24.0 / out['winding']['R_ohm']) < 1e-9 for i in c['table']['currents_A']))
        back = fr.read_field_result(c['fieldResults'][0]['manifest'])
        check('field file: nonlinear solver label, the curve labels and region_id', back.get('ok') and
              back['manifest']['solver']['linearity'] == 'nonlinear-material' and
              any('pyleecan' in lb for lb in back['manifest']['labels']) and 'region_id' in back['arrays'],
              back.get('error'))
        check('saturation check reports region-mean B, not a knee verdict', c['saturation'].get('magnetics') ==
              'saturating' and not c['saturation']['provisional'] and c['saturation']['maxRegionMeanBT']['B_T'] > 0)
        check('summary labels say saturating', out['magnetics'] == 'saturating' and
              'saturating' in out['honesty_labels'][0])
        dl = c['derivedLoads']
        check('derived loads written at the field position (loads, maxwell, tractions), not fed back',
              len(dl) == 1 and dl[0]['ok'] and len(dl[0]['files']) == 3, dl)
        pc = dl[0].get('plungerForceCheck') or {}
        check('saturating: the transient\'s force at a solved node is the solved Maxwell force (%.3f vs %.3f N)'
              % (pc.get('maxwellShellN', 0), pc.get('virtualWorkTableN', 0)), pc and pc['relDiff'] < 1e-3, pc)
        check('saturating table carries force_N and the transient uses the Hermite co-energy',
              'force_N' in c['table'] or sa.magnetics_of(c['table']).method == 'hermite-maxwell')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
