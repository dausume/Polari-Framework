"""
@module shelving.custom.printed_screw

The printed screw and its nut as closed surfaces, from stated figures (econ's M6 x 1 for printed PLA, 2026-12-30: M6). Every
cross-section of both is star-shaped about the axis, so each surface is one grid of rings (the same angles in every ring) and is closed
by construction; no solid modeller is needed.

  screw(f, length, n, dz) / nut(f, n, dz)   -> [rings]    mesh(rings, hollow) -> triangles (m, 3, 3)
  volume(tri), open_edges(tri), write_stl(tri, path)

Screw: axis z, the head's bearing face at z = 0, head below it, shank up to z = length. Nut: z = 0 to its height. Both threads have a crest
at z = 0, angle 0 (the nut's shape is the screw's, moved out by the clearance): put together at the same turn they stand clear all round. mm.
"""
import math
import struct

import numpy as np

#: M6 x 1 printed: screw major 5.85, nut major 6.15 (0.3 mm on the diameter); depth 0.541; crest flat 0.125, root flat 0.25
M6 = dict(pitch=1.0, screw_major=5.85, nut_major=6.15, depth=0.5415, crest=0.125, head_d=12.0, head_h=6.6, head_chamfer=0.6, recess_af=6.0,
          recess_h=3.0, fade=1.0, nut_af=10.0, nut_h=7.5, nut_mouth_d=6.55, nut_corner_d=11.55, nut_chamfer=0.75)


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
    return rings + [_ring(0 * one, a, length)]


def nut(f, n, dz):
    a = _angles(n)
    h, c, m = f['nut_h'], f['nut_chamfer'], f['nut_mouth_d'] / 2.0
    out, cut = _hexagon(f['nut_af'], a, f['nut_corner_d']), f['nut_corner_d'] / 2.0 - c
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
