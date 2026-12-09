"""Selftest for the two-node winding / case thermal network (engines/winding_thermal).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_winding_thermal

Hand references: Incropera Table A.4 air at 300 K / 400 K; the radial solution's mean by numerical quadrature and the
thin-shell slab limits (R_hot -> t / 2kA, R_mean -> t / 3kA); Maxwell's formula at its limits (phi = 0, equal phases,
perfect conductor (1 + phi) / (1 - phi)); concentric-cylinder conduction and black-body radiation; Churchill-Chu
laminar (eq. 9.27) vs all-Ra (eq. 9.26) forms within 8 %; energy balance at steady state; the
transient reaching the steady state; refusals.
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
    from scipy.integrate import quad
    from materialsScience.engines import winding_thermal as wt

    a3, a4 = wt.air(300.0), wt.air(400.0)
    # nu within 1.5 %: the table's density 1.1614 is 1.3 % below the ideal-gas value at 1 atm and 300 K (1.1766)
    check('air 300 K: mu 1.846e-5, k 0.0263, Pr 0.707 (1 %), nu 15.89e-6 (1.5 %) (Incropera A.4)',
          abs(a3['mu'] / 1.846e-5 - 1) < 0.01 and abs(a3['k'] / 0.0263 - 1) < 0.01 and
          abs(a3['nu'] / 15.89e-6 - 1) < 0.015 and abs(a3['Pr'] / 0.707 - 1) < 0.01, a3)
    check('air 400 K: k 0.0338, nu 26.41e-6 (Incropera A.4, 2 %)',
          abs(a4['k'] / 0.0338 - 1) < 0.02 and abs(a4['nu'] / 26.41e-6 - 1) < 0.02, a4)

    ri, ro, h, k = 0.012, 0.020, 0.06, 0.06
    rm, rh = wt.radial_winding_resistances(ri, ro, h, k)
    q = 1 / (math.pi * (ro * ro - ri * ri) * h)
    prof = lambda r: q / (4 * k) * (ro * ro - r * r) - q * ri * ri / (2 * k) * math.log(ro / r)
    mean = quad(lambda r: prof(r) * 2 * r, ri, ro)[0] / (ro * ro - ri * ri)
    check('radial winding: R_mean = quadrature of the profile (1e-10), R_hot = the inner-face value',
          abs(rm - mean) < 1e-10 * rm and abs(rh - prof(ri)) < 1e-12 * rh, (rm, mean, rh, prof(ri)))
    t = 1e-4
    rm2, rh2 = wt.radial_winding_resistances(0.05 - t, 0.05, h, k)
    a_o = 2 * math.pi * 0.05 * h
    check('thin shell: R_hot -> t / 2kA and R_mean -> t / 3kA (slab, heat out one face; 0.5 %)',
          abs(rh2 / (t / (2 * k * a_o)) - 1) < 5e-3 and abs(rm2 / (t / (3 * k * a_o)) - 1) < 5e-3, (rh2, rm2))

    check('Maxwell: phi = 0 gives the matrix; equal phases give that phase; perfect conductor (1+phi)/(1-phi)',
          abs(wt.maxwell_cylinders(0.03, 400, 0.0) - 0.03) < 1e-15 and
          abs(wt.maxwell_cylinders(0.2, 0.2, 0.5) - 0.2) < 1e-15 and
          abs(wt.maxwell_cylinders(1.0, 1e12, 0.4) - 1.4 / 0.6) < 1e-9)
    ke1 = wt.winding_conductivity(800, 5e-4, 5.35e-4, 0.008 * 0.06, a3['k'], 0.1)[0]
    ke4 = wt.winding_conductivity(800, 5e-4, 5.35e-4, 0.008 * 0.06, a3['k'], 0.4)[0]
    check('demo source claim: enamel k 0.1 -> 0.4 moves k_eff by under 3 %', abs(ke4 / ke1 - 1) < 0.03, (ke1, ke4))
    try:
        wt.winding_conductivity(5000, 5e-4, 5.35e-4, 0.008 * 0.06, a3['k'], 0.2)
        check('overfilled window refused', False)
    except ValueError:
        check('overfilled window refused', True)

    # vertical plate: laminar Churchill-Chu (9.27) below Ra 1e9; the all-Ra form (9.26) agrees within 8 % there
    ok = True
    for ra in (1e4, 1e5, 1e6, 1e7):
        allra = (0.825 + 0.387 * ra ** (1 / 6) / (1 + (0.492 / 0.71) ** (9 / 16)) ** (8 / 27)) ** 2
        ok &= abs(wt._nu_vertical(ra, 0.71) / allra - 1) < 0.08
    check('vertical plate: laminar Churchill-Chu within 8 % of the all-Ra form (Ra 1e4..1e7)', ok)
    w0, d0 = wt.convection_loss({'r_m': 0.028, 'h_m': 0.16}, 343.15, 293.15, 0.0)
    check('case at +50 K in still air: side h in the natural-convection range 3..10 W/m^2 K, no radiation at e = 0',
          3 < d0['h_side'] < 10 and d0['radiationW'] == 0, d0)
    w1, d1 = wt.convection_loss({'r_m': 0.028, 'h_m': 0.16}, 343.15, 293.15, 1.0)
    area = 2 * math.pi * 0.028 * 0.16 + 2 * math.pi * 0.028 ** 2
    check('radiation at e = 1 is sigma A (T^4 - Ta^4)',
          abs(d1['radiationW'] - wt.SIGMA * area * (343.15 ** 4 - 293.15 ** 4)) < 1e-12)

    win = {'r_inner_m': ri, 'r_outer_m': ro, 'height_m': h, 'z0_m': 0.40, 'turns': 800, 'wire_d_m': 5e-4,
           'wire_od_m': 5.35e-4, 'k_enamel_W_mK': 0.2, 'emissivity': 0.9}
    frame = [dict(r0=.022, z0=.32, r1=.028, z1=.48), dict(r0=0, z0=.46, r1=.022, z1=.48),
             dict(r0=0, z0=.4405, r1=.010, z1=.46), dict(r0=.0105, z0=.32, r1=.022, z1=.33)]
    net = wt.winding_network({'winding': win, 'case': {'rects': frame, 'material': 'aisi-1010', 'emissivity': 0.6}})
    check('gap conduction = ln(r2/r1) / (2 pi k h) for the 2 mm air gap (r 20 -> 22 mm)',
          abs(net.r_gap_cond - math.log(0.022 / 0.020) / (2 * math.pi * a3['k'] * h)) < 1e-12)
    blk = wt.winding_network({'winding': dict(win, emissivity=1.0),
                              'case': {'rects': frame, 'material': 'aisi-1010', 'emissivity': 1.0}})
    check('black gap surfaces: radiation factor = A1 (inner cylinder area)',
          abs(blk.gap_rad_factor - 2 * math.pi * ro * h) < 1e-15)
    vol = sum(math.pi * (f['r1'] ** 2 - f['r0'] ** 2) * (f['z1'] - f['z0']) for f in frame)
    check('case capacity = volume x rho cp (AISI 1010)', abs(net.c_c - vol * 7832 * 434) < 1e-9)
    p = 6.0
    st = net.steady(lambda tw: p, 293.15)
    loss = net.surface_loss(st['T_c'], 293.15)
    ts = net.surface_temp(st['T_w'], st['T_c'], 293.15)
    check('steady state: the case loses what the winding makes (1e-6 W)', abs(loss - p) < 1e-6, (loss, p))
    check('steady state: winding mean - surface = P R_mean, hot spot - surface = P R_hot (exact radial solution)',
          abs((st['T_w'] - ts) - p * net.r_w_mean) < 1e-6 and abs((st['T_hot'] - ts) - p * net.r_w_hot) < 1e-6)
    lr = wt.long_run(net, lambda tw: p, 293.15)
    check('transient from ambient reaches the steady state (within 0.5 K at 6 tau)',
          lr['ok'] and abs(lr['T_w'][-1] - st['T_w']) < 0.5 and abs(lr['T_c'][-1] - st['T_c']) < 0.5,
          (lr['T_w'][-1], st['T_w']))
    check('the transient never overshoots the steady state and the hot spot stays above the mean',
          max(lr['T_w']) <= st['T_w'] + 1e-6 and all(hh >= ww - 1e-9 for hh, ww in zip(lr['T_hot'], lr['T_w'])))
    run_away = net.steady(lambda tw: 2.0 * (tw - 250.0), 293.15)
    check('heat rising faster than any loss is refused as thermal runaway (no steady state)', run_away is None)
    op = wt.winding_network({'winding': win, 'case': None})
    so = op.steady(lambda tw: p, 293.15)
    check('open core: the winding surface loses what it makes', abs(op.surface_loss(
        op.surface_temp(so['T_w'], None, 293.15), 293.15) - p) < 1e-6)
    try:
        wt.winding_network({'winding': win, 'case': {'rects': frame, 'material': 'aisi-1010'}})
        check('no case emissivity: refused (no default)', False)
    except ValueError:
        check('no case emissivity: refused (no default)', True)
    check('gap Rayleigh number checked (2 mm air: conduction regime)', 'conduction' in net.gap_rayleigh_note)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
