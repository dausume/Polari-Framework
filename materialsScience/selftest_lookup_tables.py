"""mpe-8 selftest: lookup tables (field solve over positions -> lumped force) and their use by the 1-DOF motion engine.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_lookup_tables

Hand references (derived here):
  * Long solenoid, n = N/l turns per metre, partly filled by a rod of radius a, relative permeability mu_r, inserted
    a depth x. Inside the winding B = mu0 n I in air and mu_r mu0 n I in the rod, so the flux linkage grows by
    N mu0 n I (mu_r - 1) pi a^2 x / l per unit x:  dL/dx = mu0 n^2 (mu_r - 1) pi a^2  (independent of x deep inside).
    A finite coil of radius R_m gives the centre field factor l / sqrt(l^2 + 4 R_m^2) on the axis; the linkage of the
    rod section sees it once in B and once in the flux, so the reference is scaled by l^2 / (l^2 + 4 R_m^2).
    For mu_r near 1 the rod barely disturbs the field and this holds closely (1 %); at mu_r = 2 the rod's own
    demagnetisation lowers it a little more (2.5 % allowed).
  * Motion with a table force: constant F on mass M from rest -> q = F t^2 / (2 M); F = -k q -> q0 cos(sqrt(k/M) t).
  * Energy: a frictionless plunger pulled from x0 to x1 at constant current gains kinetic energy equal to the work
    of the force, integral F dx = 1/2 I^2 (L(x1) - L(x0)) (virtual work), checked against the motion engine's speed.
"""
import math

from materialsScience.engines.lookup_tables import solenoid_inductance_table

PASSED = FAILED = 0
MU0 = 4e-7 * math.pi
ELL, R, A, N = 0.2, 0.02, 0.01, 1000
C0 = 0.5 - ELL / 2
COIL = [{'r0': R, 'z0': C0, 'r1': R + 0.0005, 'z1': C0 + ELL}]


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def rod(mur):
    return [{'r0': 0.0, 'z0': C0 - 0.4, 'r1': A, 'z1': C0, 'mu_r': mur, 'moves': True}]


def reference(mur):
    n = N / ELL
    rm = R + 0.00025
    return MU0 * n * n * (mur - 1) * math.pi * A * A * ELL ** 2 / (ELL ** 2 + 4 * rm ** 2)


