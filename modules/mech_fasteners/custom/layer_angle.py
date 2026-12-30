"""
@module mech_fasteners.custom.layer_angle

Using, or getting round, the grain of a printed part (Dustin 2026-12-30: "how we can leverage different layering and layer
angling strategies and angles at which we apply parts and threadings in order to take advantage and/or mitigate the
anisotropic properties of printed pla in the furniture").

A printed solid has three directions: 1 along the strands, 2 across them in the layer, 3 across the layers. Its strengths there
and in shear make a failure rule for any stress at any angle (Hill 1948), which pulled PLA bars at seven angles in two planes
follow within about 5 % (Li et al. 2024). Two things are added:
  - a pull straight across the layers is also held to the strength across the layers by itself
  - under steady load the grain counts for more: bars with strands at 45 degrees broke 9.5 times sooner than bars along them at
    the same stress (Molina et al. 2018), worse than the rule for short loads says; every strength but the one along the
    strands is lowered until the rule gives that

A way to lay a part: its build direction (which way is up on the bed) and the strands' pattern in the layers:
  along      one direction in every layer
  crossed    two directions in turn, a right angle apart (what slicers do); the worse layer counts
  outline    strands follow the outline, so at each surface point they run along the pull in the layer's plane
"""
import math

import numpy as np

PATTERNS = ('along', 'crossed', 'outline')


def hill(T):
    """T: {along, across, layers, shear_in, shear_between} MPa -> the rule's six numbers. The shear in the plane 2-3
    (shear_cross) is taken as the lower of the other two where it was not measured"""
    a, b, c = 1 / T['along'] ** 2, 1 / T['across'] ** 2, 1 / T['layers'] ** 2
    s = T.get('shear_cross') or min(T['shear_in'], T['shear_between'])
    return dict(F=(b + c - a) / 2, G=(c + a - b) / 2, H=(a + b - c) / 2, L=0.5 / s ** 2, M=0.5 / T['shear_between'] ** 2,
                N=0.5 / T['shear_in'] ** 2)


def axes(up, strand_deg):
    """rows = directions 1, 2, 3 in the part's frame. strand_deg is counted in the layer from the part's x (or y when x is up)"""
    n = np.asarray(up, float)
    n = n / np.linalg.norm(n)
    ref = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
    e = ref - n * (ref @ n)
    e = e / np.linalg.norm(e)
    q = np.cross(n, e)
    a = math.radians(strand_deg)
    one = e * math.cos(a) + q * math.sin(a)
    return np.array([one, np.cross(n, one), n])


def share(stress, up, strand_deg, T, W=None):
    """how much of the strength a stress uses (1 = breaks). stress: 3 x 3 in the part's frame, MPa"""
    W = W or hill(T)
    R = axes(up, strand_deg)
    s = R @ np.asarray(stress, float) @ R.T
    q = (W['F'] * (s[1, 1] - s[2, 2]) ** 2 + W['G'] * (s[2, 2] - s[0, 0]) ** 2 + W['H'] * (s[0, 0] - s[1, 1]) ** 2
         + 2 * W['L'] * s[1, 2] ** 2 + 2 * W['M'] * s[2, 0] ** 2 + 2 * W['N'] * s[0, 1] ** 2)
    return max(math.sqrt(max(q, 0.0)), s[2, 2] / T['layers'])


def pull_strength(T, tilt_deg, plane='layers'):
    """strength of a bar pulled at tilt_deg to the strands: turned towards the build direction ('layers', plane 1-3) or within
    the layer ('strands', plane 1-2), MPa"""
    a = math.radians(tilt_deg)
    d = np.array([math.cos(a), 0, math.sin(a)]) if plane == 'layers' else np.array([math.cos(a), math.sin(a), 0])
    return 1.0 / share(np.outer(d, d), (0, 0, 1), 0.0, T)


