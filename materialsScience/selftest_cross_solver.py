"""Selftest for the cross-solver validation (engines/cross_solver_axisym; plan W1, W2, W14).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_cross_solver

Hand references: the thick-solenoid on-axis formula against numerical integration of the loop field; our solver on
the shared Gmsh mesh against that formula; the saturating solver at very low current against the linear solver
(the Frohlich law's initial permeability). Cross-solver: dolfinx P1 on the SAME mesh with the same quadrature rule
must agree with scikit-fem P1 to rounding (same discretisation, independent code; measured 1e-14), linear and
saturated; dolfinx P2 converges to the exact on-axis field;
GetDP agrees within the discretisation estimate. An engine that is not installed is printed SKIP and counted
neither way.
"""
import math
import os
import tempfile

PASSED = FAILED = SKIPPED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def skip(label, why):
    global SKIPPED
    SKIPPED += 1
    print('SKIP', label, '(%s)' % why)


def main():
    from scipy.integrate import dblquad
    from materialsScience.engines import cross_solver_axisym as x
    c = x.CASES['air-solenoid']
    co = c['coil']
    j = c['turns'] / ((co['r1'] - co['r0']) * (co['z1'] - co['z0']))
    ok = True
    for z in (0.43, 0.40, 0.50):
        num = dblquad(lambda r, zz: x.MU0 * j * r * r / (2 * (r * r + (z - zz) ** 2) ** 1.5), co['z0'], co['z1'],
                      co['r0'], co['r1'], epsabs=1e-15, epsrel=1e-12)[0]
        ok &= abs(x.thick_solenoid_axis_bz(z, co, c['turns'], 1.0) / num - 1) < 1e-10
    check('thick-solenoid on-axis formula = integral of the loop field (1e-10, centre, end, outside)', ok)
    try:
        import gmsh  # noqa: F401
    except ImportError as e:
        skip('everything on the shared mesh', 'gmsh not installed: %s' % e)
        print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
        return FAILED == 0
    tmp = tempfile.mkdtemp(prefix='cross-solver-')
    m = x.gmsh_mesh(c, 2e-3, os.path.join(tmp, 'air.msh'))
    import meshio
    mm = meshio.read(m['path'])
    tags = set()
    for blk, data in zip(mm.cells, mm.cell_data.get('gmsh:physical', [])):
        tags |= set(int(v) for v in data)
    check('Gmsh mesh carries the named groups (air 1, coil 2, axis 10, box 11)', {1, 2, 10, 11} <= tags, tags)
    sk = x.solve_skfem(c, m['path'])
    ex = x.thick_solenoid_axis_bz(0.43, co, c['turns'], 1.0)
    check('scikit-fem on the shared mesh: centre B_z within 0.3 %% of exact (h = 2 mm: %.2e)'
          % abs(sk['probe_Bz_T'][1] / ex - 1), sk['ok'] and abs(sk['probe_Bz_T'][1] / ex - 1) < 3e-3)
    ci, cf = x.CASES['iron-plunger'], x.CASES['iron-frohlich']
    mi = x.gmsh_mesh(ci, 2e-3, os.path.join(tmp, 'iron.msh'))
    lin = x.solve_skfem(ci, mi['path'])
    low = x.solve_skfem(cf, mi['path'], current=cf['current'] * cf['low_current_factor'])
    check('saturating solver at 1e-6 x current = linear solver at mu_ri (lambda, 1e-6)',
          abs(low['lambda_Wb_per_A'] / lin['lambda_Wb_per_A'] - 1) < 1e-6,
          (low['lambda_Wb_per_A'], lin['lambda_Wb_per_A']))
    sat = x.solve_skfem(cf, mi['path'])
    check('at the case current the plunger saturates (mean |B| > 1.5 T) and lambda per A drops > 10 %',
          sat['regionMeanBT'][0] > 1.5 and sat['lambda_Wb_per_A'] < 0.9 * lin['lambda_Wb_per_A'],
          (sat['regionMeanBT'], sat['lambda_Wb_per_A']))

    have, why = x.dolfinx_available()
    if not have:
        skip('dolfinx cross-checks (W2)', why)
    else:
        worst = 0.0
        for case, path, cur, ref in ((c, m['path'], None, sk), (ci, mi['path'], None, lin), (cf, mi['path'], None, sat)):
            d = x.solve_dolfinx(case, path, degree=1, current=cur, quad=2)
            if not d.get('ok'):
                check('dolfinx P1 runs', False, d.get('error'))
                continue
            worst = max(worst, abs(d['lambda_Wb_per_A'] / ref['lambda_Wb_per_A'] - 1),
                        max(abs(a / b - 1) for a, b in zip(d['probe_Bz_T'], ref['probe_Bz_T'])))
        check('dolfinx P1 = scikit-fem P1 on the same mesh and quadrature rule, air / linear iron / saturated iron '
              '(identical discretisation, independent code: 1e-11; worst %.1e)' % worst, worst < 1e-11)
        d2 = x.solve_dolfinx(c, m['path'], degree=2)
        check('dolfinx P2: centre B_z within 0.05 %% of exact (%.1e)' % abs(d2['probe_Bz_T'][1] / ex - 1),
              d2.get('ok') and abs(d2['probe_Bz_T'][1] / ex - 1) < 5e-4, d2.get('error'))
    exe = x.getdp_path()
    if not exe:
        skip('GetDP cross-checks (W14)', 'getdp not found')
    else:
        g = x.solve_getdp(c, m['path'])
        check('GetDP runs on the shared mesh', g.get('ok'), g.get('error'))
        if g.get('ok'):
            check('GetDP integration convention measured on the coil volume (scale 1 or 2 pi)',
                  min(abs(g['jacobianScale'] - 1), abs(g['jacobianScale'] - 2 * math.pi)) < 1e-6, g['jacobianScale'])
            check('GetDP: centre B_z within 0.3 %% of exact (%.1e)' % abs(g['probe_Bz_T'][1] / ex - 1),
                  abs(g['probe_Bz_T'][1] / ex - 1) < 3e-3)
            check('GetDP: lambda (flux) = 2 W / I^2 (energy) (1e-6)',
                  abs(g['lambda_Wb_per_A'] / g['energyInductanceH'] - 1) < 1e-6)
            check('GetDP vs scikit-fem lambda within 1 %% on the same mesh (%.1e)'
                  % abs(g['lambda_Wb_per_A'] / sk['lambda_Wb_per_A'] - 1),
                  abs(g['lambda_Wb_per_A'] / sk['lambda_Wb_per_A'] - 1) < 0.01)
    print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
