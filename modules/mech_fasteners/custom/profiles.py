"""
@module mech_fasteners.custom.profiles

The cross-sections a screw is driven by, as a radius at every angle, and what a cross-section can carry in twist.

  hexagon(s)                     across flats s
  six_lobe(A, B, tip_r)          across the lobe points A, across the valleys B, lobe point radius tip_r; the valley
                                 radius follows from the two arcs meeting tangentially (never chosen on its own)
  square(s), round_flat(d, depth), round_keyway(d, width, depth), fluted(D, core, flutes, ...)   shanks and cutters
  phillips(q, x)                 the type I cross of NBS Handbook H28 at a distance x behind its point
  twist(ring_fn)                 what the section carries: elastic (St Venant, solved on a grid) and fully plastic
                                 (the sand heap), both per unit shear stress
  bending(profile)               least second moment and section modulus

A profile is a function n -> (angles [n], radii [n]); angles are placed so the corners of the section fall on points.
"""
import math

import numpy as np

from mech_fasteners.custom.ring_solid import uniform


def circle(d):
    return lambda n: (uniform(n), np.full(n, d / 2.0))


def hexagon(s):
    def f(n):
        if n % 12:
            raise ValueError('a hexagon needs a number of points divisible by 12')
        th = uniform(n)
        a = np.mod(th + math.pi / 6, math.pi / 3) - math.pi / 6
        return th, s / 2.0 / np.cos(a)
    return f


def six_lobe_arcs(A, B, tip_r):
    """the two arc families: lobes of radius tip_r centred at A/2 - tip_r, valleys of radius q centred at B/2 + q on
    the angles between; they meet tangentially when the centres are tip_r + q apart -> dict, or a ValueError"""
    c = A / 2.0 - tip_r
    k = math.cos(math.pi / 6)
    # (B/2 + q)^2 + c^2 - 2 c (B/2 + q) cos30 = (tip_r + q)^2, linear in q
    b = B / 2.0
    q = (tip_r ** 2 - b * b - c * c + 2 * c * b * k) / (2 * b - 2 * c * k - 2 * tip_r)
    if not (0 < B < A and tip_r > 0 and c > 0 and q > 0):
        raise ValueError('no six-lobe section with A %.4g, B %.4g, lobe radius %.4g' % (A, B, tip_r))
    cq = b + q
    d = math.hypot(cq * k - c, cq * 0.5)
    tx, ty = c + tip_r * (cq * k - c) / d, tip_r * cq * 0.5 / d          # where the arcs meet
    return dict(lobe_centre=c, lobe_r=tip_r, valley_centre=cq, valley_r=q, meet_rad=math.atan2(ty, tx))


def six_lobe(A, B, tip_r):
    g = six_lobe_arcs(A, B, tip_r)

    def f(n):
        if n % 12:
            raise ValueError('a six-lobe section needs a number of points divisible by 12')
        th = uniform(n)
        a = np.abs(np.mod(th + math.pi / 6, math.pi / 3) - math.pi / 6)
        r = np.empty(n)
        lobe = a <= g['meet_rad']
        r[lobe] = g['lobe_centre'] * np.cos(a[lobe]) + np.sqrt(
            g['lobe_r'] ** 2 - (g['lobe_centre'] * np.sin(a[lobe])) ** 2)
        e = math.pi / 6 - a[~lobe]
        r[~lobe] = g['valley_centre'] * np.cos(e) - np.sqrt(
            g['valley_r'] ** 2 - (g['valley_centre'] * np.sin(e)) ** 2)
        return th, r
    return f


