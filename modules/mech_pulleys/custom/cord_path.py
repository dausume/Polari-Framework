"""
@module mech_pulleys.custom.cord_path

Arc mpl (Dustin 2026-12-28: "a pulley system that adapts and stays a valid solution for each of the samples"). The
TAUT PATH of one cord over a row of round pulleys placed anywhere in space, and what it says about the cord there.

Each pulley is a circle (centre, axis, radius) the cord goes round one way (its sense about the axis). A taut cord
runs straight between two pulleys and meets each of them at right angles to its radius, travelling the pulley's way:
for every neighbouring pair that is two equations in two angles (where it leaves one, where it meets the next),
solved pair by pair (scipy fsolve from the in-line guess). Then:
  wrap    on a pulley = from where the cord meets it to where it leaves, the pulley's way round. A wrap that comes
          out negative means the straight cord would miss the pulley: it has LEFT it there (reported, never hidden).
  fleet   a span that is not in a pulley's plane leaves it at the fleet angle asin(|span . axis|), per pulley.
  ends    the first pulley is a drum and the last a terminal pulley: the cord is fixed to the rim at a set angle
          and lies on the rim from there to where it leaves (meets). That arc can be many turns; it is carried from
          pose to pose (cord_path.follow) so it never jumps a turn.
  length  spans + radius x wrap on every pulley. With both ends fixed it is the cord length the pose needs.
A point guide (an eyelet) is a pulley of radius 0: the cord passes through its centre.

Left out, stated: the cord's own thickness and stiffness, pulley groove shape, sag (no weight), friction (it sets
tension differences, not the path), cords crossing links or each other.

@consumers mech_pulleys.custom.pulley_system
"""
import math

import numpy as np
from scipy.optimize import fsolve


def frame(axis):
    """two unit vectors spanning the plane of a pulley with this axis, and the unit axis"""
    n = np.asarray(axis, float)
    n = n / np.linalg.norm(n)
    seed = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, seed)
    u = u / np.linalg.norm(u)
    return u, np.cross(n, u), n


def ready(pulleys):
    """[{c, axis, r, sense, fixed?}] with numpy vectors and in-plane frames"""
    out = []
    for P in pulleys:
        u, v, n = (P['u'], P['v'], P['n']) if 'u' in P else frame(P['axis'])    # a frame that turns with its link
        out.append(dict(c=np.asarray(P['c'], float), r=float(P['r']), sense=float(P.get('sense', 1.0)), u=u, v=v, n=n,
                        fixed=P.get('fixed')))
    return out


def _e(P, a):
    return math.cos(a) * P['u'] + math.sin(a) * P['v']


def _t(P, a):
    """the way the cord travels on the rim at angle a"""
    return P['sense'] * (-math.sin(a) * P['u'] + math.cos(a) * P['v'])


def _pt(P, a):
    return P['c'] + P['r'] * _e(P, a)


def _toward(P, d):
    """the rim angle at which the cord travels along d (projected into the pulley's plane)"""
    return math.atan2(float(d @ P['v']), float(d @ P['u'])) - P['sense'] * math.pi / 2


def _span(A, B, guess=None):
    """(leave angle on A, meet angle on B, ok) for the straight span from A to B"""
    c = B['c'] - A['c']
    a0, b0 = guess if guess is not None else (_toward(A, c), _toward(B, c))
    if A['r'] == 0 and B['r'] == 0:
        return a0, b0, True
    if A['r'] == 0 or B['r'] == 0:                # a point and a circle: the tangent is exact
        P, x, leaving = (B, A['c'], False) if A['r'] == 0 else (A, B['c'], True)
        q = x - P['c']
        qu, qv = float(q @ P['u']), float(q @ P['v'])
        rho = math.hypot(qu, qv)
        if rho <= P['r']:
            return a0, b0, False                  # the point is inside the pulley's rim: no tangent
        for ang in (math.atan2(qv, qu) + s * math.acos(P['r'] / rho) for s in (1, -1)):
            d = (x - _pt(P, ang)) if leaving else (_pt(P, ang) - x)
            if float(d @ _t(P, ang)) > 0:
                return (ang, b0, True) if leaving else (a0, ang, True)
        return a0, b0, False

    def f(x):
        d = _pt(B, x[1]) - _pt(A, x[0])
        return [float(d @ _e(A, x[0])) if A['r'] else x[0] - a0, float(d @ _e(B, x[1])) if B['r'] else x[1] - b0]
    x, _info, ier, _msg = fsolve(f, [a0, b0], full_output=True, xtol=1e-13)
    d = _pt(B, x[1]) - _pt(A, x[0])
    ok = ier == 1 and (A['r'] == 0 or float(d @ _t(A, x[0])) > 0) and (B['r'] == 0 or float(d @ _t(B, x[1])) > 0)
    return float(x[0]), float(x[1]), bool(ok)


