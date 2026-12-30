"""
@module shelving.custom.printed_screw

The printed screw and its nut as closed surfaces, in any size (M6 to M12 held; Dustin 2026-12-30: M8 and
larger too, "if they could prove to be useful per scenario"). Every
cross-section of both is star-shaped about the axis, so each surface is one grid of rings (the same angles in every ring) and is closed
by construction; no solid modeller is needed.

  size(...)   the figures of one size    choose(...)   which sizes serve a joint: do they fit, and do they carry its steady pull?
  screw(f, length, n, dz) / nut(f, n, dz)   -> [rings]    mesh(rings, hollow) -> triangles (m, 3, 3)
  volume(tri), open_edges(tri), write_stl(tri, path)

Screw: axis z, the head's bearing face at z = 0, head below it, shank up to z = length. Nut: z = 0 to its height. Both threads have a crest
at z = 0, angle 0 (the nut's shape is the screw's, moved out by the clearance): put together at the same turn they stand clear all round. mm.
"""
import math
import struct

import numpy as np

#: ISO 261 coarse pitches
COARSE = {6: 1.0, 8: 1.25, 10: 1.5, 12: 1.75, 16: 2.0, 20: 2.5}


def size(d, pitch, gap, nut_af, nut_h, head_d, head_h):
    """The figures of one printed size. gap: the play on the diameter between screw and nut, half on each. The rest follows econ's
    M6 by proportion: the ISO 60 degree profile (crest flat P/8, root flat P/4, depth 0.5413 P), a hexagon recess d across and d/2 deep."""
    v = dict(d=d, pitch=pitch, gap=gap, nut_af=nut_af, nut_h=nut_h, head_d=head_d, head_h=head_h)
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0 for x in v.values()):
        raise ValueError('size: every figure is a number above 0 (%s)' % v)
    if nut_af <= d + gap + 0.4 * pitch + 1 or head_d <= d * 2 / math.sqrt(3) + 1 or head_h <= d / 2.0:
        raise ValueError('size: M%g leaves no wall in a %g mm nut or a %g x %g mm head' % (d, nut_af, head_d, head_h))
    return dict(d=float(d), pitch=pitch, screw_major=d - gap / 2.0, nut_major=d + gap / 2.0, depth=0.5413 * pitch, crest=pitch / 8.0, head_d=head_d, head_h=head_h,
                head_chamfer=0.1 * d, recess_af=float(d), recess_h=d / 2.0, fade=pitch, nut_af=nut_af, nut_h=nut_h, nut_mouth_d=d + gap / 2.0 + 0.4 * pitch,
                nut_corner_d=1.155 * nut_af, nut_chamfer=d / 8.0)


#: econ's figures, 2026-12-30: head 2 d x 1.1 d, 0.3 mm of play, nuts of ISO 4032's width, 1.25 d high
M6, M8 = size(6, 1.0, 0.3, 10.0, 7.5, 12.0, 6.6), size(8, 1.25, 0.3, 13.0, 10.0, 16.0, 8.8)
M10, M12 = size(10, 1.5, 0.3, 16.0, 12.5, 20.0, 11.0), size(12, 1.75, 0.3, 18.0, 15.0, 24.0, 13.2)
M16 = size(16, 2.0, 0.3, 24.0, 20.0, 32.0, 17.6)
SIZES = {'M6': M6, 'M8': M8, 'M10': M10, 'M12': M12, 'M16': M16}
#: econ, 2026-12-30: ONE FLAT along the whole screw, head and thread, so that it prints lying with nothing overhanging and no supports: the plane's
#: distance from the axis, and the smaller recess that leaves room for it (across flats, depth). The core of the thread is not touched.
FLAT = {'M6': (2.60, 4.0, 4.6), 'M8': (3.52, 5.0, 6.2), 'M10': (4.44, 6.0, 7.7), 'M12': (5.36, 8.0, 9.2), 'M16': (7.28, 12.0, 12.3)}
#: econ, 2026-12-30: steady pull (N) one screw may carry for 10 years at 30 C, margin 2; planning figures from other makers' PLA. The tilted ones are a
#: model only, no test exists: from 45 degrees up no better than standing. A flat keeps the lying figure.
STEADY_N = {(m, how): n for m, row in {'M6': (20.9, 7.2, 3.6), 'M8': (38.8, 13.3, 6.7), 'M10': (62.1, 21.4, 10.7), 'M12': (91.0, 31.3, 15.7), 'M16': (172.0, 59.0, 30.0)}.items()
            for how, n in (('lying', row[0]), ('tilted 30', row[1]), ('tilted 45', row[2]), ('standing', row[2]))}

#: econ, 2026-12-30: the most a flatted screw may be tightened to (N m). The side of the recess next to the flat is thin (0.6 mm on the M6) and is NOT
#: counted: five sides carry it. The driver's clutch is the limit, not the bit. M6: tighten to 0.15, clamp is not counted on anyway.
TORQUE_NM = {'M6': 0.20, 'M8': 0.43, 'M10': 0.78, 'M12': 1.66, 'M16': 4.59}
TIGHTEN_NM = {'M6': 0.15}