def phillips(q, x):
    """the type I cross section of NBS Handbook H28 (1950 supplement, tables XVII.9 and XVII.14), x mm behind the plane
    where the wings are g across. Four flutes on the diagonals: a bottom of included angle base_flute_deg, its point
    b / 2 from the axis and flute_width wide, then sides opening at side_flute_deg; the flutes run outwards at the
    milling angle, the wing ends lie on a cone at the wing angle. Corners are sharp."""
    tan = lambda deg: math.tan(math.radians(deg))
    R = q['g_mm'] / 2.0 + x * tan(q['wing_deg'])
    u0 = q['b_mm'] / 2.0 + x * tan(q['milling_deg'])
    t1 = q['flute_width_mm'] / 2.0
    u1 = u0 + t1 / tan(q['base_flute_deg'] / 2.0)
    m2 = 1.0 / tan(q['side_flute_deg'] / 2.0)                            # how far out per mm across, on the sides
    if u0 >= R:
        raise ValueError('the flutes run out %.3g mm behind the point: no wings left' % x)
    a1 = math.atan2(t1, u1)                                              # corner between the bottom and the side
    if math.hypot(u1, t1) >= R:
        a1 = _on_circle(u0, 1.0 / tan(q['base_flute_deg'] / 2.0), R)
        a2 = a1
    else:
        a2 = _on_circle(u1 - m2 * t1, m2, R)                             # where the side meets the wing's end
    if a2 >= math.pi / 4:
        raise ValueError('the flutes meet %.3g mm behind the point: no wings left' % x)

    def f(n):
        if n % 48:
            raise ValueError('a cross needs a number of points divisible by 48')
        e = n // 8                                                       # points in each eighth of a turn
        n1, n2 = e // 3, e // 3
        if a2 - a1 < 1e-9:                                               # the bottom reaches the wing's end: no side
            n1, n2 = n1 + n2, 0
        half = np.concatenate([np.linspace(0, a1, n1, endpoint=False), np.linspace(a1, a2, n2, endpoint=False),
                               np.linspace(a2, math.pi / 4, e - n1 - n2 + 1)])
        t, c = np.sin(half), np.cos(half)
        bottom = u0 / (c - t / tan(q['base_flute_deg'] / 2.0))
        side = (u1 - m2 * t1) / np.maximum(c - t * m2, 1e-9)
        r = np.where(half <= a1 + 1e-12, bottom, np.where(half <= a2 + 1e-12, side, R))
        r = np.minimum(r, R)
        wt = np.concatenate([half[:-1], math.pi / 2 - half[::-1][:-1]])  # flute centre to flute centre
        wr = np.concatenate([r[:-1], r[::-1][:-1]])
        th = np.concatenate([wt + math.pi / 4 + i * math.pi / 2 for i in range(4)])
        k = int(np.argmax(th >= 2 * math.pi))                            # start the turn at angle zero
        return np.concatenate([th[k:] - 2 * math.pi, th[:k]]), np.concatenate([np.tile(wr, 4)[k:], np.tile(wr, 4)[:k]])
    return f


def square(s):
    def f(n):
        if n % 8:
            raise ValueError('a square needs a number of points divisible by 8')
        th = uniform(n)
        return th, s / 2.0 / np.cos(np.mod(th + math.pi / 4, math.pi / 2) - math.pi / 4)
    return f


