"""mpe-9 selftest: the solenoid actuator transient (engines/solenoid_actuator), hand references derived here.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_actuator

  * Blocked plunger, voltage step: I = V/R (1 - exp(-t R/L)).
  * Ideal current drive, L = L0 + g x: F = 1/2 I^2 g constant -> x = F t^2 / (2m); seats after sqrt(2 m d / F).
  * Flat L(x): no force, no motion.
  * Energy: integral V I = integral I^2 R + [1/2 L I^2] + kinetic + spring + preload/external work + impact losses
    (closes to the solver tolerance; any missing term would show as a balance error of its size).
  * Back-EMF: while the plunger moves, I dL/dx v opposes the drive, so the current dips before the plunger seats.
  * Held coil, R = R0 (1 + alpha dT), voltage drive: dT = V^2 Rth / (R0 (1 + alpha dT))
    -> alpha dT^2 + dT - V^2 Rth / R0 = 0. V 12, R0 10, Rth 20, alpha 0.00393: dT = 171.89 K.
  * Duty cycle D, period << C_th R_th, electrical time constant << on time, alpha 0: mean dT = D V^2/R Rth = 144 K.
  * Winding: R = rho N 2 pi r_mean / (pi d^2/4): 500 turns, r 5..10 mm, d 0.5 mm -> 23.562 m, 2.0688 ohm.
  * Classical sheet eddy loss (pi d f B)^2 / (6 rho): 0.5 mm, 50 Hz, 1.5 T, rho 4.8e-7 -> 4819 W/m^3.
"""
import math

from materialsScience.engines import solenoid_actuator as sa