def flatted(name):
    """The figures of a size with its flat: size() plus flat_at and the smaller recess. One side of the hexagon faces the flat."""
    at, af, deep = FLAT[name]
    f = SIZES[name]
    if at <= f['screw_major'] / 2.0 - f['depth'] or at <= af / 2.0:
        raise ValueError('flatted: a plane %g mm from the axis cuts into the core or the recess of %s' % (at, name))
    return dict(f, flat_at=at, recess_af=af, recess_h=deep)


def choose(joint, steady_n, use):
    """Which sizes serve ONE joint? joint: dict(pull_n: steady pull on one screw; print: how the screw is printed; nut_room_mm: thickness the
    nut lies in; wall_mm: plastic to leave on its thin side, the other side open; head_room_mm: widest head; sink_mm: deepest head).
    steady_n: {(size, print): steady pull one screw may carry}. use: the share of it that may be taken.
    -> {size: dict(verdict 'serves' | 'does not' | 'not known', why [words], used)}; the smallest that serves is the first to take."""
    if set(joint) != {'pull_n', 'print', 'nut_room_mm', 'wall_mm', 'head_room_mm', 'sink_mm'} or not joint['pull_n'] >= 0 or not 0 < use <= 1:
        raise ValueError('choose: state pull_n, print, nut_room_mm, wall_mm, head_room_mm and sink_mm, and a use above 0 up to 1')
    out = {}
    for name, f in SIZES.items():
        why = []
        if f['nut_af'] + joint['wall_mm'] > joint['nut_room_mm'] + 1e-9:
            why.append('a %g mm nut and %g mm of wall need more than %g mm' % (f['nut_af'], joint['wall_mm'], joint['nut_room_mm']))
        if f['head_d'] > joint['head_room_mm'] + 1e-9 or f['head_h'] > joint['sink_mm'] + 1e-9:
            why.append('a %g x %g mm head does not go into %g x %g mm' % (f['head_d'], f['head_h'], joint['head_room_mm'], joint['sink_mm']))
        n = steady_n.get((name, joint['print']))
        if n is not None and joint['pull_n'] > n * use * (1 + 1e-9):
            why.append('%.1f N on a screw allowed %.1f N' % (joint['pull_n'], n * use))
        out[name] = dict(verdict='does not' if why else 'not known' if n is None else 'serves', used=None if n is None else joint['pull_n'] / n,
                         why=why or (['no steady pull is held for %s printed %s' % (name, joint['print'])] if n is None else []))
    return out


def as_printed(name, how, flat, gap=None):
    """One size as it is to be printed, every choice open (Dustin 2026-12-30: use the flat-sided screw, "make sure that option is configurable in the
    generator"). how: 'lying' | 'tilted 30' | 'tilted 45' | 'standing'. flat: True = the settled flat, a number = the plane's distance from the axis in
    mm, False = none (lying, the shank then needs supports). Only a lying screw takes a flat. gap: play on the diameter between screw and nut in mm,
    all of it given to the nut (None = the size's own), so that one screw can be tried in several nuts."""
    if how not in ('lying', 'tilted 30', 'tilted 45', 'standing'):
        raise ValueError("as_printed: how is 'lying', 'tilted 30', 'tilted 45' or 'standing' (got %r)" % (how,))
    if flat is not False and how != 'lying':
        raise ValueError('as_printed: a flat is for a screw printed lying, not %s' % how)
    f = dict(SIZES[name])
    if flat is not False:
        f = flatted(name)
        if flat is not True:
            if isinstance(flat, bool) or not isinstance(flat, (int, float)) or not max(f['screw_major'] / 2.0 - f['depth'], f['recess_af'] / 2.0) < flat < f['screw_major'] / 2.0:
                raise ValueError('as_printed: a flat of %s lies between %.2f mm (the core, the recess) and %.2f mm (the crests) from the axis, got %r' % (
                    name, max(f['screw_major'] / 2.0 - f['depth'], f['recess_af'] / 2.0), f['screw_major'] / 2.0, flat))
            f['flat_at'] = float(flat)
    if gap is not None:
        if isinstance(gap, bool) or not isinstance(gap, (int, float)) or not 0 < gap < 2 * f['depth']:
            raise ValueError('as_printed: the gap is above 0 and less than the thread is deep')
        f['nut_mouth_d'] += f['screw_major'] + gap - f['nut_major']
        f['nut_major'] = f['screw_major'] + gap
    return f


def _angles(n):
    if n % 6 or n < 24:
        raise ValueError('n: a multiple of 6, 24 or more, so that a hexagon keeps its corners')
    return np.arange(n) * 2 * math.pi / n


def _hexagon(af, a, corner_d=None):
    """Radius of a hexagon `af` across flats at the angles a, a corner at 0; cut to a circle corner_d if given."""
    r = af / 2.0 / np.cos((a % (math.pi / 3)) - math.pi / 6)
    return r if corner_d is None else np.minimum(r, corner_d / 2.0)


