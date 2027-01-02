"""
@module assembly_orchestrator.custom.ao_screw_sides

FROM WHICH SIDES ARE THE SCREWS DRIVEN, AND DOES THE SCREWDRIVER FIT THERE? (2027-01-02: the bench studies left it out; Bill the Bootstrap Mill showed that it decides.) Two questions, each screw given by where its head ends and which way its head looks.

  points(vertices, faces, step)          a part's surface as points no further apart than step: what the tool must not touch
  fits(screw, parts, tool, bits, near)   -> dict(bit_mm the shortest bit in bits with which the tool stands over the screw free of every part, blocked {bit: [parts]}). None: no bit of the list reaches it with those parts in place
  sides(screws, up)                      -> {'above' | 'below' | 'level N', N = 1, 2 ... for each level direction: [screw names]}
  layings(screws, up, can)               how often the work must be laid another way for a screwdriver that can 'down', 'down+level' (on a head that tilts, or an arm), 'down+below' (a second one under the work) or 'all' -> dict(layings, left [sides the work is turned for])
  first(screws, parts, tool, bits)       -> [(screw, [parts that must come after it])]: what stands in the way is put on later; a part in the way that the screw itself holds is a clash
  beside(screw, parts, head, stands, lifts, backs, turns) -> [degrees]: for a flat head whose screwdriver stands BESIDE the screw: how it may be turned round the screw so that it stands free at every lift and can be slid in from its own side

  hung(screw, parts, hanging, bits, up)  -> dict(bit_mm, blocked): a LEVEL screw and a tool that hangs in a fork from a post above it (robot_mounts open_driver_tilt.envelope): like fits, and the fork and the post over it must stand free too

screw: dict(name, at (top of its head's seat plus head), out (unit vector the head looks along), holds [parts it goes through]). tool: [(radius, from, to)] above the end of the bit's own length; the bit itself has bit_r.
NOT here: the arm or gantry that carries the tool, side handle and posts of the dock, the way in from afar (only the tool standing over the screw), the work's own weight on its new side. near: parts closer than this to the head along the screw's axis are its own seat. mm; pure.
"""
import math

import numpy as np

#: our screwdriver of two motors, to M8 (robot_mounts README): motor block 75 across, gear case 68 across, 76.5 from its front cap to the clutch, 224 in all
TWO_MOTORS = ((34.0, 0.0, 76.5), (37.5, 76.5, 224.0))
BIT_R = 3.7                                                          # a long bit, six-sided 1/4 inch (6.35) all the way: 7.3 over its corners. Its holder ends level with the gear case, ASSUMED
ABLE = {'down': ('above',), 'down+level': ('above', 'level'), 'down+below': ('above', 'below'), 'all': ('above', 'level', 'below')}


