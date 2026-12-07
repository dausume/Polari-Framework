"""
@module mech.custom.animation.meshes

Display meshes (binary STL in the part frame, mm). Display only: the proof is on the B-rep solids. Used by the
director for bounds and visibility rays, by the viewer for embedding, and by the fixture writer.
"""
import hashlib
import math
import struct
from pathlib import Path

import numpy as np


def read_stl(path):
    """(triangles float32 [n,3,3]) from a binary STL (ASCII STL also accepted)."""
    data = Path(path).read_bytes()
    if len(data) >= 84:
        n = struct.unpack('<I', data[80:84])[0]
        if 84 + 50 * n == len(data):
            rec = np.frombuffer(data, dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), count=n, offset=84)
            return np.array(rec['v'], dtype=np.float32)
    text = data.decode('ascii', 'replace')
    vs = [list(map(float, ln.split()[1:4])) for ln in text.splitlines() if ln.strip().startswith('vertex')]
    return np.array(vs, dtype=np.float32).reshape(-1, 3, 3)


def write_stl(path, tris):
    tris = np.asarray(tris, dtype=np.float32).reshape(-1, 3, 3)
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm = np.where(ln > 0, nrm / np.maximum(ln, 1e-30), 0).astype(np.float32)
    rec = np.zeros(len(tris), dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]))
    rec['n'], rec['v'] = nrm, tris
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(b'polari assembly-animation display mesh'.ljust(80, b' ') + struct.pack('<I', len(tris)) + rec.tobytes())


def indexed(tris, decimals=4):
    """(vertices [m,3] float32, faces [n,3] uint32) with duplicate corners merged."""
    flat = np.round(tris.reshape(-1, 3), decimals)
    verts, inv = np.unique(flat, axis=0, return_inverse=True)
    return verts.astype(np.float32), inv.reshape(-1, 3).astype(np.uint32)


def box(sx, sy, sz, center=(0, 0, 0)):
    c = np.array(center, dtype=float)
    h = np.array([sx, sy, sz], dtype=float) / 2
    v = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], dtype=float) * h + c
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return v[np.array(f)]


def cylinder(r, h, n=24, z0=0.0):
    """Axis +Z from z0 to z0 + h."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = np.stack([r * np.cos(a), r * np.sin(a)], 1)
    tris = []
    for i in range(n):
        j = (i + 1) % n
        p0, p1 = ring[i], ring[j]
        b0, b1, t0, t1 = [*p0, z0], [*p1, z0], [*p0, z0 + h], [*p1, z0 + h]
        tris += [[b0, b1, t1], [b0, t1, t0], [[0, 0, z0], b1, b0], [[0, 0, z0 + h], t0, t1]]
    return np.array(tris, dtype=float)


class MeshCache:
    """One loaded mesh per variant (many bodies share a variant)."""

    def __init__(self, folder):
        self.folder, self.by_path = Path(folder), {}

    def get(self, rel):
        if rel not in self.by_path:
            p = self.folder / rel
            tris = read_stl(p)
            if not len(tris):
                raise ValueError('empty mesh ' + rel)
            lo, hi = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
            self.by_path[rel] = dict(tris=tris, lo=lo.astype(float), hi=hi.astype(float),
                                     sha256=hashlib.sha256(p.read_bytes()).hexdigest(), path=str(p))
        return self.by_path[rel]

    def corners(self, rel):
        m = self.get(rel)
        lo, hi = m['lo'], m['hi']
        return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])

    def samples(self, rel, k=24):
        """Up to k surface points of the mesh (triangle centroids, spread evenly), part frame."""
        t = self.get(rel)['tris']
        c = t.mean(1)
        idx = np.linspace(0, len(c) - 1, min(k, len(c))).astype(int)
        v = np.unique(np.round(t.reshape(-1, 3), 3), axis=0)
        vi = np.linspace(0, len(v) - 1, min(k, len(v))).astype(int)
        cen = c.mean(0)
        # vertices pulled 1% toward the centre so a ray to them is not stopped by the part's own neighbours' faces
        return np.concatenate([c[idx], v[vi] * 0.99 + cen * 0.01])


def cluster_decimate(tris, cells=12):
    """Display LOD by vertex clustering: snap vertices to a grid of `cells` per longest side and drop collapsed
    triangles. Error bound (every vertex moves at most): half a cell diagonal = sqrt(3)/2 * longest side / cells,
    i.e. 7.2% of the longest side at 12 cells. Display only (physical_geometry_usable False)."""
    tris = np.asarray(tris, dtype=np.float64)
    v = tris.reshape(-1, 3)
    lo, hi = v.min(0), v.max(0)
    cell = float((hi - lo).max()) / cells or 1.0
    key = np.floor((v - lo) / cell).astype(np.int64)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    sums = np.zeros((len(uniq), 3))
    np.add.at(sums, inv, v)
    cnt = np.bincount(inv, minlength=len(uniq))[:, None]
    rep = sums / cnt
    f = inv.reshape(-1, 3)
    keep = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    f = f[keep]
    f = np.unique(np.sort(f, 1), axis=0, return_index=True)[1]
    out = rep[inv.reshape(-1, 3)[keep][np.sort(f)]]
    return out.astype(np.float32), dict(cells=cells, error_bound_mm=round(math.sqrt(3) / 2 * cell, 4),
                                       triangles_in=int(len(tris)), triangles_out=int(len(out)))
