"""Selftest: planar nonlinear magnetostatics (engines/fem_planar_magnetostatic_nl) on a C-core with an armature.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_planar_magnetostatic
"""
import math
import os
import tempfile
PASSED = FAILED = SKIPPED = 0
MU0 = 4e-7 * math.pi


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


C0, W, L, D, N = 0.08, 0.008, 0.04, 0.02, 200


def frame(gap, **m):
    regs = [dict(x0=C0, y0=C0, x1=C0 + W, y1=C0 + L, **m), dict(x0=C0 + W, y0=C0, x1=C0 + L, y1=C0 + W, **m),
            dict(x0=C0 + W, y0=C0 + L - W, x1=C0 + L, y1=C0 + L, **m),
            dict(x0=C0 + L + gap, y0=C0, x1=C0 + L + gap + W, y1=C0 + L, **m)]
    coils = [dict(x0=C0 + W, y0=C0 + W + 0.004, x1=C0 + W + 0.006, y1=C0 + L - W - 0.004, sign=1, turns=N),
             dict(x0=C0 - 0.006, y0=C0 + W + 0.004, x1=C0, y1=C0 + L - W - 0.004, sign=-1, turns=N)]
    return regs, coils


def main():
    global SKIPPED
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl as S
    g = 0.001
    regs, coils = frame(g, mu_r=1000.0)
    bad = S(0.2, 0.2, D, coils=coils[:1], regions=regs, current=1.0)
    check('an open coil (go side without its return) is refused', not bad['ok'] and 'close' in bad['error'])
    r = S(0.2, 0.2, D, coils=coils, regions=regs, current=1.0, refine=6, mesh_focus={'cell_m': 0.0005},
          force_bodies={'arm': [3]})
    check('linear: field energy = 1/2 lambda I (%.1e)' % abs(r['energyJ'] / (0.5 * r['fluxLinkageWb']) - 1),
          abs(r['energyJ'] / (0.5 * r['fluxLinkageWb']) - 1) < 1e-10)
    bg = MU0 * N / (2 * g + 4 * (L - W) / 1000.0)
    check('SANITY (not a reference): armature field %.4f T is 0-15 %% above the hand circuit estimate %.4f T (no '
          'fringing, guessed iron path; fringing at a 1 mm gap on 8 mm poles + leakage into the bar add flux)'
          % (r['regionMeanBT'][3], bg), 0 < r['regionMeanBT'][3] / bg - 1 < 0.15)
    dx = 1e-4
    lp = S(0.2, 0.2, D, coils=coils, regions=frame(g + dx, mu_r=1000.0)[0], current=1.0, refine=6,
           mesh_focus={'cell_m': 0.0005})['fluxLinkageWb']
    lm = S(0.2, 0.2, D, coils=coils, regions=frame(g - dx, mu_r=1000.0)[0], current=1.0, refine=6,
           mesh_focus={'cell_m': 0.0005})['fluxLinkageWb']
    fvw = 0.5 * (lp - lm) / (2 * dx)
    fx = r['bodyForceN']['arm'][0]
    check('Maxwell shell force %.4f N = virtual work %.4f N within 1.5 %% (both converge first order; 2026-12-06 '
          'extrapolated -1.846 / -1.858 N)' % (fx, fvw), fx < 0 and abs(fx - fvw) / abs(fvw) < 0.015)
    check('force pulls the armature toward the frame (-x) with ~no sideways part', fx < 0 and
          abs(r['bodyForceN']['arm'][1]) < 0.02 * abs(fx))
    from materialsScience.engines.bh_curves import stacked_curve
    rs = S(0.2, 0.2, D, coils=coils, regions=frame(g, bh='M400-50A')[0], current=10.0, refine=6,
           force_bodies={'arm': [3]})
    r1 = S(0.2, 0.2, D, coils=coils, regions=frame(g, bh='M400-50A')[0], current=1.0, refine=6,
           force_bodies={'arm': [3]})
    ratio = rs['bodyForceN']['arm'][0] / r1['bodyForceN']['arm'][0]
    check('M400-50A saturates: x10 current gives x%.0f force (< x100), peak B %.2f T' % (ratio, rs['peakBT']),
          rs['ok'] and ratio < 90 and rs['peakBT'] > 1.8)
    st = stacked_curve('M400-50A', 0.8, 'along')
    rl = S(0.2, 0.2, D, coils=coils, regions=frame(g, bh=st)[0], current=10.0, refine=6, force_bodies={'arm': [3]})
    check('an epoxy-laminated stack (SF 0.8, flux along the sheets) gives less force than solid at the same current',
          rl['ok'] and abs(rl['bodyForceN']['arm'][0]) < abs(rs['bodyForceN']['arm'][0]))
    from materialsScience.engines.cross_solver_planar import compare
    from materialsScience.engines.cross_solver_axisym import getdp_path
    if getdp_path():
        case = {'box': (0.2, 0.2), 'depth': D, 'current': 1.0, 'turns': N, 'coils': coils, 'regions': regs,
                'h_part': 0.0005}
        cmp_ = compare(case, tempfile.mkdtemp(prefix='planar-getdp-'), cells=(0.0005, 0.00025))
        check('GetDP cross-check (independent Gmsh mesh): flux linkage within %.2f %% < each solver\'s own mesh change'
              % (100 * cmp_.get('fluxRel', 1)), cmp_['ok'] and cmp_['fluxRel'] < 0.005 and
              cmp_['fluxRel'] < max(cmp_['meshChangeRel'].values()), cmp_)
    else:
        SKIPPED += 1
        print('SKIP GetDP cross-check (getdp not found)')
    print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
