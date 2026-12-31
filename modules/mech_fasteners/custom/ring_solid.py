"""
@module mech_fasteners.custom.ring_solid

A solid as a closed stack of rings: each ring is one trip round the z axis with its own radius (and height) at every
angle. Threads, heads, hexagons, six-lobe and cross profiles, sockets and shanks are all such rings, so a whole screw or
driver bit is one watertight surface with no boolean cuts and no geometry library.

  Ring     dict(th [N], r [N], z [N])   radians, mm, mm
  mesh(rings)                 the closed triangle mesh: first and last rings are closed onto the axis
  volume_mm3 / centroid / box / open_edges / inertia   from the triangles themselves
  glb_bytes(...)              one glTF 2.0 binary, through the framework's own writer

Every ring must be star-shaped about the axis (one radius per angle): true of every drive and thread here.
"""
import math
import os
import tempfile

import numpy as np


def uniform(n):
    return np.arange(n) * 2.0 * math.pi / n


def ring(r, z, n, th=None):
    th = uniform(n) if th is None else np.asarray(th, float)
    return dict(th=th, r=np.broadcast_to(np.asarray(r, float), (n,)).copy(),
                z=np.broadcast_to(np.asarray(z, float), (n,)).copy())


def mesh(rings):
    """rings in order along the surface, starting on the axis at the lowest z and walking outside first ->
    (points [m, 3] mm, triangles [k, 3]) with outward faces"""
    n = len(rings[0]['th'])
    if any(len(q['th']) != n for q in rings):
        raise ValueError('every ring of a solid needs the same number of points')
    if any((q['r'] <= 0).any() for q in rings):
        raise ValueError('a ring has a radius of zero or less')
    pts = [np.array([[0.0, 0.0, rings[0]['z'].mean()]])]
    for q in rings:
        pts.append(np.column_stack([q['r'] * np.cos(q['th']), q['r'] * np.sin(q['th']), q['z']]))
    pts.append(np.array([[0.0, 0.0, rings[-1]['z'].mean()]]))
    P = np.vstack(pts)
    j = np.arange(n)
    k = (j + 1) % n
    tri = [np.column_stack([np.zeros(n, int), 1 + k, 1 + j])]
    for i in range(len(rings) - 1):
        a, b = 1 + i * n, 1 + (i + 1) * n
        tri.append(np.column_stack([a + j, a + k, b + k]))
        tri.append(np.column_stack([a + j, b + k, b + j]))
    a = 1 + (len(rings) - 1) * n
    tri.append(np.column_stack([a + j, a + k, np.full(n, len(P) - 1)]))
    return P, np.vstack(tri)


def mesh_through(rings):
    """a part with a hole right through (a nut): the rings go round the section, up the outside and down the inside, and the last
    joins the first"""
    n = len(rings[0]['th'])
    P = np.vstack([np.column_stack([q['r'] * np.cos(q['th']), q['r'] * np.sin(q['th']), q['z']]) for q in rings])
    j, tri = np.arange(n), []
    k = (j + 1) % n
    for i in range(len(rings)):
        a, b = i * n, ((i + 1) % len(rings)) * n
        tri += [np.column_stack([a + j, a + k, b + k]), np.column_stack([a + j, b + k, b + j])]
    return P, np.vstack(tri)


def stl_bytes(P, T, name):
    """binary STL in mm"""
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    N = np.cross(B - A, C - A)
    ln = np.linalg.norm(N, axis=1)
    keep = ln > 1e-12
    rec = np.zeros(int(keep.sum()), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    rec['n'] = N[keep] / ln[keep][:, None]
    rec['v'] = np.stack([A[keep], B[keep], C[keep]], axis=1)
    return ('mm; %s' % name).encode()[:80].ljust(80) + np.uint32(len(rec)).tobytes() + rec.tobytes()


def _tetra(P, T):
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    return A, B, C, np.einsum('ij,ij->i', A, np.cross(B, C)) / 6.0


def volume_mm3(P, T):
    return float(_tetra(P, T)[3].sum())


def centroid(P, T):
    A, B, C, v = _tetra(P, T)
    return ((A + B + C) / 4.0 * v[:, None]).sum(axis=0) / v.sum()


def inertia_about_axis(P, T):
    """integral of (x2 + y2) dV about z, mm5 (times density = the turning inertia of the part)"""
    A, B, C, v = _tetra(P, T)
    s = 0.0
    for q in (0, 1):
        a, b, c = A[:, q], B[:, q], C[:, q]
        s += (v / 10.0 * (a * a + b * b + c * c + a * b + b * c + c * a)).sum()
    return float(s)


def box(P):
    return [float(x) for x in P.min(axis=0)], [float(x) for x in P.max(axis=0)]


def open_edges(T):
    """edges not shared by exactly two triangles in opposite directions: 0 for a closed, consistently turned surface"""
    e = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    m = int(T.max()) + 1
    f = np.sort(e[:, 0].astype(np.int64) * m + e[:, 1])
    b = np.sort(e[:, 1].astype(np.int64) * m + e[:, 0])
    return int((np.unique(f).size != f.size)) + int(np.setxor1d(f, b).size)


def shaded(P, T, crease_deg):
    """(positions, normals, indices) for display: normals are averaged over neighbouring faces that meet at less than
    the crease angle, so threads and flanks look smooth and edges stay sharp"""
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    fn = np.cross(B - A, C - A)
    ln = np.linalg.norm(fn, axis=1)
    keep = ln > 1e-12
    T, fn, ln = T[keep], fn[keep], ln[keep]
    un = fn / ln[:, None]
    lim = math.cos(math.radians(crease_deg))
    corner = T.reshape(-1)
    face = np.repeat(np.arange(len(T)), 3)
    order = np.argsort(corner, kind='stable')
    cs, fs = corner[order], face[order]
    start = np.concatenate([[0], np.nonzero(np.diff(cs))[0] + 1, [len(cs)]])
    N = np.zeros((len(corner), 3))
    for a, b in zip(start[:-1], start[1:]):
        f = fs[a:b]
        w = (un[f] @ un[f].T > lim).astype(float)
        N[order[a:b]] = w @ fn[f]
    N /= np.linalg.norm(N, axis=1)[:, None]
    key = np.column_stack([corner, np.round(N * 512).astype(int)])        # corners with one point and one normal merge
    _u, first, idx = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return P[corner][first], N[first], np.asarray(idx).reshape(-1)


def glb_bytes(P, T, name, extras=None, crease_deg=35.0):
    """the part as one glTF 2.0 binary in metres, node name = the row's name; colour is display only"""
    from materialsScience.solenoid_study_export import build_glb
    pos, nor, idx = shaded(P, T, crease_deg)
    part = dict(id=name, role='armature', partRef=(extras or {}).get('partRef', name), displayName=name,
                material=(extras or {}).get('material', ''), mesh=(pos * 1e-3, nor, idx, 4))
    fd, path = tempfile.mkstemp(suffix='.glb')
    os.close(fd)
    try:
        build_glb([part], path, scene_extras=extras or {})
        with open(path, 'rb') as f:
            return f.read()
    finally:
        os.unlink(path)