def _notched(n, a, b, near, d):
    """a round section changed near angle zero: near(t) is the radius there up to angle b, with a corner at a"""
    m = n // 2                                                           # points on half a turn
    n1, n2 = (m // 6, m // 6) if a < b - 1e-9 else (m // 3, 0)
    h = np.concatenate([np.linspace(0, a, n1, endpoint=False), np.linspace(a, b, n2, endpoint=False),
                        np.linspace(b, math.pi, m - n1 - n2 + 1)])
    r = np.where(h < b - 1e-12, near(h), d / 2.0)
    return np.concatenate([h, 2 * math.pi - h[::-1][1:-1]]), np.concatenate([r, r[::-1][1:-1]])


def round_flat(d, depth):
    """a round shank with one flat cut `depth` into it, the flat facing angle zero"""
    h = d / 2.0 - depth
    if not 0 < h < d / 2.0:
        raise ValueError('a flat %.4g mm deep does not fit a %.4g mm shank' % (depth, d))
    e = math.acos(2 * h / d)
    return lambda n: _notched(n, e, e, lambda t: h / np.cos(np.minimum(t, e)), d)


def round_keyway(d, width, depth):
    """a round shank with a keyway of parallel walls, its middle at angle zero. Seen from the axis the walls lean back over
    the floor, so angles do not rise all the way round; `low` is the same section with that overhang cut away, one radius
    per angle, for the twist figure (the safe side)"""
    h, a = d / 2.0 - depth, width / 2.0
    if not (h > 0 and 0 < a < d / 2.0 and math.hypot(h, a) < d / 2.0):
        raise ValueError('a keyway %.4g wide and %.4g deep does not fit a %.4g mm shank' % (width, depth, d))
    a1, a2 = math.atan2(a, h), math.asin(2 * a / d)

    def f(n):
        m = n // 2
        n1 = n2 = m // 6
        t = np.linspace(0, a1, n1, endpoint=False)
        y = np.linspace(h, math.sqrt(d * d / 4 - a * a), n2, endpoint=False)          # up the wall
        c = np.linspace(a2, math.pi, m - n1 - n2 + 1)
        th = np.concatenate([t, np.arctan2(a, y), c])
        r = np.concatenate([h / np.cos(t), np.hypot(a, y), np.full(len(c), d / 2.0)])
        return np.concatenate([th, 2 * math.pi - th[::-1][1:-1]]), np.concatenate([r, r[::-1][1:-1]])
    f.low = lambda n: _notched(n, a1, a1, lambda t: h / np.cos(np.minimum(t, a1)), d)
    return f


def fluted(D, core, flutes, land, rise):
    """a cutter: `flutes` edges on the circle D, each followed by a land (share of the pitch), a gullet down to the core
    circle and a face rising to the next edge over the share `rise` of the pitch. The outline of the body, for its strength
    and look: no relief or rake angles"""
    if not (0 < core < D and flutes >= 1 and 0 < land and 0 < rise and land + rise < 0.9):
        raise ValueError('no cutter of %.4g mm with a core of %.4g mm' % (D, core))

    def f(n):
        if n % flutes:
            raise ValueError('a cutter with %d edges needs a number of points divisible by it' % flutes)
        th = uniform(n)
        u = np.mod(th * flutes / (2 * math.pi), 1.0)
        fall = 0.45 * (1 - land - rise)
        r = np.where(u <= land, D / 2.0, np.where(
            u <= land + fall, core / 2.0 + (D - core) / 4.0 * (1 + np.cos(math.pi * (u - land) / fall)), np.where(
                u <= 1 - rise, core / 2.0, core / 2.0 + (D - core) / 2.0 * (u - 1 + rise) / rise)))
        return th, r
    return f


def bending(profile, n=720):
    """what a section carries bent about its weakest direction -> dict(i_mm4 least second moment, z_mm3 least section
    modulus over all directions)"""
    th, r = profile(n)
    x, y = r * np.cos(th), r * np.sin(th)
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    c = x * y1 - x1 * y
    A = c.sum() / 2
    cx, cy = ((x + x1) * c).sum() / (6 * A), ((y + y1) * c).sum() / (6 * A)
    ixx = ((y * y + y * y1 + y1 * y1) * c).sum() / 12 - A * cy * cy
    iyy = ((x * x + x * x1 + x1 * x1) * c).sum() / 12 - A * cx * cx
    ixy = ((x * y1 + 2 * x * y + 2 * x1 * y1 + x1 * y) * c).sum() / 24 - A * cx * cy
    best_z, a = math.inf, np.linspace(0, math.pi, 181)[:-1]
    for t in a:                                                          # bent about the axis at angle t
        i = ixx * math.cos(t) ** 2 + iyy * math.sin(t) ** 2 - ixy * math.sin(2 * t)
        far = np.abs((y - cy) * math.cos(t) - (x - cx) * math.sin(t)).max()
        best_z = min(best_z, i / far)
    least = (ixx + iyy) / 2 - math.hypot((ixx - iyy) / 2, ixy)
    return dict(i_mm4=float(least), z_mm3=float(best_z), area_mm2=float(A))


def scalloped(d, slot_d, slots):
    """a round head with half-round slots in its rim, for pegs that sit half in the head and half in the part beside it"""
    R, a = d / 2.0, slot_d / 2.0
    e = 2 * math.asin(a / 2 / R)                                         # the slot's edge, where the two circles meet
    if slots < 1 or 2 * e >= 2 * math.pi / slots:
        raise ValueError('%d slots of %.3g mm do not fit round a %.3g mm head' % (slots, slot_d, d))

    def f(n):
        if n % (2 * slots):
            raise ValueError('a head with %d slots needs a number of points divisible by %d' % (slots, 2 * slots))
        m = n // (2 * slots)                                             # points from a slot's middle to the next land's middle
        k = max(2, m // 2)
        b = np.linspace(0, math.pi / 2 + e / 2, k, endpoint=False)       # round the slot, from its floor to its edge
        x, y = R - a * np.cos(b), a * np.sin(b)
        h = np.concatenate([np.arctan2(y, x), np.linspace(e, math.pi / slots, m - k + 1)])
        r = np.concatenate([np.hypot(x, y), np.full(m - k + 1, R)])
        t, q = np.concatenate([h[:-1], 2 * math.pi / slots - h[::-1][:-1]]), np.concatenate([r[:-1], r[::-1][:-1]])
        return np.concatenate([t + i * 2 * math.pi / slots for i in range(slots)]), np.tile(q, slots)
    return f


def _on_circle(u0, m, R):
    """angle at which the line u = u0 + m t meets the circle of radius R"""
    a, b, c = 1 + m * m, 2 * u0 * m, u0 * u0 - R * R
    t = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
    return math.atan2(t, u0 + m * t)


def area(profile, n=720):
    th, r = profile(n)
    x, y = r * np.cos(th), r * np.sin(th)
    return float(0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def twist(profile, cells=160, n=720):
    """what a section carries in twist, per unit of shear stress:
      elastic_mm3   torque / highest shear stress (St Venant: lap(phi) = -2 inside, 0 on the edge; square grid with the
                    true distance to the edge in the cells beside it). The stress is the slope of phi at the edge. At a
                    sharp inner corner the exact stress has no limit: there it is the figure for a corner of about
                    two cells' radius, so a section with sharp inner corners is judged by the plastic figure
      plastic_mm3   torque / shear yield stress with the whole section yielding (the sand heap: 2 x the integral of
                    the distance to the edge)"""
    from scipy.interpolate import RegularGridInterpolator
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    from scipy.spatial import cKDTree
    profile = getattr(profile, 'low', profile)
    th, r = profile(n)
    R = float(r.max())
    h = 2 * R / cells
    g = (np.arange(cells + 3) - (cells + 2) / 2.0) * h
    ta, ra = np.append(th, th[0] + 2 * math.pi), np.append(r, r[0])

    def gap(X, Y):
        """edge radius less the point's own, along its ray (the edge between two points is a straight line)"""
        ang = np.mod(np.arctan2(Y, X), 2 * math.pi)
        i = np.clip(np.searchsorted(ta, ang, side='right') - 1, 0, n - 1)
        a0, a1, r0, r1 = ta[i], ta[i + 1], ra[i], ra[i + 1]
        return r0 * r1 * np.sin(a1 - a0) / (r0 * np.sin(ang - a0) + r1 * np.sin(a1 - ang)) - np.hypot(X, Y)
    X, Y = np.meshgrid(g, g, indexing='ij')
    inside = gap(X, Y) > 1e-9 * R
    num = -np.ones(inside.shape, int)
    N = int(inside.sum())
    num[inside] = np.arange(N)
    I, J = np.nonzero(inside)
    x, y = X[inside], Y[inside]
    leg, nb = {}, {}
    for key, di, dj in (('e', 1, 0), ('w', -1, 0), ('n', 0, 1), ('s', 0, -1)):
        k = num[I + di, J + dj]
        lo, hi = np.zeros(N), np.ones(N)                                 # how far to the edge, in cells
        out = k < 0
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            ins = gap(x + di * mid * h, y + dj * mid * h) > 0
            lo, hi = np.where(ins, mid, lo), np.where(ins, hi, mid)
        leg[key], nb[key] = np.where(out, np.maximum(lo, 1e-3), 1.0), k
    rows, cols, vals, diag = [], [], [], np.zeros(N)
    for p, q in (('e', 'w'), ('n', 's')):
        diag += 2.0 / (leg[p] * leg[q])
        for u, v in ((p, q), (q, p)):
            ok = nb[u] >= 0
            rows.append(np.arange(N)[ok])
            cols.append(nb[u][ok])
            vals.append(-(2.0 / (leg[u] * (leg[u] + leg[v])))[ok])
    A = coo_matrix((np.concatenate([diag] + vals), (np.concatenate([np.arange(N)] + rows),
                                                    np.concatenate([np.arange(N)] + cols))), shape=(N, N)).tocsc()
    phi = np.zeros(inside.shape)
    phi[inside] = spsolve(A, np.full(N, 2.0 * h * h))
    # points along the edge, evenly spread, and the inward normal of the edge piece each lies on
    ex, ey = np.append(r * np.cos(th), r[0] * np.cos(th[0])), np.append(r * np.sin(th), r[0] * np.sin(th[0]))
    dx, dy = np.diff(ex), np.diff(ey)
    ln = np.hypot(dx, dy)
    mx, my, nx, ny = 0.5 * (ex[1:] + ex[:-1]), 0.5 * (ey[1:] + ey[:-1]), -dy / ln, dx / ln
    f = RegularGridInterpolator((g, g), phi)
    d = 2.0 * h
    slope = (4 * f(np.column_stack([mx + d * nx, my + d * ny]))
             - f(np.column_stack([mx + 2 * d * nx, my + 2 * d * ny]))) / (2 * d)
    m = max(2, int(math.ceil(ln.max() / (0.25 * h))))                    # the edge as points a quarter cell apart
    t = np.linspace(0, 1, m, endpoint=False)
    edge = np.column_stack([(ex[:-1, None] + dx[:, None] * t).ravel(), (ey[:-1, None] + dy[:, None] * t).ravel()])
    far = cKDTree(edge).query(np.column_stack([x, y]))[0]
    # the cells beside the edge hold part of their area: scaled so the cells add up to the section's own area
    part = area(profile, n) / (N * h * h)
    return dict(elastic_mm3=float(2.0 * phi.sum() * h * h * part / slope.max()),
                plastic_mm3=float(2.0 * far.sum() * h * h), area_mm2=area(profile, n), cell_mm=float(h))