def main():
    from mech.custom.motion_engine import integrate
    # dL/dx = 4pi e-7 * 25e6 * 0.1 * pi 1e-4 = 9.8696e-4 H/m before the finite-coil factor (0.04 / 0.04164025 = 0.960609; R_m = 20.25 mm)
    check('reference dL/dx(mu_r 1.1) = 9.4808e-4 H/m (hand)', abs(reference(1.1) - 9.4808e-4) < 1e-7, reference(1.1))
    t11 = solenoid_inductance_table(0.2, 1.0, COIL, rod(1.1), [0.09, 0.10, 0.11], turns=N, current=1.0, refine=32)
    check('mu_r 1.1: table solves', t11['ok'], t11.get('error'))
    check('mu_r 1.1: dL/dx at mid-insertion within 1 % of the hand value',
          t11['ok'] and abs(t11['dLdx_H_m'][1] / reference(1.1) - 1) < 0.01, t11.get('dLdx_H_m'))
    t2 = solenoid_inductance_table(0.2, 1.0, COIL, rod(2.0), [0.09, 0.10, 0.11], turns=N, current=1.0, refine=32)
    check('mu_r 2: within 2.5 % (rod self-demagnetisation lowers it)',
          t2['ok'] and abs(t2['dLdx_H_m'][1] / reference(2.0) - 1) < 0.025, t2.get('dLdx_H_m'))
    check('mu_r 2: L rises with insertion (the plunger is pulled in, force > 0)',
          t2['ok'] and t2['inductance_H'][0] < t2['inductance_H'][1] < t2['inductance_H'][2] and
          all(f > 0 for f in t2['force_per_A2_N']))
    check('force per A^2 = 1/2 dL/dx; force at the solve current = that x I^2',
          t2['ok'] and all(abs(f - 0.5 * d) < 1e-15 for f, d in zip(t2['force_per_A2_N'], t2['dLdx_H_m'])))
    t2b = solenoid_inductance_table(0.2, 1.0, COIL, rod(2.0), [0.09, 0.10, 0.11], turns=N, current=3.0, refine=32)
    check('linear material: L does not depend on the current; the force scales as I^2 (x9)',
          t2b['ok'] and abs(t2b['inductance_H'][1] / t2['inductance_H'][1] - 1) < 1e-9 and
          abs(t2b['force_at_current_N'][1] / t2['force_at_current_N'][1] - 9) < 1e-6)
    check('force_table in motion-engine terms (mm, N/A^2, per current_squared)',
          t2['force_table']['q'] == [90.0, 100.0, 110.0] and t2['force_table']['per'] == 'current_squared')
    check('refuses fewer than 3 positions', not solenoid_inductance_table(0.2, 1, COIL, rod(2), [0, 0.1])['ok'])
    check('refuses non-increasing positions', not solenoid_inductance_table(0.2, 1, COIL, rod(2), [0, 0.2, 0.1])['ok'])
    check('refuses a table with no moving region', not solenoid_inductance_table(
        0.2, 1, COIL, [{'r0': 0, 'z0': 0, 'r1': A, 'z1': 0.1, 'mu_r': 2}], [0, 0.1, 0.2])['ok'])

    # --- the motion engine with a table force
    const = {'coord': 'linear', 'inertia': 1.0, 'limits': (0.0, 100.0),
             'force_table': {'q': [0.0, 100.0], 'value': [2.0, 2.0], 'per': 'none'}}
    out = integrate(const, {'kind': 'force', 'value': 0.0}, 0.1, 1e-4)
    check('constant table 2 N on 1 kg: q(0.1 s) = 10 mm (q = F t^2 / 2M)',
          abs(out['steps'][-1]['q'] - 10.0) < 1e-6, out['steps'][-1]['q'])
    cur = dict(const, force_table={'q': [0.0, 100.0], 'value': [0.5, 0.5], 'per': 'current_squared',
                                   'current': '2'})
    out = integrate(cur, {'kind': 'force', 'value': 0.0}, 0.1, 1e-4)
    check('per current_squared: 0.5 N/A^2 at 2 A = 2 N, same motion', abs(out['steps'][-1]['q'] - 10.0) < 1e-6)
    spring = {'coord': 'linear', 'inertia': 1.0, 'limits': (-20.0, 20.0), 'q0': 10.0,
              'force_table': {'q': [-20.0, 20.0], 'value': [2.0, -2.0], 'per': 'none'}}   # k = 100 N/m
    out = integrate(spring, {'kind': 'force', 'value': 0.0}, math.pi / 10, 1e-5)
    check('table F = -k q (k 100, M 1): half a period later q = -q0 within 0.5 %',
          abs(out['steps'][-1]['q'] + 10.0) < 0.05, out['steps'][-1]['q'])
    check('a table without limits is refused (no extrapolation)', _raises(lambda: integrate(
        dict(const, limits=None), {'kind': 'force', 'value': 0.0}, 0.01, 1e-3)))
    check('limits outside the table are refused', _raises(lambda: integrate(
        dict(const, limits=(0.0, 150.0)), {'kind': 'force', 'value': 0.0}, 0.01, 1e-3)))
    check('a table under a position drive is refused', _raises(lambda: integrate(
        const, {'kind': 'position', 'formula': 'time'}, 0.01, 1e-3)))

    # --- end to end: the FEM table drives the plunger; kinetic energy = 1/2 I^2 dL
    xs = [0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12]
    tab = solenoid_inductance_table(0.2, 1.0, COIL, rod(2.0), xs, turns=N, current=1.0, refine=24)
    current, mass = 5.0, 0.01
    model = {'coord': 'linear', 'inertia': mass, 'limits': (60.0, 120.0), 'q0': 60.0,
             'force_table': dict(tab['force_table'], current=str(current))}
    out = integrate(model, {'kind': 'force', 'value': 0.0}, 0.2, 1e-5)
    reached = [s for s in out['steps'] if s['q'] >= 110.0]
    check('plunger pulled in from 60 to past 110 mm', bool(reached), out['steps'][-1]['q'])
    if reached:
        s = reached[0]
        ke = 0.5 * mass * (s['q_dot'] * 1e-3) ** 2
        # work of the interpolated table from 60 mm to s.q (trapezoid over the tabulated force, exact for linear interp)
        q_end = s['q'] * 1e-3
        fs = [f * current ** 2 for f in tab['force_per_A2_N']]
        work = 0.0
        for i in range(len(xs) - 1):
            lo, hi = xs[i], min(xs[i + 1], q_end)
            if hi <= lo:
                break
            f_hi = fs[i] + (fs[i + 1] - fs[i]) * (hi - xs[i]) / (xs[i + 1] - xs[i])
            work += 0.5 * (fs[i] + f_hi) * (hi - lo)
        check('kinetic energy = work of the table force within 0.5 %', abs(ke / work - 1) < 0.005, (ke, work))
        # virtual work: the table's integral matches 1/2 I^2 (L(x1) - L(x0)) over the whole table within 3 %
        work_all = sum(0.5 * (fs[i] + fs[i + 1]) * (xs[i + 1] - xs[i]) for i in range(len(xs) - 1))
        dl = 0.5 * current ** 2 * (tab['inductance_H'][-1] - tab['inductance_H'][0])
        check('integral F dx over the table = 1/2 I^2 dL within 3 % (virtual work)', abs(work_all / dl - 1) < 0.03,
              (work_all, dl))
    # mesh cuts: the same edge in different float spellings must give one grid line, not a ~1e-18 m sliver (the
    # 2026-12-21 latch 2.5 / 5.5 mm failure: focus edge 0.010799999999999999 beside the rounded cut 0.0108)
    from materialsScience.engines import fem_engine as FE
    import numpy as np
    edge = float(np.nextafter(0.0108, 0.0))                 # 0.010799999999999999, as an r0 + t sum gives
    gx = FE._graded_axis(0.0, 0.25, [0.0025, 0.0108, edge], 0.0, edge, 1e-4, 0.01, 1.25)
    ux = FE._mesh_aligned_to_features_uniform(0.25, 0.3, [{'x0': 0.0025, 'x1': 0.0108, 'y0': 0.0, 'y1': 0.1},
                                                          {'x0': edge, 'x1': 0.02, 'y0': 0.0, 'y1': 0.1}], 8).p[0]
    gmin, umin = float(np.min(np.diff(gx))), float(np.min(np.diff(np.unique(ux))))
    check('graded mesh axis: near-duplicate cuts merged (no sliver below 1e-9 of the span)', gmin > 1e-9 * 0.25,
          gmin)
    check('uniform mesh axis: near-duplicate cuts merged', umin > 1e-9 * 0.25, umin)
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