def _thread(f, a, z):
    """How far below its crest the 60 degree thread lies at angle a and height z (0 .. depth), right hand."""
    s = (z / f['pitch'] - a / (2 * math.pi) + 0.5) % 1.0 - 0.5
    return np.clip((np.abs(s) * f['pitch'] - f['crest'] / 2.0) * math.sqrt(3), 0.0, f['depth'])


def _ring(r, a, z):
    return np.stack([r * np.cos(a), r * np.sin(a), np.broadcast_to(z, a.shape)], axis=1)


def _flat(rings, at):
    """Cut every ring by the plane `at` from the axis, facing 30 degrees (the middle of a side of the hexagon)."""
    e = np.array([math.cos(math.pi / 6), math.sin(math.pi / 6), 0.0])
    out = []
    for r in rings:
        k = r @ e
        s = np.where(k > at, at / np.where(k > at, k, 1.0), 1.0)
        out.append(r * np.stack([s, s, np.ones_like(s)], axis=1))
    return out


def _steps(lo, hi, dz):
    return np.linspace(lo, hi, max(2, int(math.ceil((hi - lo) / dz)) + 1))


def screw(f, length, n, dz):
    a = _angles(n)
    one, R, h, c = np.ones(n), f['head_d'] / 2.0, f['head_h'], f['head_chamfer']
    hexa, minor = _hexagon(f['recess_af'], a), f['screw_major'] / 2.0 - f['depth']
    rings = [_ring(0 * one, a, -h + f['recess_h']), _ring(hexa, a, -h + f['recess_h']), _ring(hexa, a, -h), _ring((R - c) * one, a, -h),
             _ring(R * one, a, -h + c), _ring(R * one, a, 0.0)]
    for z in _steps(0.0, length, dz):
        down = _thread(f, a, z)
        down = f['depth'] - (f['depth'] - down) * min(1.0, z / f['fade'])                # the thread fades out at the head
        r = np.minimum(f['screw_major'] / 2.0 - down, minor + (length - z))               # 45 degree end
        rings.append(_ring(r, a, z))
    rings.append(_ring(0 * one, a, length))
    return _flat(rings, f['flat_at']) if 'flat_at' in f else rings


def nut(f, n, dz, square=False):
    """square: four-sided, as econ's nuts for the slots of the printed unit are (2026-12-30): no angle to find, and its flat fills the slot to the inner face,
    where a six-sided one would stand out corner first. n is then a multiple of 24."""
    if square and n % 24:
        raise ValueError('nut: n a multiple of 24 keeps the corners of a square one')
    a = _angles(n)
    corner = f['nut_af'] * math.sqrt(2) - 1.0 if square else f['nut_corner_d']
    h, c, m = f['nut_h'], f['nut_chamfer'], f['nut_mouth_d'] / 2.0
    flat = f['nut_af'] / 2.0 / np.cos((a + math.pi / 4) % (math.pi / 2) - math.pi / 4) if square else None
    out, cut = np.minimum(flat, corner / 2.0) if square else _hexagon(f['nut_af'], a, corner), corner / 2.0 - c
    low = np.minimum(out, cut)
    rings = [_ring(low, a, 0.0)] + [_ring(np.minimum(out, cut + z), a, z) for z in (c / 2, c)]
    rings += [_ring(np.minimum(out, cut + h - z), a, z) for z in (h - c, h - c / 2)] + [_ring(low, a, h)]
    for z in _steps(0.0, h, dz)[::-1]:
        rings.append(_ring(np.maximum(f['nut_major'] / 2.0 - _thread(f, a, z), m - min(z, h - z)), a, z))
    return rings


def mesh(rings, hollow):
    """Triangles between neighbouring rings. hollow: the last ring joins the first (a nut); else both ends are points."""
    pts = [np.asarray(r) for r in rings]
    pairs = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if hollow else [])
    out = []
    for p, q in pairs:
        p1, q1 = np.roll(p, -1, axis=0), np.roll(q, -1, axis=0)
        out += [np.stack([p, p1, q1], axis=1), np.stack([p, q1, q], axis=1)]
    t = np.concatenate(out)
    area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
    return t[area > 1e-12]


def volume(tri):
    return float(np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)


def open_edges(tri):
    """Edges not met once in each direction; 0 = a closed surface, all facing the same way."""
    keys = np.round(tri.reshape(-1, 3) * 1e6).astype(np.int64)
    _, ids = np.unique(keys, axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3)
    e = np.concatenate([ids[:, [0, 1]], ids[:, [1, 2]], ids[:, [2, 0]]])
    e = e[e[:, 0] != e[:, 1]]
    seen = {}
    for x, y in e.tolist():
        seen[(x, y)] = seen.get((x, y), 0) + 1
    return sum(1 for (x, y), k in seen.items() if seen.get((y, x), 0) != k)


def write_stl(tri, path):
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n = n / np.linalg.norm(n, axis=1, keepdims=True)
    rec = np.zeros(len(tri), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    rec['n'], rec['v'] = n, tri
    with open(path, 'wb') as fh:
        fh.write(b'printed screw or nut, mm'.ljust(80, b' ') + struct.pack('<I', len(tri)) + rec.tobytes())