def points(vertices, faces, step):
    """kept once on a grid of a quarter of step, so a finely meshed part costs no more than its surface asks"""
    v = np.asarray(vertices, np.float32)
    t = v[np.asarray(faces, int)]
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    n = np.ceil(np.maximum(np.maximum(np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1)), np.linalg.norm(c - b, axis=1)) / step).astype(int)
    grid = step / 4.0
    out = []

    def add(p):
        q = np.unique(np.round(p.reshape(-1, 3) / grid).astype(np.int32), axis=0)
        out.append(q)

    add(v)
    for k in np.unique(n[n > 1]):
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        m = i + j <= k
        i, j = (i[m] / k).astype(np.float32), (j[m] / k).astype(np.float32)
        w = np.nonzero(n == k)[0]
        for part in np.array_split(w, max(1, len(w) * len(i) // 500000)):
            add(a[part][:, None] + i[None, :, None] * (b - a)[part][:, None] + j[None, :, None] * (c - a)[part][:, None])
    return np.unique(np.concatenate(out), axis=0).astype(np.float32) * grid


def _seen(screw, p, reach, wide):
    """points of one part as (height over the head, distance from the axis), those near enough to matter"""
    d, at = np.asarray(screw['out'], float), np.asarray(screw['at'], float)
    lo, hi = np.minimum(at, at + reach * d) - wide, np.maximum(at, at + reach * d) + wide
    q = p[((p > lo) & (p < hi)).all(axis=1)] - at
    h = q @ d
    k = (h > 0) & (h < reach)
    q, h = q[k], h[k]
    r = np.linalg.norm(q - h[:, None] * d, axis=1)
    return h[r < wide], r[r < wide]


def fits(screw, parts, tool, bits, near=1.0, bit_r=BIT_R):
    top, wide = max(t[2] for t in tool), max(max(t[0] for t in tool), bit_r)
    seen = {n: _seen(screw, p, max(bits) + top, wide) for n, p in parts.items()}
    seen = {n: s for n, s in seen.items() if len(s[0])}
    blocked = {}
    for b in sorted(bits):
        bad = [n for n, (h, r) in seen.items() if ((h > near) & (h < b) & (r < bit_r)).any() or any(((h > max(near, b + lo)) & (h < b + hi) & (r < w)).any() for w, lo, hi in tool)]
        if not bad:
            return dict(bit_mm=b, blocked=blocked)
        blocked[b] = sorted(bad)
    return dict(bit_mm=None, blocked=blocked)


def beside(screw, parts, head, stands, lifts=(0.0,), backs=(0.0,), turns=24):
    """head: [(radius, from, to, off)], off: how far beside the bit's axis, from: above the head's own underside, which stands `stands` over the screw's head when the bit is home.
    lifts: how far the screw still stands out; at the last of them the head is also slid back by each of backs (the way in, over the screw already started). Degrees are counted from a level direction of the caller's axes, the same for all screws that look one way"""
    d, at = np.asarray(screw['out'], float), np.asarray(screw['at'], float)
    u = np.eye(3)[int(np.argmin(np.abs(d)))]
    u = u - (u @ d) * d
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    far = max(o + r for r, _, _, o in head) + max(backs)
    top = max(t for _, _, t, _ in head) + stands + max(lifts)
    near = [p[(np.abs(p - at - 0.5 * top * d) < far + top).all(axis=1)] - at for p in parts.values()]
    q = np.concatenate(near)
    h, a, b = q @ d, q @ u, q @ v
    k = (h > 0) & (h < top) & (a * a + b * b < far * far)
    h, a, b = h[k], a[k], b[k]
    free = []
    for i in range(turns):
        w = 2.0 * math.pi * i / turns
        c, s = math.cos(w), math.sin(w)
        x, y = a * c + b * s, b * c - a * s
        places = [(lift, 0.0) for lift in lifts] + [(lifts[-1], back) for back in backs]
        if not any(((h > stands + lift + lo) & (h < stands + lift + hi) & ((x - o - back) ** 2 + y * y < r * r)).any() for lift, back in places for r, lo, hi, o in head):
            free.append(round(360.0 * i / turns, 1))
    return free


def hung(screw, parts, hanging, bits, up, near=1.0, bit_r=BIT_R, over_mm=2000.0):
    d, at, up = (np.asarray(v, float) for v in (screw['out'], screw['at'], up))
    if abs(d @ up) > 0.01:
        raise ValueError('ao_screw_sides: %s is not level' % screw['name'])
    side = np.cross(up, d)
    (f0, f1, half, low, high), (behind, post) = hanging['fork'], hanging['post']
    blocked = {}
    local = {n: (q @ d, q @ side, q @ up) for n, p in parts.items() for q in [p - at]}
    for b in sorted(bits):
        bad = []
        for n, (h, s, z) in local.items():
            r2 = s * s + z * z
            hit = ((h > near) & (h < b) & (r2 < bit_r ** 2)).any() or any(((h > max(near, b + lo)) & (h < b + hi) & (r2 < w * w)).any() for w, lo, hi in hanging['tool'])
            hit = hit or ((h > b + f0) & (h < b + f1) & (np.abs(s) < half) & (z > -low) & (z < high)).any()
            if hit or ((np.abs(h - b - behind) < post) & (np.abs(s) < post) & (z >= high) & (z < over_mm)).any():
                bad.append(n)
        if not bad:
            return dict(bit_mm=b, blocked=blocked)
        blocked[b] = sorted(bad)
    return dict(bit_mm=None, blocked=blocked)


def sides(screws, up):
    level, out = [], {}
    for s in screws:
        c = sum(a * b for a, b in zip(s['out'], up))
        if c > 0.99:
            k = 'above'
        elif c < -0.99:
            k = 'below'
        elif abs(c) < 0.01:
            i = next((i for i, d in enumerate(level) if sum(a * b for a, b in zip(s['out'], d)) > 0.99), None)
            if i is None:
                i = len(level)
                level.append(s['out'])
            k = 'level %d' % (i + 1)
        else:
            k = 'aslant'
        out.setdefault(k, []).append(s['name'])
    return out


def layings(screws, up, can):
    if can not in ABLE:
        raise ValueError('ao_screw_sides: a screwdriver can one of %s (not %r)' % (', '.join(ABLE), can))
    left = [k for k in sides(screws, up) if k.split()[0] not in ABLE[can]]
    return dict(layings=len(left), left=sorted(left))


def first(screws, parts, tool, bits):
    out = []
    for s in screws:
        r = fits(s, parts, tool, bits)
        if r['bit_mm'] is None:
            way = min(r['blocked'].values(), key=len)
            own = [p for p in way if p in s['holds']]
            out.append(dict(screw=s['name'], after=[p for p in way if p not in own], clash=own))
    return out
