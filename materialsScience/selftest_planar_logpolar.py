"""
@module materialsScience.selftest_planar_logpolar

Selftest of the radial-machine mode of fem_planar_magnetostatic_nl (arc srx, 2026-12-22): coords='log-polar'
(x = ln(r / r_ref), y = theta), periodic_y, magnets and the Arkkio air-gap torque.
  1. a 2-pole radially magnetised ferrite ring (Br 0.4 T, recoil mu_r 1.05) between iron rings: the mid-gap B r at a
     pole centre against the 1-D analytic circuit for B = C / r (C = Br (r2 - r1) / mu_r / (ln(r2/r1)/mu_r +
     ln(r3/r2))); fringing and the finite iron mu make up the small rest
  2. rotating the whole magnet pattern (periodic theta) leaves the energy unchanged
  3. linear materials: field energy = psi I / 2
  4. a salient 2-pole rotor in a 2-pole stator: Arkkio band torque against the central difference of the energy
     (linear, fixed current: co-energy = energy) - remeshing moves grid lines with the rotor, so the difference
     carries mesh noise; it closes as the gap is refined
  5. refusals: no r_ref, the cartesian body force in log-polar; a band in cartesian gives a force, not a torque
     (srx-4: its sign and size are checked against energy in motors.dspm_selftest, the axial DSPM)
Run from polari-framework/: PYTHONPATH=.:modules python3 -m materialsScience.selftest_planar_logpolar
"""
import math
import sys

from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl as S

TWO = 2 * math.pi
RREF = 2e-3
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s %s %s' % ('PASS' if cond else 'FAIL', label, extra))


def X(r):
    return math.log(r / RREF)


def wrap(y0, y1):
    y0 %= TWO
    y1 = y0 + (y1 - y0) if y1 > y0 else y1
    return [(y0, y1)] if y1 <= TWO else [(y0, TWO), (0.0, y1 - TWO)]


def ring(shift=0.0, refine=10):
    regions = [dict(x0=0, y0=0, x1=X(10e-3), y1=TWO, mu_r=1e4), dict(x0=X(13e-3), y0=0, x1=X(20e-3), y1=TWO, mu_r=1e4)]
    mags = []
    for c, sgn in ((math.pi, 1), (0.0, -1)):
        lo = c - math.pi / 2 + shift
        for a, b in wrap(lo % TWO, lo % TWO + math.pi):
            mags.append(dict(x0=X(10e-3), x1=X(12e-3), y0=a, y1=b, br_x=sgn * 0.4, br_y=0.0, mu_r=1.05))
    return S(X(24e-3), TWO, 0.01, regions=regions, magnets=mags, refine=refine, coords='log-polar', r_ref=RREF,
             periodic_y=True, include_field=True)


print('== 1. ferrite ring vs the analytic circuit ==')
import numpy as np  # noqa: E402
r = ring()
F = r['field']
P, T, B = np.array(F['points']), np.array(F['triangles']), np.array(F['B_xy_cell'])
c = P[T].mean(axis=1)
C = 0.4 * (12e-3 - 10e-3) / 1.05 / (math.log(12 / 10.0) / 1.05 + math.log(13 / 12.0))
sel = (c[:, 0] > X(12e-3)) & (c[:, 0] < X(13e-3)) & (np.abs(c[:, 1] - math.pi) < 0.1)
ratio = float((B[sel, 0] * RREF * np.exp(c[sel, 0])).mean() / C)
check('mid-gap B r at the pole centre within 0.5 % of the analytic C (B = C / r)', r['ok'] and abs(ratio - 1) < 0.005,
      'ratio %.5f' % ratio)
check('the field there is radial (B_theta ~ 0 at the pole centre)', abs(float(B[sel, 1].mean())) < 1e-6)

print('== 2. rotation (periodic theta) ==')
e0 = r['energyJ']
d = [abs(ring(shift=s)['energyJ'] / e0 - 1) for s in (0.3, 1.1)]
check('rotating the magnet pattern by 0.3 and 1.1 rad changes the energy < 0.1 %', max(d) < 1e-3, d)


def salient(th, refine=40, ng=8, current=5.0):
    reg = [dict(x0=X(10e-3) + (X(10.5e-3) - X(10e-3)) * k / ng, x1=X(10e-3) + (X(10.5e-3) - X(10e-3)) * (k + 1) / ng,
                y0=0, y1=TWO, mu_r=1.0) for k in range(ng)]
    reg.append(dict(x0=0, y0=0, x1=X(8e-3), y1=TWO, mu_r=2000.0))
    for cc in (th, th + math.pi):
        for a, b in wrap((cc - math.pi / 6) % TWO, (cc - math.pi / 6) % TWO + math.pi / 3):
            reg.append(dict(x0=X(8e-3), x1=X(10e-3), y0=a, y1=b, mu_r=2000.0))
    for cc in (math.pi / 2, 3 * math.pi / 2):
        reg.append(dict(x0=X(10.5e-3), x1=X(16e-3), y0=cc - math.pi / 6, y1=cc + math.pi / 6, mu_r=2000.0))
    reg.append(dict(x0=X(16e-3), x1=X(20e-3), y0=0, y1=TWO, mu_r=2000.0))
    span = 2 * math.pi / 3 - 0.1
    coils = [dict(x0=X(10.6e-3), x1=X(15.8e-3), y0=2 * math.pi / 3 + 0.05, y1=4 * math.pi / 3 - 0.05, sign=1,
                  turns=100)]
    coils += [dict(x0=X(10.6e-3), x1=X(15.8e-3), y0=a, y1=b, sign=-1, turns=100 * (b - a) / span)
              for a, b in ((0.0, math.pi / 3 - 0.05), (5 * math.pi / 3 + 0.05, TWO))]
    return S(X(22e-3), TWO, 0.02, coils=coils, regions=reg, current=current, refine=refine, coords='log-polar',
             r_ref=RREF, periodic_y=True, torque_band=(X(10e-3) + 1e-9, X(10.5e-3) - 1e-9))


