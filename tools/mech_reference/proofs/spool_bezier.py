"""Spool disc curves as Bezier matrix equations evaluated by Polari's matrix_equation_executor.

Every control point is G @ K: a fixed coefficient matrix G times the knob vector
K = [R, T, t, r_b, c_o, c_bb, c_bt, 1]. So "changing the size" is changing K, and the matrices G say exactly which
control points move with which knob. Straight edges (chamfers, recess flanks) are cubic Beziers with collinear
control points (a degree-elevated line). Circular arcs (key fillets, wire groove, rib) are rational quadratic
Beziers, weight w = cos(delta/2), which are exact circles.

  PYTHONPATH=~/mech-app/framework python3 spool_bezier.py
"""
import json
import math
import os
import sys
from types import SimpleNamespace

import numpy as np
import sympy as sp

sys.path.insert(0, os.path.expanduser('~/mech-app/framework'))
from matrices.matrix_equation_executor import evaluate_equation  # noqa: E402

KN = ['R', 'T', 't', 'r_b', 'c_o', 'c_bb', 'c_bt', 'one']
VAL = dict(T=5.0, t=3.0, r_b=16.35, c_o=0.6, c_bb=0.6, c_bt=0.8, one=1.0)
MB3 = [[-1, 3, -3, 1], [3, -6, 3, 0], [-3, 3, 0, 0], [1, 0, 0, 0]]          # cubic Bernstein basis matrix


def kvec(R):
    return [R] + [VAL[k] for k in KN[1:]]


def lin(**coef):
    """a control-point coordinate as a coefficient row over K, e.g. lin(R=1, T=-1)."""
    return [coef.get(k, 0) for k in KN]


# The plain-angle half profile (r, z) at a key-free, groove-free angle, counter-clockwise.
# Each vertex = (r row, z row) over K. Read: P2 = (r_b + T, T - t) is "hub wall t, then a 45 deg flank of depth T-t".
VERTS = [
    ('bore bottom chamfer end', lin(r_b=1, c_bb=1), lin()),
    ('recess inner edge', lin(r_b=1, t=1), lin()),
    ('recess ceiling inner', lin(r_b=1, T=1), lin(T=1, t=-1)),
    ('recess ceiling outer', lin(R=1, T=-1), lin(T=1, t=-1)),
    ('recess outer edge', lin(R=1, t=-1), lin()),
    ('rim bottom chamfer start', lin(R=1, c_o=-1), lin()),
    ('rim bottom chamfer end', lin(R=1), lin(c_o=1)),
    ('rim top chamfer start', lin(R=1), lin(T=1, c_o=-1)),
    ('rim top chamfer end', lin(R=1, c_o=-1), lin(T=1)),
    ('bore top chamfer start', lin(r_b=1, c_bt=1), lin(T=1)),
    ('bore top chamfer end', lin(r_b=1), lin(T=1, c_bt=-1)),
    ('bore bottom chamfer start', lin(r_b=1), lin(c_bb=1)),
]


def segment_G(i):
    """G (4 control points x 2 coords x len(K)) of the cubic for edge i -> i+1 (collinear = exact line)."""
    a, b = VERTS[i], VERTS[(i + 1) % len(VERTS)]
    A, B = np.array([a[1], a[2]], float), np.array([b[1], b[2]], float)
    return np.stack([A, (2 * A + B) / 3, (A + 2 * B) / 3, B])


def cubic_row(name, G):
    return SimpleNamespace(
        name=name, latex=r'P(s)=[s^3\ s^2\ s\ 1]\,M_B\,(G K)',
        operation_json=json.dumps(dict(kind='expr', expr='np.stack([s**3, s**2, s, s*0+1], -1) @ MB @ (G @ K)')),
        operands_json=json.dumps(dict(s='s', K='K', MB=MB3, G=G.tolist())))