PASSED = FAILED = 0
LIN = {'positions_m': [0.0, 0.01, 0.02, 0.03], 'inductance_H': [0.10, 0.12, 0.14, 0.16]}   # dL/dx = 2 H/m


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def main():
    # --- circuit alone
    r = sa.simulate_actuator(LIN, {'R_ohm': 10.0}, {'fixed': True, 'x0_m': 0.01, 'x_min_m': 0.0, 'x_max_m': 0.03},
                             {'kind': 'voltage', 'value': 12.0}, 0.05, record_dt=1e-3)
    tau = 0.12 / 10.0
    worst = max(abs(s['current_A'] - 1.2 * (1 - math.exp(-s['t_s'] / tau))) for s in r['series'])
    check('blocked plunger: I = V/R (1 - e^-tR/L) within 1e-7 A', r['ok'] and worst < 1e-7, worst)
    check('blocked plunger: energy closes (rel < 1e-9)', r['summary']['balanceErrorRel'] < 1e-9,
          r['summary']['balanceErrorRel'])

    # --- force and motion
    r = sa.simulate_actuator(LIN, {'R_ohm': 10.0}, {'mass_kg': 0.1, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': 0.03},
                             {'kind': 'current', 'value': 1.0}, 0.05, record_dt=1e-3)
    s = r['series'][50]
    check('current drive, F = 1 N on 0.1 kg: x(0.05 s) = 12.5 mm', abs(s['q'] - 12.5) < 1e-6, s['q'])
    r = sa.simulate_actuator(LIN, {'R_ohm': 10.0}, {'mass_kg': 0.1, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': 0.03},
                             {'kind': 'current', 'value': 1.0}, 0.1, record_dt=1e-3)
    check('seats at sqrt(2 m d / F) = 77.46 ms with speed F t / m = 0.7746 m/s',
          abs(r['summary']['pullInTimeS'] - math.sqrt(0.006)) < 1e-6 and
          abs(r['summary']['impactSpeedMS'] - math.sqrt(0.006) * 10) < 1e-5, r['summary'])
    check('impact energy = 1/2 m v^2 = F d = 30 mJ', abs(r['summary']['impactEnergyJ'] - 0.03) < 1e-6)
    check('stays seated while the drive holds it (no "leaves seat")',
          not any(e['event'] == 'leaves seat' for e in r['events']))
    flat = {'positions_m': [0.0, 0.03], 'inductance_H': [0.1, 0.1]}
    r = sa.simulate_actuator(flat, {'R_ohm': 10.0}, {'mass_kg': 0.1, 'x0_m': 0.01, 'x_min_m': 0.0, 'x_max_m': 0.03},
                             {'kind': 'voltage', 'value': 12.0}, 0.05)
    check('flat L(x): no force, the plunger does not move', abs(r['summary']['finalPositionM'] - 0.01) < 1e-12)

    # --- voltage pull-in with spring, preload and load: energy and back-EMF
    plunger = {'mass_kg': 0.02, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': 0.03, 'spring_N_m': 10.0,
               'preload_N': 0.2, 'external_N': 0.1}
    r = sa.simulate_actuator(LIN, {'R_ohm': 10.0}, plunger, {'kind': 'voltage', 'value': 12.0, 'on_s': 0.2},
                             0.4, record_dt=1e-4)
    check('pull-in and release with spring + preload + load', r['ok'] and r['summary']['pullInTimeS'] and
          any(e['event'] == 'released' for e in r['events']), r.get('events'))
    check('energy closes with every term (rel < 1e-8)', r['summary']['balanceErrorRel'] < 1e-8,
          r['summary']['balanceErrorRel'])
    t_in = r['summary']['pullInTimeS']
    moving = [s for s in r['series'] if 0 < s['t_s'] < t_in]
    i_peak = max(moving, key=lambda s: s['current_A'])
    later = [s['current_A'] for s in moving if s['t_s'] > i_peak['t_s']]
    check('back-EMF: the current dips after it starts moving, before seating',
          later and min(later) < i_peak['current_A'] - 1e-3, (i_peak['current_A'], later and min(later)))
    check('series rows carry every state field', set(sa.STATE_FIELDS) <= set(r['series'][0]))

    # --- coil heating
    hold = {'mass_kg': 0.02, 'x0_m': 0.03, 'x_min_m': 0.0, 'x_max_m': 0.03}
    th = {'R_th_K_W': 20.0, 'C_th_J_K': 0.1, 'T_amb_K': 293.15}
    r = sa.simulate_actuator(LIN, {'R_ohm': 10.0, 'alpha': 0.00393, 't_ref': 293.15}, hold,
                             {'kind': 'voltage', 'value': 12.0}, 40.0, thermal=th)
    a = 0.00393
    dt_hand = (-1 + math.sqrt(1 + 4 * a * 288.0)) / (2 * a)
    check('held coil settles at dT = 171.89 K (quadratic, R rises with T)', abs(dt_hand - 171.89) < 0.01 and
          abs(r['summary']['finalTempK'] - 293.15 - dt_hand) < 0.01, (r['summary']['finalTempK'] - 293.15, dt_hand))
    check('voltage drive self-limits: final current V / R(T) = %.4f A' % (12 / (10 * (1 + a * dt_hand))),
          abs(r['summary']['finalCurrentA'] - 12 / (10 * (1 + a * dt_hand))) < 1e-5)
    small = {'positions_m': [0.0, 0.03], 'inductance_H': [1e-3, 1e-3]}
    r = sa.simulate_actuator(small, {'R_ohm': 10.0}, {'fixed': True, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': 0.03},
                             {'kind': 'voltage', 'value': 12.0, 'on_s': 0.05, 'period_s': 0.1}, 40.0, thermal=th,
                             record_dt=1e-3)
    last = [s['coil_T_K'] for s in r['series'] if s['t_s'] >= 39.9 - 1e-9]
    mean = sum(last) / len(last) - 293.15
    check('duty cycle 50 %: mean rise D V^2/R Rth = 144 K within 0.3 %', abs(mean / 144.0 - 1) < 0.003, mean)

    # --- winding, corners, eddy
    w = sa.coil_from_winding(500, 0.005, 0.010, 0.0005, wire_d_tol=0.00001)
    check('winding: 23.562 m of wire, R = 2.0688 ohm', abs(w['wire_length_m'] - 23.562) < 1e-3 and
          abs(w['R_ohm'] - 2.0688) < 1e-4, w)
    check('thin-wire corner R x (0.5/0.49)^2 = 2.1541 ohm', abs(w['R_corners']['thin'] - 2.1541) < 1e-4)
    cs = sa.corner_sweep(LIN, {'thin': 12.0, 'nominal': 10.0, 'thick': 8.5}, plunger,
                         {'kind': 'voltage', 'value': 12.0}, 0.2)
    check('corners: high-R coil pulls in slowest; band = (thick, thin)',
          cs['ok'] and cs['corners']['thin']['pullInTimeS'] > cs['corners']['nominal']['pullInTimeS'] >
          cs['corners']['thick']['pullInTimeS'] and cs['band']['pullInTimeS'] ==
          (cs['corners']['thick']['pullInTimeS'], cs['corners']['thin']['pullInTimeS']), cs.get('band'))
    p_si = sa.lamination_eddy_loss(0.0005, 4.8e-7, 1.5, 50.0)
    check('eddy loss 0.5 mm / 50 Hz / 1.5 T / 4.8e-7 ohm m = 4819 W/m^3', abs(p_si - 4819) < 1, p_si)
    check('a third of the resistivity -> three times the loss; half the thickness -> a quarter',
          abs(sa.lamination_eddy_loss(0.0005, 1.6e-7, 1.5, 50.0) / p_si - 3) < 1e-12 and
          abs(sa.lamination_eddy_loss(0.00025, 4.8e-7, 1.5, 50.0) / p_si - 0.25) < 1e-12)
    check('eddy loss refuses without a resistivity', _raises(lambda: sa.lamination_eddy_loss(0.0005, 0, 1.5, 50)))

    # --- refusals
    check('stops outside the table are refused', not sa.simulate_actuator(
        LIN, {'R_ohm': 1}, dict(plunger, x_max_m=0.05), {'kind': 'voltage', 'value': 1}, 0.01)['ok'])
    check('zero mass is refused', not sa.simulate_actuator(
        LIN, {'R_ohm': 1}, dict(plunger, mass_kg=0), {'kind': 'voltage', 'value': 1}, 0.01)['ok'])
    check('an unknown drive kind is refused', not sa.simulate_actuator(
        LIN, {'R_ohm': 1}, plunger, {'kind': 'pwm', 'value': 1}, 0.01)['ok'])

    # --- the chain: FEM table -> actuator
    from materialsScience.engines.lookup_tables import solenoid_inductance_table
    c0 = 0.4
    coil = [{'r0': 0.012, 'z0': c0, 'r1': 0.02, 'z1': c0 + 0.06}]
    rod = [{'r0': 0.0, 'z0': c0 - 0.08, 'r1': 0.01, 'z1': c0, 'mu_r': 1000.0, 'moves': True}]
    xs = [0.0, 0.01, 0.02, 0.03, 0.04]
    tab = solenoid_inductance_table(0.1, 1.0, coil, rod, xs, turns=800, current=1.0, refine=12)
    check('FEM table built (iron plunger entering the coil: L rises)', tab['ok'] and
          all(b > a for a, b in zip(tab['inductance_H'][:-1], tab['inductance_H'][1:])), tab.get('error'))
    r = sa.simulate_actuator(tab, {'R_ohm': 8.0}, {'mass_kg': 0.05, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': 0.04,
                                                   'spring_N_m': 20.0}, {'kind': 'voltage', 'value': 24.0}, 0.3)
    check('FEM-table actuator pulls in, energy closes (rel < 1e-8)', r['ok'] and r['summary']['pullInTimeS'] and
          r['summary']['balanceErrorRel'] < 1e-8, r.get('summary'))
    pb = r['summary']['peakBT']
    check('peak B scaled from the table to the run current (x3), and a knee warning when past 1.2 T',
          pb is not None and abs(pb - 3 * max(tab['peakB_T'])) < 1e-9 * max(1, pb) and
          ((pb > 1.2) == any('knee' in w for w in r['warnings'])), (pb, r['warnings']))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


def _raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