print('== 3 / 4. linear energy and torque ==')
th, dth = math.pi / 2 - 0.4, 0.01
r0, rp, rm = salient(th), salient(th + dth), salient(th - dth)
check('linear: field energy = psi I / 2 (1e-9)', abs(r0['energyJ'] / (0.5 * r0['fluxLinkageWb'] * 5.0) - 1) < 1e-9)
t_fd = (rp['energyJ'] - rm['energyJ']) / (2 * dth)
check('Arkkio band torque within 6 % of dW/dtheta at refine 40 / 8 gap layers (1.5 % at refine 80, measured '
      '2026-12-22), same sign: the rotor is pulled towards alignment',
      r0['torqueNm'] > 0 and t_fd > 0 and abs(r0['torqueNm'] / t_fd - 1) < 0.06,
      'Arkkio %.5g, dW/dth %.5g' % (r0['torqueNm'], t_fd))

print('== 6. saturating iron: log-polar at large radius = cartesian (curvature -> 0) ==')


def strip(polar, I):
    # a periodic strip: iron yoke + gap + iron, coil pair driving flux across the gap, M400-50A; r0 = 2 m
    r0, L = 2.0, 0.06                        # strip length along theta (m of arc)
    def xs(s0, s1):                          # radial metres from r0 -> x
        return (math.log((r0 + s0) / r0), math.log((r0 + s1) / r0)) if polar else (s0, s1)
    def ys(a, b):
        return (a / r0, b / r0) if polar else (a, b)
    reg, coils = [], []
    for (s0, s1), (a, b) in (((0.0, 0.01), (0.0, L)), ((0.0105, 0.02), (0.0, L))):
        (x0, x1), (y0, y1) = xs(s0, s1), ys(a, b)
        reg.append(dict(x0=x0, x1=x1, y0=y0, y1=y1, bh='M400-50A'))
    for (s0, s1), (a, b), sg in (((0.002, 0.008), (0.005, 0.015), 1), ((0.002, 0.008), (0.035, 0.045), -1)):
        (x0, x1), (y0, y1) = xs(s0, s1), ys(a, b)
        coils.append(dict(x0=x0, x1=x1, y0=y0, y1=y1, sign=sg, turns=200))
    W = xs(0.0, 0.03)[1]
    H = ys(0.0, L)[1]
    kw = dict(coords='log-polar', r_ref=r0) if polar else {}
    return S(W, H, 0.01, coils=coils, regions=reg, current=I, refine=24, periodic_y=True, **kw)


for I in (1.0, 20.0):
    a, b = strip(False, I), strip(True, I)
    check('I = %g A: flux linkage log-polar vs cartesian within 1 %% (peak B %.2f T)' % (I, a.get('peakBT', 0)),
          a['ok'] and b['ok'] and abs(b['fluxLinkageWb'] / a['fluxLinkageWb'] - 1) < 0.01,
          '%.6g vs %.6g' % (b.get('fluxLinkageWb', 0), a.get('fluxLinkageWb', 0)))

print('== 5. refusals ==')
check('log-polar without r_ref is refused', not S(1, 1, 1, coils=[dict(x0=.1, y0=.1, x1=.2, y1=.2, sign=1),
                                                                  dict(x0=.5, y0=.5, x1=.6, y1=.6, sign=-1)],
                                                     coords='log-polar')['ok'])
check('the cartesian Maxwell-shell force is refused in log-polar',
      not S(1, 1, 1, coils=[dict(x0=.1, y0=.1, x1=.2, y1=.2, sign=1), dict(x0=.5, y0=.5, x1=.6, y1=.6, sign=-1)],
            coords='log-polar', r_ref=1e-3, force_bodies={'b': [0]})['ok'])
_cb = S(1, 1, 1, coils=[dict(x0=.1, y0=.1, x1=.2, y1=.2, sign=1), dict(x0=.5, y0=.5, x1=.6, y1=.6, sign=-1)],
        torque_band=(0.3, 0.4))
check('a band in cartesian (srx-4) gives the band FORCE along y (bandForceN), never a torque',
      _cb['ok'] and _cb['torqueNm'] is None and _cb['bandForceN'] is not None)

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