def rational_row(name, CP, w):
    """rational quadratic: exact circular arc when w = cos(half the arc angle)."""
    return SimpleNamespace(
        name=name, latex=r'P(s)=\frac{(1-s)^2P_0+2w s(1-s)P_1+s^2P_2}{(1-s)^2+2ws(1-s)+s^2}',
        operation_json=json.dumps(dict(kind='expr', expr=(
            'np.stack([(1-s)**2, 2*w*s*(1-s), s**2], -1) @ CP / '
            '((1-s)**2 + 2*w*s*(1-s) + s**2)[:, None]'))),
        operands_json=json.dumps(dict(s='s', CP=np.asarray(CP).tolist(), w=float(w))))


def arc_rational(c, p0, p2):
    """rational-quadratic control net for the circular arc centred c from p0 to p2 (< 180 deg)."""
    c, p0, p2 = (np.asarray(v, float) for v in (c, p0, p2))
    u0, u2 = p0 - c, p2 - c
    delta = math.acos(np.clip(u0 @ u2 / (np.linalg.norm(u0) * np.linalg.norm(u2)), -1, 1))
    bis = (u0 + u2) / np.linalg.norm(u0 + u2)
    p1 = c + bis * np.linalg.norm(u0) / math.cos(delta / 2)
    return [p0, p1, p2], math.cos(delta / 2), math.degrees(delta)


def profile_points(R, n=200):
    s = np.linspace(0, 1, n)
    K = np.array(kvec(R))
    pts = []
    for i in range(len(VERTS)):
        row = cubic_row('spool-profile-seg-%d' % i, segment_G(i))
        P = evaluate_equation(row, {'s': s, 'K': K})
        Py = (np.stack([s ** 3, s ** 2, s, s * 0 + 1], -1) @ np.array(MB3) @ (segment_G(i) @ K))   # parity leg
        assert np.allclose(P, Py), 'executor/python parity'
        pts.append(P)
    return np.concatenate(pts)


def symbolic_axisym_volume():
    """Pappus/Green over the polygon profile: V = 2 pi * integral r dA, exact in the knobs."""
    sym = sp.symbols(' '.join(KN[:-1]))
    env = dict(zip(KN[:-1], sym), one=1)
    P = [(sum(c * env[k] for c, k in zip(v[1], KN)), sum(c * env[k] for c, k in zip(v[2], KN))) for v in VERTS]
    # integral r dA over a polygon in (r, z): (1/6) sum (r_i + r_j)(r_i z_j - r_j z_i)
    I = sum((a[0] + b[0]) * (a[0] * b[1] - b[0] * a[1])
            for a, b in zip(P, P[1:] + P[:1])) / 6
    return sp.expand(2 * sp.pi * I), sym


def nearest_dist(pts, curve):
    d = np.sqrt(((pts[:, None, :] - curve[None, :, :]) ** 2).sum(-1))
    return d.min(1)


