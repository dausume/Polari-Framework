"""
@module ornament.custom.part_view

An engraving of a real part (Dustin 2026-12-30: "detailed engravings we derive from a 2D snapshot of the real part from our generators"): the part's
own mesh, as its generator draws it, is looked at from one side and turned into lines (outline, edges, thread crests) or into a flat relief.

  mesh       from the STL or glTF file a generator's analysis returns
  look       every surface point nearest the eye, on a grid: how deep, and which way it faces
  cut        the half in front of the part's middle plane taken away, the cut face filled and hatched: shows an inside thread
  lines      where depth jumps or the surface turns sharply between neighbours, thickened to the line width asked
"""
import base64
import json
import math
import struct

import numpy as np

VIEWS = ('side', 'above', 'below', 'slant', 'slant-below', 'cut')      # above / below: along the part's own axis, z, down or up


def mesh(file):
    """(points mm, triangles) from {format, contentBase64, units}"""
    raw = base64.b64decode(file['contentBase64'])
    if file['format'] == 'stl':
        n = struct.unpack('<I', raw[80:84])[0]
        V = np.frombuffer(raw, np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]), n, 84)['v'].reshape(-1, 3).astype(float)
        return V, np.arange(3 * n).reshape(-1, 3)
    if file['format'] != 'glb' or raw[:4] != b'glTF':
        raise ValueError('a part is read from stl or glb, not %r' % file['format'])
    size = struct.unpack('<I', raw[12:16])[0]
    doc, blob = json.loads(raw[20:20 + size]), raw[28 + size:]
    kind = {5121: '<u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}

    def read(i):
        a = doc['accessors'][i]
        v = doc['bufferViews'][a['bufferView']]
        w = {'SCALAR': 1, 'VEC3': 3}[a['type']]
        t = np.dtype(kind[a['componentType']])
        if v.get('byteStride') not in (None, w * t.itemsize):
            raise ValueError('interleaved glTF is not read')
        return np.frombuffer(blob, t, a['count'] * w, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, w)
    P, T, at = [], [], 0
    for m in doc['meshes']:
        for q in m['primitives']:
            p = read(q['attributes']['POSITION']).astype(float)
            t = read(q['indices']).reshape(-1, 3).astype(int) if 'indices' in q else np.arange(len(p)).reshape(-1, 3)
            P.append(p)
            T.append(t + at)
            at += len(p)
    return np.vstack(P) * (1000.0 if file.get('units') == 'm' else 1.0), np.vstack(T)


def turned(P, view, spin_deg):
    """points in eye coordinates: x right, y up, z towards the eye"""
    a = math.radians(spin_deg)
    c, s = math.cos(a), math.sin(a)
    Q = np.column_stack([P[:, 0] * c - P[:, 1] * s, P[:, 0] * s + P[:, 1] * c, P[:, 2]])
    if view in ('side', 'cut'):
        return np.column_stack([Q[:, 0], Q[:, 2], -Q[:, 1]])
    if view in ('above', 'below'):
        k = 1.0 if view == 'above' else -1.0
        return np.column_stack([Q[:, 0], k * Q[:, 1], k * Q[:, 2]])
    e = math.radians(28.0 if view == 'slant' else -28.0)
    y, z = Q[:, 2], -Q[:, 1]
    return np.column_stack([Q[:, 0], y * math.cos(e) - z * math.sin(e), y * math.sin(e) + z * math.cos(e)])


def look(E, T, w, h, px, scale, cut):
    """(depth [ny, nx], -inf = nothing; normals [ny, nx, 3]; the cut face [ny, nx]) of a part drawn `scale` times its size, in the middle of w x h"""
    nx, ny = int(round(w / px)), int(round(h / px))
    m, M = E.min(0), E.max(0)
    mid = (m + M) / 2.0
    A = (E - mid) * scale
    A[:, 0] += w / 2.0
    A[:, 1] += h / 2.0
    tri = A[T]
    N = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(N, axis=1)
    keep = ln > 1e-12
    tri, N = tri[keep], N[keep] / ln[keep][:, None]
    depth, face = np.full(nx * ny, -np.inf), np.zeros((nx * ny, 3))
    span = np.max([np.linalg.norm(tri[:, i, :2] - tri[:, j, :2], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))], axis=0)
    steps = np.maximum(1, np.ceil(span / px * 1.5)).astype(int)
    for n in np.unique(steps):
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
        ok = i + j <= n
        u, v = i[ok] / n, j[ok] / n
        idx = np.nonzero(steps == n)[0]
        for part in np.array_split(idx, max(1, len(idx) * len(u) // 2000000 + 1)):
            t = tri[part]
            q = t[:, None, 0] + u[None, :, None] * (t[:, None, 1] - t[:, None, 0]) + v[None, :, None] * (t[:, None, 2] - t[:, None, 0])
            who = np.repeat(part, len(u))
            q = q.reshape(-1, 3)
            x, y = np.floor(q[:, 0] / px).astype(int), np.floor(q[:, 1] / px).astype(int)
            good = (x >= 0) & (x < nx) & (y >= 0) & (y < ny)
            if cut:
                good &= q[:, 2] <= 1e-9
            c, z, who = (y * nx + x)[good], q[good, 2], who[good]
            o = np.argsort(z, kind='stable')
            c, z, who = c[o], z[o], who[o]
            last = np.full(nx * ny, -1)
            last[c] = np.arange(len(c))
            f = np.nonzero(last >= 0)[0]
            b = z[last[f]] > depth[f]
            f, l_ = f[b], last[f[b]]
            depth[f], face[f] = z[l_], N[who[l_]]
    solid = np.zeros((ny, nx), bool)
    if cut:
        # where the middle plane goes through material: between every odd and even crossing along each row
        z = tri[:, :, 2]
        cross = (z.min(1) < 0) & (z.max(1) >= 0)
        rows = [[] for _ in range(ny)]
        for t in tri[cross]:
            p = []
            for a, b in ((0, 1), (1, 2), (2, 0)):
                za, zb = t[a, 2], t[b, 2]
                if (za < 0) != (zb < 0):
                    p.append(t[a] + (t[b] - t[a]) * (za / (za - zb)))
            if len(p) == 2:
                (x0, y0), (x1, y1) = p[0][:2], p[1][:2]
                if y0 > y1:
                    x0, y0, x1, y1 = x1, y1, x0, y0
                for r in range(max(0, math.ceil(y0 / px - 0.5)), min(ny, math.ceil(y1 / px - 0.5))):
                    rows[r].append(x0 + (x1 - x0) * ((r + 0.5) * px - y0) / (y1 - y0))
        for r, xs in enumerate(rows):
            xs = sorted(xs)
            for a, b in zip(xs[0::2], xs[1::2]):
                solid[r, max(0, int(round(a / px))):min(nx, int(round(b / px)))] = True
    D, F = depth.reshape(ny, nx), face.reshape(ny, nx, 3)
    D[solid], F[solid] = 0.0, (0.0, 0.0, 1.0)
    return D, F, solid


def lines(D, F, solid, px, line_mm, crease_deg, hatch_mm, valleys=True):
    """0 to 1: the lines, `line_mm` wide. valleys=False leaves out edges that lie in a groove, such as a thread's root"""
    from scipy.ndimage import distance_transform_edt, find_objects, label
    seen = np.isfinite(D)
    Z = np.where(seen, D, -1e6)
    E = np.zeros(D.shape, bool)
    cos = math.cos(math.radians(crease_deg))
    for ax in (0, 1):
        a, b = [slice(None)] * 2, [slice(None)] * 2
        a[ax], b[ax] = slice(None, -1), slice(1, None)
        a, b = tuple(a), tuple(b)
        jump = np.abs(Z[a] - Z[b])
        # a slope seen edge-on also changes depth fast: only a jump the surface itself does not explain counts
        steep = px * np.maximum(1.0, 1.0 / np.maximum(0.12, np.minimum(np.abs(F[a][..., 2]), np.abs(F[b][..., 2])))) * 2.5
        turn = (F[a] * F[b]).sum(-1) < cos
        if not valleys:
            k = 1 if ax == 0 else 0                                     # rows run up the picture, columns to the right
            turn &= (F[b][..., k] - F[a][..., k]) > 0                   # the surface turns away from the eye on both sides
        both = seen[a] & seen[b]
        hit = (seen[a] != seen[b]) | (both & ((jump > steep) | turn)) | (solid[a] != solid[b])
        E[a] |= hit
    spots, _n = label(E, np.ones((3, 3)))                               # specks are the grid's doing, not the part's
    for i, box in enumerate(find_objects(spots), 1):
        if max(q.stop - q.start for q in box) * px < 2.5 * line_mm:
            E[box][spots[box] == i] = False
    if solid.any() and hatch_mm:
        y, x = np.nonzero(solid)
        on = ((x + y) * px / math.sqrt(2) % hatch_mm) < px / math.sqrt(2) * 1.01
        E[y[on], x[on]] = True
    away = distance_transform_edt(~E) * px
    return np.clip((line_mm / 2.0 - away) / px + 0.5, 0.0, 1.0)


def flat_relief(D):
    """0 to 1: the part itself pressed flat, nearest = 1"""
    seen = np.isfinite(D)
    lo, hi = D[seen].min(), D[seen].max()
    return np.where(seen, 0.25 + 0.75 * (np.where(seen, D, lo) - lo) / max(1e-9, hi - lo), 0.0)


def crowded(Z, px, line_mm):
    """lines run together, against all the lines' area: blobs thicker than a line and a half, and gaps inside the picture narrower than a third of one"""
    from scipy.ndimage import binary_fill_holes, distance_transform_edt
    ink = Z > 0.5
    if not ink.any() or ink.all():
        return 0.0
    core = distance_transform_edt(ink) * px >= 0.75 * line_mm + px
    blob = ink & (distance_transform_edt(~core) * px <= 0.75 * line_mm) if core.any() else np.zeros_like(ink)
    ground = ~ink
    wide = distance_transform_edt(ground) * px >= line_mm / 6.0 + px
    free = distance_transform_edt(~wide) * px <= line_mm / 6.0 + 2 * px if wide.any() else np.zeros_like(ink)
    return float((blob.sum() + (ground & ~free & binary_fill_holes(ink)).sum()) / ink.sum())


def best_view(P, w, h, squat=1.3, gain=1.3):
    """(view, roll) when nobody says: a squat part (a nut, a washer) at a slant, since from the side it is only a box; a long one from the side, and on its
    side where that draws it clearly larger"""
    x, y, z = P.max(0) - P.min(0)
    if z < squat * max(x, y):
        return 'slant', 0.0
    up, over = min(w / x, h / z), min(w / z, h / x)
    return 'side', 90.0 if over > gain * up else 0.0


def _eye(P, view, spin_deg, roll_deg):
    E = turned(P, view, spin_deg)
    if roll_deg:                                                        # laid over in the picture: 90 = on its side, 180 = upside down
        a = math.radians(roll_deg)
        E = np.column_stack([E[:, 0] * math.cos(a) - E[:, 1] * math.sin(a), E[:, 0] * math.sin(a) + E[:, 1] * math.cos(a), E[:, 2]])
    return E


def _rows_of(n):
    """every way to break n pictures, kept in order, into rows"""
    for cuts in range(1 << (n - 1)):
        rows, row = [], [0]
        for i in range(1, n):
            if cuts >> (i - 1) & 1:
                rows.append(row)
                row = []
            row.append(i)
        yield rows + [row]


def collage(items, w, h, px, line_mm, margin_mm, gap_mm, same_scale=True):
    """items: [(P, T, view, spin, roll)] -> one picture as `engraving` gives, with all of them side by side, in the rows that draw them largest. At one
    scale unless told otherwise, so that sizes can be compared"""
    size = [np.ptp(_eye(P, v, s, r), axis=0)[:2] for P, _T, v, s, r in items]
    W, H = w - 2 * margin_mm, h - 2 * margin_mm
    best = None
    for rows in _rows_of(len(items)):
        room = H - gap_mm * (len(rows) - 1)
        wide = min(W - gap_mm * (len(r) - 1) for r in rows)
        if room <= 0 or wide <= 0:
            continue
        if same_scale:
            k = min([(W - gap_mm * (len(r) - 1)) / sum(size[i][0] for i in r) for r in rows] + [room / sum(max(size[i][1] for i in r) for r in rows)])
            K = [k] * len(items)
        else:
            K = [None] * len(items)
            for r in rows:
                for i in r:
                    K[i] = min((W - gap_mm * (len(r) - 1)) / len(r) / size[i][0], room / len(rows) / size[i][1])
            k = min(K)
        if best is None or k > best[0] * (1 + 1e-9):
            best = (k, K, rows)
    if best is None:
        raise ValueError('%d pictures with %.3g mm between them do not go into %.3g x %.3g mm' % (len(items), gap_mm, w, h))
    k, K, rows = best
    ny, nx = int(round(h / px)), int(round(w / px))
    Z, R, got = np.zeros((ny, nx)), np.zeros((ny, nx)), []
    tall = [max(size[i][1] * K[i] for i in r) for r in rows]
    y = h - margin_mm - max(0.0, H - sum(tall) - gap_mm * (len(rows) - 1)) / 2.0
    for r, t in zip(rows, tall):
        used = sum(size[i][0] * K[i] for i in r) + gap_mm * (len(r) - 1)
        x = (w - used) / 2.0
        for i in r:
            P, T, v, s, ro = items[i]
            a, b = size[i] * K[i]
            cw, ch = a + 2 * line_mm, b + 2 * line_mm                   # its own place, with room for the outline's outer half
            g = engraving(P, T, v, s, ro, cw, ch, px, line_mm, 0.0, scale=K[i])
            x0, y0 = int(round((x - line_mm) / px)), int(round((y - t / 2.0 - ch / 2.0) / px))
            m, n = g['Z'].shape
            ya, xa, yb, xb = max(0, y0), max(0, x0), min(ny, y0 + m), min(nx, x0 + n)
            cut = (slice(ya - y0, yb - y0), slice(xa - x0, xb - x0))
            Z[ya:yb, xa:xb] = np.maximum(Z[ya:yb, xa:xb], g['Z'][cut])
            R[ya:yb, xa:xb] = np.maximum(R[ya:yb, xa:xb], g['R'][cut])
            got.append(dict(view=v, scale=float(K[i]), valleys=g['valleys'], crowded=g['crowded'], ok=g['ok']))
            x += a + gap_mm
        y -= t + gap_mm
    return dict(Z=Z, R=R, scale=float(k), valleys=all(q['valleys'] for q in got), crowded=max(q['crowded'] for q in got), ok=all(q['ok'] for q in got), rows=rows, each=got)


def engraving(P, T, view, spin_deg, roll_deg, w, h, px, line_mm, margin_mm, crease_deg=30.0, most_crowded=0.15, too_crowded=0.4, scale=None):
    """-> dict(Z lines 0 to 1, R flat relief 0 to 1, scale, valleys drawn or not, crowded). Groove lines are left out when the drawing is too crowded with them"""
    E = _eye(P, view, spin_deg, roll_deg)
    size = (E.max(0) - E.min(0))[:2]
    k = float(scale) if scale else float(min((w - 2 * margin_mm) / size[0], (h - 2 * margin_mm) / size[1]))
    cut = view == 'cut'
    D, F, solid = look(E, T, w, h, px, k, cut)
    for valleys in (True, False):
        Z = lines(D, F, solid, px, line_mm, crease_deg, 3.2 * line_mm if cut else 0.0, valleys)
        c = crowded(Z, px, line_mm)
        if c <= most_crowded:
            break
    return dict(Z=Z, R=flat_relief(D), scale=k, valleys=valleys, crowded=c, ok=c <= too_crowded)


def outlines(Z, px):
    """the drawing as closed curves, for SVG: [points mm], to be filled by the even-odd rule"""
    import contourpy
    q = np.pad(Z, 1)
    g = contourpy.contour_generator(z=q, line_type='Separate')
    out = []
    for c in g.lines(0.5):
        c = (np.asarray(c) - 0.5) * px
        if len(c) > 3:
            step = np.linalg.norm(np.diff(c, axis=0), axis=1).sum()
            if step > 4 * px:
                out.append(c)
    return out
