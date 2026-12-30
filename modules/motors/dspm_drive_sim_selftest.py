"""selftest: motors.custom.dspm_drive_sim on an analytic linear hybrid (no FEM):
psi(phi, i) = L(phi) i + psi_0(phi),  psi_0 = -PSI cos(nr phi),  L = L0 + L1 cos(nr phi),  t_cog = TC sin(2 nr phi) + c.
With square current +-I in the reference windows the magnet torque averages 4 I PSI / pitch per phase and the
reluctance part cancels (L returns to its start over each window pair)."""
import math
import sys

import numpy as np

from motors.custom import dspm_drive_sim as D

n_bad = [0, 0]


def check(msg, ok):
    n_bad[0] += 1
    if not ok:
        n_bad[1] += 1
    print(('PASS: ' if ok else 'FAIL: ') + msg)


NR, PSI, L0, L1, TC, C0 = 4, 0.02, 5e-3, 2e-3, 0.004, 0.001
pitch = 2 * math.pi / NR
phis = np.linspace(0, pitch, 73)[:-1]
curs = np.linspace(-6.0, 6.0, 13)
psi = [[(L0 + L1 * math.cos(NR * p)) * i - PSI * math.cos(NR * p) for i in curs] for p in phis]
tcog = [TC * math.sin(2 * NR * p) + C0 for p in phis]
fm = D.PMFluxMap(phis, curs, psi, tcog, NR, kind='analytic')
w = fm.windows()
check('reference windows: i > 0 while the magnet flux rises (0 .. 45 deg for 4 rotor poles)',
      abs(w[0]) < 1e-9 and abs(math.degrees(w[1]) - 45.0) < 0.8)
check('the cogging mean is removed and reported', abs(fm.cogging_mean_removed_nm - C0) < 1e-9)
I = 2.0
r = D.simulate(fm, 1.0, 200.0, 300.0, 3, 0.0, 0.0, I, dt=2e-6, periods=3)
ideal = 3 * 4 * I * PSI / pitch
check('mean torque within 3 %% of the square-current ideal (%.5f vs %.5f N m)' % (r['T_mean_nm'], ideal),
      abs(r['T_mean_nm'] / ideal - 1) < 0.03)
check('energy closes (E_in = E_cu + W_mech + delta W_field): rel %.2e' % r['energy_closure_rel'],
      r['energy_closure_rel'] < 1e-3)
check('the run is periodic and stays inside the solved currents', r['periodic'] and r['out_of_domain'] == 0)
check('no back-EMF event below the bus (2.5 V peak vs 200 V)', r['emf_over_bus'] == 0)
r2 = D.simulate(fm, 1.0, 2.0, 300.0, 3, 0.0, 0.0, I, dt=2e-6, periods=3)
check('a magnet back-EMF above the bus is COUNTED (2.5 V peak vs 2 V)', r2['emf_over_bus'] > 0)
r3 = D.simulate(fm, 1.0, 200.0, 300.0, 3, 0.0, 45.0, I, dt=2e-6, periods=3)
check('turning off a full window early leaves only cogging-free zero mean (%.2e N m)' % r3['T_mean_nm'],
      abs(r3['T_mean_nm']) < 0.02 * ideal)
_, _, cv = D.converged(fm, 1.0, 200.0, 3000.0, 3, 5.0, 0.0, I, dt=2e-6, periods=3)
check('timestep convergence at 3000 rpm (torque %.2g %%, copper %.2g %%)' % (100 * cv['torque_rel'], 100 * cv['p_cu_rel']),
      cv['converged'])
print('%d/%d checks passed' % (n_bad[0] - n_bad[1], n_bad[0]))
sys.exit(1 if n_bad[1] else 0)