if __name__ == '__main__':
    scratch = '/tmp/claude-1000/-home-dausume/9e088d6e-22b0-466c-ae7c-2cb03890c497/scratchpad'
    print('1) plain-angle profile, 12 cubic Bezier rows, evaluated by matrix_equation_executor (parity asserted)')
    for D, flip in (('54', 0), ('60', 0), ('84', 1)):
        R = int(D) / 2
        cur = profile_points(R)
        o = json.load(open(os.path.join(scratch, 'disc%s.sec.json' % D)))
        best = None
        for p in o['cuts']['ax0']:
            for sgn in (1, -1):
                rz = np.array([(sgn * x, (5 - z) if flip else z) for x, y, z in p])
                if rz[:, 0].min() > 0:
                    best = rz
        dev = nearest_dist(best, cur)
        print('   D=%s: %d mesh vertices, max deviation %.3f mm, mean %.3f mm' % (D, len(best), dev.max(), dev.mean()))

    Vexpr, sym = symbolic_axisym_volume()
    Rs = sym[0]
    VR = sp.Poly(Vexpr.subs({s: VAL[str(s)] for s in sym[1:]}), Rs)
    print('\n2) axisymmetric body volume, exact from the Bezier control points (Pappus):')
    print('   V_axi(R) =', ' + '.join('%.4f R^%d' % (float(c), m[0]) for m, c in zip(VR.monoms(), VR.coeffs())))
    lin_coeff = sp.expand(Vexpr).coeff(Rs, 1)
    print('   linear-in-R coefficient, symbolic:', sp.simplify(lin_coeff))
    print('   ...its chamfer part: d/dc_o =', sp.simplify(sp.diff(lin_coeff, sym[4])), '-> the edge-chamfer correction'
          ' the D^2-only fit was missing')

    print('\n3) arcs as rational quadratic Beziers (exact circles), vs the mesh')
    d_c, rho, r_k, r_b, half = (16.35 + 13.35) / 2, 1.5, 13.35, 16.35, 20.0
    off = math.degrees(math.asin(rho / d_c))
    pol = lambda r, a: np.array([r * math.cos(math.radians(a)), r * math.sin(math.radians(a))])
    c1, c2 = pol(d_c, half - off), pol(d_c, half + off)
    flank_pt = pol(d_c * math.cos(math.radians(off)), half)
    (cp1, w1, a1), (cp2, w2, a2) = arc_rational(c1, pol(r_k, half - off), flank_pt), \
        arc_rational(c2, flank_pt, pol(r_b, half + off))
    s = np.linspace(0, 1, 400)
    fil = np.concatenate([evaluate_equation(rational_row('key-fillet-convex', cp1, w1), {'s': s}),
                          evaluate_equation(rational_row('key-fillet-concave', cp2, w2), {'s': s})])
    print('   key fillets: rho_f=1.5 centred on r=%.2f, arcs %.1f deg (w=%.4f) and %.1f deg (w=%.4f)' % (
        d_c, a1, w1, a2, w2))
    for D in ('54', '60', '84'):
        o = json.load(open(os.path.join(scratch, 'disc%s.z3.json' % D)))
        key = 'z3.00' if D != '84' else 'z2.00'
        bore = min(o['cuts'][key], key=lambda p: max(math.hypot(x, y) for x, y, _ in p))
        pts = []
        for x, y, _ in bore:                                         # fold every flank into the 0..90 local frame
            a = (math.degrees(math.atan2(y, x)) - 90 + 60) % 120 - 60
            if half - off <= abs(a) <= half + off:
                pts.append(pol(math.hypot(x, y), abs(a)))
        dev = nearest_dist(np.array(pts), fil)
        print('   D=%s: %d bore points on the 6 flanks, max deviation %.3f mm' % (D, len(pts), dev.max()))
    for name, rad, meas in (('wire groove rho_g=1', 1.0, {4.25: 1.316, 4.50: 1.731}),
                            ('rib rho_g+t=4', 4.0, {1.25: 2.752, 1.50: 3.830, 1.75: 4.718})):
        T = 5.0
        q1, wq, _ = arc_rational((0, T), (-rad, T), (0, T - rad))
        q2, _, _ = arc_rational((0, T), (0, T - rad), (rad, T))
        arc = np.concatenate([evaluate_equation(rational_row(name + ' a', q1, wq), {'s': s}),
                              evaluate_equation(rational_row(name + ' b', q2, wq), {'s': s})])
        out = []
        for z, m in meas.items():
            ys = arc[np.abs(arc[:, 1] - z) < 2e-3][:, 0]
            if len(ys) == 0:                                        # interpolate the crossing
                i = np.where(np.diff(np.sign(arc[:, 1] - z)))[0]
                ys = np.array([arc[j, 0] + (z - arc[j, 1]) * (arc[j + 1, 0] - arc[j, 0]) / (arc[j + 1, 1] - arc[j, 1])
                               for j in i])
            out.append('z=%.2f width %.3f vs mesh %.3f' % (z, ys.max() - ys.min(), m))
        print('   %s (two 90 deg arcs, w=%.4f): %s' % (name, wq, '; '.join(out)))
