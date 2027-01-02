"""
@module jig_generation.custom.fold_cover_bend

HOW A SOFT FOLDING COVER REALLY BENDS. fold_cover draws its folds as they should lie; here it is bent: a plane chain of thin beams that may turn as far as they like (corotational), without stress in the angle it is printed in, its
ends led round the joint from closed to open, resting on what lies inside (rest_r_mm) without friction. Says how far the plastic stretches, how far the cover bows out, and how hard it pulls on the joint.

Checked on a cantilever with a known answer (Bisshopp and Drucker 1945: P L2 / E I = 2 drops the tip 0.4935 L).
NOT in it: leaves that touch each other (told by leaves_come_near_mm), friction, the soft plastic creeping or getting stiffer and weaker, one leaf thicker than the next. Its ends are held stiffly, the worse case for the stretch. MODEL, NOT MEASURED.
"""
import math

import numpy as np

from jig_generation.custom import fold_cover as F
from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-foldbend-1'
TOL, PUSH = 1e-8, 5.0                                                                       # mm and rad; N a mm with which the band pushes back


def chain(X, EA, EI, led, steps, load=None, rest=None):
    """X: nodes n x 2. led: {number of a freedom (3 a node: x, y, turn): its way as a function of s from 0 to 1}. load: forces at s = 1. -> [(s, u, forces, pull in each beam, moments at its ends)]"""
    n = len(X)
    dX = np.diff(X, axis=0)
    L0, b0 = np.linalg.norm(dX, axis=1), np.arctan2(dX[:, 1], dX[:, 0])
    held = np.array(sorted(led))
    free = np.setdiff1d(np.arange(3 * n), held)
    wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi  # noqa: E731
    dofs = np.arange(n - 1)[:, None] * 3 + np.arange(6)
    u, out = np.zeros(3 * n), []

    def state(u):
        Y, turn = X + u.reshape(-1, 3)[:, :2], u[2::3]
        d = np.diff(Y, axis=0)
        L = np.linalg.norm(d, axis=1)
        c, s = d[:, 0] / L, d[:, 1] / L
        b = np.arctan2(d[:, 1], d[:, 0]) - b0
        t1, t2, k = wrap(turn[:-1] - b), wrap(turn[1:] - b), EI / L0
        N, M1, M2 = EA * (L - L0) / L0, k * (4 * t1 + 2 * t2), k * (2 * t1 + 4 * t2)
        o = np.zeros_like(c)
        r, z = np.stack([-c, -s, o, c, s, o], 1), np.stack([s, -c, o, -s, c, o], 1)
        B1, B2 = _ends(c, s, L)                                                            # a beam's end against its line: its own turn less the turn of the line
        fe = N[:, None] * r + M1[:, None] * B1 + M2[:, None] * B2
        X_ = lambda a, b: np.einsum('ei,ej->eij', a, b)  # noqa: E731
        w = lambda v: v[:, None, None]  # noqa: E731
        ke = w(EA / L0) * X_(r, r) + w(4 * k) * (X_(B1, B1) + X_(B2, B2)) + w(2 * k) * (X_(B1, B2) + X_(B2, B1)) + w(N / L) * X_(z, z) + w((M1 + M2) / L ** 2) * (X_(r, z) + X_(z, r))
        f, K = np.zeros(3 * n), np.zeros((3 * n, 3 * n))
        np.add.at(f, dofs, fe)
        np.add.at(K, (dofs[:, :, None].repeat(6, 2), dofs[:, None, :].repeat(6, 1)), ke)
        if rest:
            q = np.linalg.norm(Y, axis=1)
            for i in np.flatnonzero(q < rest):
                v, g, j = Y[i] / q[i], rest - q[i], slice(3 * i, 3 * i + 2)
                f[j] -= PUSH * g * v
                K[j, j] += PUSH * np.outer(v, v) - PUSH * g / q[i] * (np.eye(2) - np.outer(v, v))
        return K, f, N, np.stack([M1, M2], 1)
    def balance(u, s):
        """the shape at s out of the one before, or None"""
        u, way, first, soft = u.copy(), np.array([led[i](s) for i in held]), True, 1.0
        ahead = way - u[held]
        for it in range(80):
            K, f, N, M = state(u)
            rhs = ((load * s if load is not None else 0.0) - f)[free]
            if first:
                rhs = rhs - K[np.ix_(free, held)] @ ahead
            try:
                du = np.linalg.solve(K[np.ix_(free, free)], rhs)
            except np.linalg.LinAlgError:
                return None
            if not np.isfinite(du).all() or np.abs(du).max() > 1e3:
                return None
            soft = 1.0 if it < 12 else 0.5                                                  # a node that touches and lets go by turns is calmed by half steps
            u[free] += soft * du
            if first:
                u[held], first = way, False
            elif np.abs(du).max() < TOL:
                return u
        return None
    s, step = 0.0, 1.0 / steps
    while s < 1.0 - 1e-12:
        v = balance(u, min(1.0, s + step))
        if v is None:
            step /= 2
            if step < 1e-5:
                raise ArithmeticError('no balance found beyond %.3f of the way' % s)
            continue
        s, u = min(1.0, s + step), v
        step = min(1.0 / steps, step * 1.5)
        K, f, N, M = state(u)
        out.append((s, u.copy(), f, N, M))
    return out


