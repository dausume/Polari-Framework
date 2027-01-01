"""
@module shelving.custom.sway

DOES A TALL SHELF LEAN OVER SIDEWAYS (Dustin 2026-12-31, the size ladder). A shelf with a back is held by that sheet; one of bars, angles or wire only by its corners. Its own load, leaning with it, pushes it farther: past a
certain load it falls by itself, without a push.

  buckles(f)            f = dict(e, h [level of each row of cross pieces and of each place a load comes in, from 0], lines [dict(x, i (all posts of this line together), n [N coming in at each level])],
                        beams [dict(level, i (all beams of it together), joints (how many share one end))], corner: N m a radian of ONE joint, or None = as stiff as if grown together)
                        -> how many times its load the frame bears before it leans over. A plane frame, each post one beam between two levels, with the load's own pull in its stiffness (Euler). Its lowest points stand
                        still and may turn
  corner_needed(f)      N m a radian every joint must have so that it bears SAFE times its load; None where stiff joints would not do either
  topples(kg, wide, high)  N at the top edge that tip it over sideways, all drawers in

SAFE = 10: the usual limit above which leaning need not be reckoned with (EN 1993-1-1, 5.2.1(3)). No joint of ours has been measured, so the answer is what is ASKED of a corner, never that it holds.
NOT here: the play of bolts and nuts, posts twisting (angles do), rails that help across. mm, N, kg, MPa; pure.
"""
import math

import numpy as np

SAFE = 10.0
STIFF = 1e12


def _beam(e, i, long_, spring):
    """bending stiffness of a beam between two turning ends, a spring (N mm a radian) at each: rows and columns (turn left, turn right); its middle line stays level"""
    k = e * i / long_
    a, b, c = 4.0 * k, 2.0 * k, spring
    inner = np.array([[a + c, b], [b, a + c]])
    return c * np.eye(2) - c * c * np.linalg.inv(inner)


def buckles(f):
    h, lines, beams, e = f['h'], f['lines'], f['beams'], f['e']
    if sorted(h) != list(h) or len(set(h)) != len(h) or h[0] != 0 or any(len(q['n']) != len(h) for q in lines) or any(not 0 <= b['level'] < len(h) for b in beams):
        raise ValueError('sway: levels rise from 0, every line states a load for each, a beam lies on one of them')
    nl, nh = len(lines), len(h)
    # one shift a level (the cross pieces and drawers keep the lines apart as they are) where a beam ties the lines, else one a line; one turn a node
    tied = {b['level'] for b in beams} | {0}
    shift, count = {}, 0
    for j in range(nh):
        for k in range(nl):
            if j == 0:
                shift[k, j] = None
            elif j in tied and k:
                shift[k, j] = shift[0, j]
            else:
                shift[k, j] = count
                count += 1
    turn = {(k, j): count + k * nh + j for k in range(nl) for j in range(nh)}
    size = count + nl * nh
    K, G = np.zeros((size, size)), np.zeros((size, size))
    for k, q in enumerate(lines):
        for j in range(nh - 1):
            s, p = h[j + 1] - h[j], sum(q['n'][j + 1:])
            c = e * q['i'] / s ** 3
            ke = c * np.array([[12, 6 * s, -12, 6 * s], [6 * s, 4 * s * s, -6 * s, 2 * s * s], [-12, -6 * s, 12, -6 * s], [6 * s, 2 * s * s, -6 * s, 4 * s * s]])
            ge = p / (30.0 * s) * np.array([[36, 3 * s, -36, 3 * s], [3 * s, 4 * s * s, -3 * s, -s * s], [-36, -3 * s, 36, -3 * s], [3 * s, -s * s, -3 * s, 4 * s * s]])
            at = [shift[k, j], turn[k, j], shift[k, j + 1], turn[k, j + 1]]
            for a in range(4):
                for b in range(4):
                    if at[a] is not None and at[b] is not None:
                        K[at[a], at[b]] += ke[a, b]
                        G[at[a], at[b]] += ge[a, b]
    corner = STIFF if f['corner'] is None else f['corner'] * 1e3
    for b in beams:
        for k in range(nl - 1):
            m = _beam(e, b['i'], lines[k + 1]['x'] - lines[k]['x'], corner * b['joints'])
            at = [turn[k, b['level']], turn[k + 1, b['level']]]
            for u in range(2):
                for v in range(2):
                    K[at[u], at[v]] += m[u, v]
    try:
        low = np.linalg.cholesky(K)
    except np.linalg.LinAlgError:
        return 0.0
    inv = np.linalg.inv(low)
    top = np.linalg.eigvalsh(inv @ G @ inv.T)[-1]
    return math.inf if top <= 0 else float(1.0 / top)