def _near(x, ref):
    """x moved by whole turns to lie within half a turn of ref"""
    return x - 2 * math.pi * round((x - ref) / (2 * math.pi))


def solve(pulleys, prev=None):
    """the taut path over ready() pulleys. prev = the result at a nearby pose: its angles are the starting guess and
    the end arcs are kept on the same turn. -> dict(ok, length_m, pulleys [{wrap_rad, fleet_rad, left}], spans_m, ...)"""
    Ps, n = pulleys, len(pulleys)
    leave, meet, good = [None] * n, [None] * n, True
    for i in range(n - 1):
        A, B = Ps[i], Ps[i + 1]
        tries = [None]
        if prev:
            # the touch points of the pose before, two ways: as angles on the pulleys (right when a pulley turns
            # with its link) and as directions in space (right when a pulley turns under a cord that stays put)
            da, db = prev['leave_d'][i], prev['meet_d'][i + 1]
            tries = [(prev['leave'][i], prev['meet'][i + 1]),
                     (_near(math.atan2(float(da @ A['v']), float(da @ A['u'])), prev['leave'][i]),
                      _near(math.atan2(float(db @ B['v']), float(db @ B['u'])), prev['meet'][i + 1])), None]
        for g in tries:
            leave[i], meet[i + 1], ok = _span(A, B, g)
            if ok:
                break
        if ok and prev:                           # the same touch point, not one a whole turn away
            leave[i], meet[i + 1] = _near(leave[i], prev['leave'][i]), _near(meet[i + 1], prev['meet'][i + 1])
        good = good and ok
    out, spans, length = [], [], 0.0
    for i, P in enumerate(Ps):
        if i == 0:
            w = P['sense'] * (leave[0] - P['fixed'])
            w = _near(w, prev['pulleys'][0]['wrap_rad']) if prev else _near(w, math.pi)
        elif i == n - 1:
            w = P['sense'] * (P['fixed'] - meet[i])
            w = _near(w, prev['pulleys'][i]['wrap_rad']) if prev else _near(w, math.pi)
        else:
            w = P['sense'] * (leave[i] - meet[i])                            # followed from pose to pose, like the ends
            w = _near(w, prev['pulleys'][i]['wrap_rad']) if prev else _near(w, math.pi / 2)
        fleet = 0.0
        for a, j, b in ((leave[i], i + 1, meet[i + 1] if i < n - 1 else None), (meet[i], i - 1, leave[i - 1] if i else None)):
            if b is not None:
                d = _pt(Ps[j], b) - _pt(P, a)
                ln = float(np.linalg.norm(d))
                if ln > 1e-12:
                    fleet = max(fleet, math.asin(min(1.0, abs(float(d @ P['n'])) / ln)))
        left = bool(P['r'] > 0 and w < 0)
        out.append(dict(wrap_rad=float(w), fleet_rad=fleet, left=left))
        length += P['r'] * w
    for i in range(n - 1):
        s = float(np.linalg.norm(_pt(Ps[i + 1], meet[i + 1]) - _pt(Ps[i], leave[i])))
        spans.append(s)
        length += s
    return dict(ok=good, length_m=length, pulleys=out, spans_m=spans, leave=leave, meet=meet,
                leave_d=[None if a is None else _e(P, a) for P, a in zip(Ps, leave)],
                meet_d=[None if a is None else _e(P, a) for P, a in zip(Ps, meet)])