def steady(T, share_along, ratio45):
    """the strengths left under a steady load: along the strands share_along of the short one; the others lowered further, by
    one factor, until a bar with strands at 45 degrees stands 1 / ratio45 of what one along them does"""
    def at(k):
        U = {n: v if n == 'along' else v / k for n, v in T.items()}
        return U['along'] / pull_strength(U, 45.0, 'strands')
    lo, hi = 1.0, 10.0
    if at(lo) >= ratio45:
        hi = lo
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if at(mid) >= ratio45 else (mid, hi)
    return {n: v * share_along if n == 'along' else v * share_along / hi for n, v in T.items()}, hi


def tensor(c):
    """{xx, yy, zz, xy, yz, zx} (missing = 0) -> 3 x 3"""
    g = lambda k: float(c.get(k) or c.get(k[::-1]) or 0.0)  # noqa: E731
    return np.array([[g('xx'), g('xy'), g('zx')], [g('xy'), g('yy'), g('yz')], [g('zx'), g('yz'), g('zz')]])


def signs(c):
    """the stress with each shear either way when its sign is not known"""
    shears = [k for k in ('xy', 'yz', 'zx', 'yx', 'zy', 'xz') if c.get(k)]
    if c.get('signed') or not shears:
        return [tensor(c)]
    out = []
    for i in range(2 ** len(shears)):
        out.append(tensor(dict(c, **{k: c[k] * (1 if i >> j & 1 else -1) for j, k in enumerate(shears)})))
    return out


def lay(points, up, pattern, strand_deg, T):
    """worst share over the points for one way of laying a part -> (share, which point, share of every point)"""
    W, per = hill(T), []
    for S in points:
        if pattern == 'outline':
            u = max(min(share(s, up, a, T, W) for a in range(0, 180, 15)) for s in S)
        else:
            turn = (strand_deg,) if pattern == 'along' else (strand_deg, strand_deg + 90.0)
            u = max(share(s, up, a, T, W) for s in S for a in turn)
        per.append(u)
    k = int(np.argmax(per))
    return per[k], k, per


def best_strands(points, up, pattern, T):
    if pattern == 'outline':
        return lay(points, up, pattern, 0.0, T) + (None,)
    return min((lay(points, up, pattern, float(a), T) + (float(a),) for a in range(0, 180 if pattern == 'along' else 90, 15)),
               key=lambda r: r[0])


def ups(step_deg=15):
    """build directions over half a globe (up and down are the same grain)"""
    out = [(0.0, 0.0, 1.0)]
    for i in range(step_deg, 91, step_deg):
        t = math.radians(i)
        n = max(4, int(round(360.0 / step_deg * math.sin(t))))
        for j in range(n if i < 90 else n // 2):
            p = 2 * math.pi * j / n
            out.append((math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t)))
    return out


def threaded_hole(t, engaged, outer_d, T, runs):
    """a printed thread in a wall or a nut, per newton of screw pull: the thread shears off along the hole; its flanks wedge the
    wall open (pull x tan 30 spread over the thread as a pressure; the wall a thick ring). runs: 'through' the layers (the hole
    along the build direction: the ring lies in the layers) or 'along' them (the ring is cut by the layers: opening it pulls
    layer from layer). t: printed_screw.thread_dims"""
    if runs not in ('through', 'along'):
        raise ValueError('a hole runs through the layers or along them, not %r' % runs)
    n = engaged / t['pitch']
    strip = math.pi * n * t['d'] * (t['pitch'] / 2.0 + (t['d'] - t['nut_d2']) / math.sqrt(3.0))
    ri, ro = t['nut_major'] / 2.0, outer_d / 2.0
    if ro <= ri:
        raise ValueError('no wall is left round the thread: %.3g mm outside, %.3g mm inside' % (outer_d, 2 * ri))
    hoop = math.tan(math.radians(30.0)) / (math.pi * t['d2'] * engaged) * (ro * ro + ri * ri) / (ro * ro - ri * ri)
    ring = min(T['along'], T['across']) if runs == 'through' else T['layers']
    F = {'the thread shears off': strip * T['shear_between'], 'the wall splits': ring / hoop}
    v, why = min((v, k) for k, v in F.items())
    return dict(breaking_pull_n=v, gives_way=why, forces=F, wall_mm=ro - ri, hoop_mpa_per_n=hoop)