def corner_needed(f):
    if buckles(dict(f, corner=None)) < SAFE:
        return None
    lo, hi = 1e-4, 1e9
    while hi / lo > 1.001:
        mid = math.sqrt(lo * hi)
        lo, hi = (lo, mid) if buckles(dict(f, corner=mid)) >= SAFE else (mid, hi)
    return hi


def topples(kg, wide, high):
    return 9.80665 * kg * wide / 2.0 / high


def _lines(cols, pitch, i, loads):
    """columns side by side: a drawer's weight goes half to the line at its left, half to that at its right. loads: of one drawer at each level"""
    return [dict(x=k * pitch, i=i[k], n=[p * ((k > 0) + (k < cols)) / 2.0 for p in loads]) for k in range(cols + 1)]


def bars(d, each_n, sec, e):
    """the two frames of a bar_unit design: across (cross bars at every level) and front to back (rails at every drawer)"""
    g, z = d['given'], [v - d['levels'][0] for v in d['levels']]
    nc, nd, i = int(g['columns']), int(g['drawers']), min(sec['ixx_mm4'], sec['iyy_mm4'])
    loads = [each_n] * nd + [0.0]
    across = dict(e=e, h=z, lines=_lines(nc, d['col'], [2 * i] * (nc + 1), loads), beams=[dict(level=j, i=2 * i, joints=2) for j in range(nd + 1)], corner=None)
    n, deep = nc + 1, d['depth'] - g['bar']
    along = dict(e=e, h=z, lines=[dict(x=x, i=n * i, n=[p * nc / 2.0 for p in loads]) for x in (0.0, deep)], beams=[dict(level=j, i=2 * nc * i, joints=2 * nc) for j in range(nd)], corner=None)
    return dict(sideways=across, forward=along)


def angles(d, each_n, sec, e):
    """an angle_unit design: across it has ties below and above only, and a flat strip for its middle post; front to back a rail at every drawer"""
    g = d['given']
    nc, nd, a, t = int(g['columns']), int(g['drawers']), g['a'], g['t']
    low = a                                                             # the lower tie sits on the feet
    z = [0.0] + [v - low for v in d['levels'] if v - low > 0] + [d['height'] - a - low]
    loads = [0.0] + [each_n] * nd + [0.0]
    i, thin = sec['i_mm4'], a * t ** 3 / 12.0
    across = dict(e=e, h=z, lines=_lines(nc, (d['width'] - a) / nc, [2 * i] + [2 * thin] * (nc - 1) + [2 * i], loads), beams=[dict(level=0, i=2 * i, joints=2), dict(level=len(z) - 1, i=2 * i, joints=2)], corner=None)
    along = dict(e=e, h=z, lines=[dict(x=x, i=2 * i + (nc - 1) * t * a ** 3 / 12.0, n=[p * nc / 2.0 for p in loads]) for x in (0.0, d['yr'] - d['yb'])], beams=[dict(level=j + 1, i=2 * nc * i, joints=2 * nc) for j in range(nd)], corner=None)
    return dict(sideways=across, forward=along)


def wires(k, high_level, wide_col, foot_d, rail_d, post_d, each_n, e):
    """a wire_unit frame: cross wires below and above only, a rail wire at every basket front to back"""
    nc, nd = int(k['unit']['columns']), int(k['unit']['drawers'])
    i = lambda q: math.pi * q ** 4 / 64.0
    z = [0.0] + [j * high_level + high_level for j in range(nd)]
    loads = [0.0] + [each_n] * nd                                       # a basket hangs from its rim, at the upper end of its level
    across = dict(e=e, h=z, lines=_lines(nc, wide_col, [2 * i(post_d)] * (nc + 1), loads), beams=[dict(level=0, i=2 * i(post_d), joints=2), dict(level=nd, i=2 * i(post_d), joints=2)], corner=None)
    along = dict(e=e, h=z, lines=[dict(x=x, i=(nc + 1) * i(post_d), n=[p * nc / 2.0 for p in loads]) for x in (0.0, k['rail'])], beams=[dict(level=j + 1, i=2 * nc * i(rail_d), joints=2 * nc) for j in range(nd)], corner=None)
    return dict(sideways=across, forward=along)


def judge(frames):
    """-> dict(times: of SAFE, with corners as stiff as can be, the worse way; way; corner_nm_rad: needed at every joint, the harder way, None where that does not help)"""
    b = {w: buckles(f) for w, f in frames.items()}
    way = min(b, key=b.get)
    need = [corner_needed(f) for f in frames.values()]
    return dict(times=b[way] / SAFE, bears=b, way=way, corner_nm_rad=None if None in need else max(need))