def _ends(c, s, L):
    o, i = np.zeros_like(c), np.ones_like(c)
    return np.stack([-s / L, c / L, i, s / L, -c / L, o], 1), np.stack([-s / L, c / L, o, s / L, -c / L, i], 1)


def cantilever(n=40):
    """(drop, shortening) of the tip for P L2 / E I = 2; known: 0.4935 and 0.1606"""
    X = np.c_[np.linspace(0, 1, n + 1), np.zeros(n + 1)]
    P = np.zeros(3 * n + 3)
    P[-2] = 2.0
    u = chain(X, 1e6, 1.0, {i: (lambda s: 0.0) for i in range(3)}, 10, load=P)[-1][1]
    return u[-2], -u[-3]


def bend(k, E, m=6, steps=60):
    """E in N/mm2 -> rows from the printed angle to closed and to open: deg, stretch, r_min, r_max, moment_nmm round the joint, pull_n, line (the bent middle line)"""
    made = k['printed_deg']
    P = np.array(F.folds(k, made)[2])
    X = np.vstack([P[:1]] + [p + (q - p) * i / m for p, q in zip(P, P[1:]) for i in range(1, m + 1)])
    t, b, e = k['leaf_mm'], k['long_mm'], 3 * len(X) - 3
    EA, EI, out = E * t * b, E * b * t ** 3 / 12, []
    for end in (k['closed_deg'], k['open_deg']):
        D = math.radians(end - made)
        if abs(D) < 1e-6:
            continue
        x, y = X[-1]
        led = {0: lambda s: 0.0, 1: lambda s: 0.0, 2: lambda s: 0.0, e: lambda s: math.cos(D * s) * x - math.sin(D * s) * y - x, e + 1: lambda s: math.sin(D * s) * x + math.cos(D * s) * y - y, e + 2: lambda s: D * s}
        for s, u, f, N, M in chain(X, EA, EI, led, steps, rest=k['rest_r_mm'] + t / 2):
            Y = X + u.reshape(-1, 3)[:, :2]
            r = np.linalg.norm(Y, axis=1)
            out.append(dict(deg=made + math.degrees(D) * s, stretch=float((np.abs(M).max(1) / EI * t / 2 + np.abs(N) / EA).max()), r_min=float(r.min()), r_max=float(r.max()), moment_nmm=float(f[e + 2] + Y[-1, 0] * f[e + 1] - Y[-1, 1] * f[e]), pull_n=float(np.hypot(f[e], f[e + 1])), line=Y))
    return sorted(out, key=lambda q: q['deg'])


def near(Y, m, t):
    """least air between two leaves that share no fold (those that do meet there anyhow)"""
    A = [Y[i * m:(i + 1) * m + 1] for i in range((len(Y) - 1) // m)]
    return float(min(np.linalg.norm(a[:, None] - b[None], axis=2).min() for i, a in enumerate(A) for b in A[i + 2:])) - t


@read_only
def fold_cover_bend(manager=None, knobs_json='', stiffness_mpa='', material=''):
    """analysis jgn-fold-cover-bend"""
    from materialsScience.material_view import value
    a = F.fold_cover(manager, knobs_json=knobs_json, material=material)
    if not a['ok']:
        return a
    k = a['knobs']
    E = F._num(stiffness_mpa)
    if E is None:
        try:
            hit = value(manager, k['material'], 'youngsModulus')
        except KeyError:
            hit = None
        if not hit or not hit.get('value'):
            return dict(ok=False, error='nothing states the stiffness of %s: state stiffness_mpa' % k['material'])
        E = float(hit['value']) / 1e6
    try:
        R = bend(k, E)
    except (ArithmeticError, np.linalg.LinAlgError) as err:
        return dict(ok=False, error='%s: the cover snaps from one shape to another there, choose other sizes' % err)
    most = max(R, key=lambda q: q['stretch'])
    bow = max(R, key=lambda q: q['r_max'])
    air = min(near(q['line'], 6, k['leaf_mm']) for q in R[::5] + [R[0], R[-1]])
    drawn = max(F.folds(k, k[n])[1] for n in ('closed_deg', 'open_deg'))
    checks = dict(stays_in_place=dict(verdict='passes' if bow['r_max'] <= drawn + k['bow_most_mm'] else 'fails', reaches_r_mm=bow['r_max'], drawn_r_mm=drawn, at_deg=bow['deg']), leaves_apart=dict(verdict='passes' if air > 0 else 'fails', air_mm=air),
                  life=dict(verdict='unknown', stretch=most['stretch'], at_deg=most['deg'], why='how many such bends printed %s lasts is not stated anywhere; the lower the stretch, the more' % k['material']))
    return dict(ok=True, version=VERSION, verdict='fails' if 'fails' in [c['verdict'] for c in checks.values()] else 'unknown', checks=checks, stiffness_mpa=E, most_moment_on_the_joint_nmm=max(abs(q['moment_nmm']) for q in R), most_pull_n=max(q['pull_n'] for q in R), rests_at_r_mm=min(q['r_min'] for q in R),
                shapes=[dict({n: round(v, 4) for n, v in q.items() if n != 'line'}, line_mm=np.round(q['line'], 2).tolist()) for q in (R[0], min(R, key=lambda q: abs(q['deg'] - (k['closed_deg'] + k['open_deg']) / 2)), R[-1])], knobs=k,
                not_modelled=['leaves touching', 'friction on the band', 'creep and wear of the soft plastic', 'what a push from outside does'])
