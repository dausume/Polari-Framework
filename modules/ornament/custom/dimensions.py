"""
@module ornament.custom.dimensions

The dimensions on an engraving of a part (Dustin 2026-12-30: exact figures by default; for a drawer that holds a set, letters with their ranges).
Which figures matter, and where they lie on the part, is a row (OrnamentPartDimensions) per generator; the figure itself is read from the generator's
inputs and answer and compared with the solid, so that nothing is engraved that the part is not.

  along    a length on the part's own axis, z, from its low or its high end, or the whole
  across   a diameter or width at the low end, the high end or the widest place

Everything is laid out in paper millimetres round the part's middle: anchors grow with the scale, letters and gaps do not.
"""
import functools
import math
import re

import numpy as np


@functools.lru_cache(maxsize=512)
def letters(text, cap_mm):
    """(closed curves [n, 2] mm to be filled by the even-odd rule, width, height) of text, one line or more, whose capitals are cap_mm high; DejaVu Sans Bold, which comes
    with matplotlib and is free to use"""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    f = FontProperties(family='DejaVu Sans', weight='bold')
    k = cap_mm / TextPath((0, 0), 'H', size=100, prop=f).get_extents().height
    rows = text.split('\n')
    paths = [TextPath((0, 0), t, size=100, prop=f) for t in rows]
    boxes = [p.get_extents() for p in paths]
    wide, step = max(b.width for b in boxes) * k, 1.5 * cap_mm
    return tuple((np.asarray(q) - [b.x0, 0.0]) * k + [(wide - b.width * k) / 2.0, (len(rows) - 1 - n) * step] for n, (p, b) in enumerate(zip(paths, boxes)) for q in p.to_polygons()), wide, (
        len(rows) - 1) * step + cap_mm


def inches(v, off=0.005):
    """'1/4 in' for a size that is a whole number of 64ths of an inch, else None"""
    n = round(v / 25.4 * 64)
    if n < 1 or abs(n * 25.4 / 64 - v) > off:
        return None
    whole, part = divmod(n, 64)
    g = math.gcd(part, 64)
    return '%s in' % ' '.join(x for x in (str(whole) if whole else '', '%d/%d' % (part // g, 64 // g) if part else '') if x)


def say(v):
    return ('%.2f' % v).rstrip('0').rstrip('.')


def dig(where, path):
    for k in path.split('.'):
        where = where.get(k) if isinstance(where, dict) else None
        if where is None:
            return None
    return where


def measured(P, rows, inputs, answer):
    """[{sym, what, kind, at, value, z0, z1, main, text}] of a solid with points P; ValueError where a figure and the solid disagree"""
    lo, hi = P[:, 2].min(), P[:, 2].max()
    r = np.hypot(P[:, 0], P[:, 1])

    def wide(z0, z1):
        q = r[(P[:, 2] >= z0 - 1e-6) & (P[:, 2] <= z1 + 1e-6)]
        return 2.0 * q.max() if len(q) else 0.0
    out = []
    for d in rows:
        v = hi - lo if d['value'] == 'solid' else dig(dict(answer or {}, inputs=inputs), d['value'])
        if d['kind'] == 'named':                                        # a size that is a name, such as Phillips 2: the first pattern that is in it
            hit = next(((re.search(a, str(v)), t) for a, t in d['find'] if re.search(a, str(v))), None)
            if hit:
                n = hit[0].group(1)
                out.append(dict(sym=d['sym'], what=d['what'], kind='named', at='', value=n, main=bool(d.get('main')), text=hit[1].replace('{}', n), bare=False, z0=lo, z1=lo))
            continue
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue                                                    # this answer does not state it: nothing is said
        q = dict(sym=d['sym'], what=d['what'], kind=d['kind'], at=d.get('at', 'low'), value=v, main=bool(d.get('main')), text=d.get('text', '{}').replace('{}', say(round(v, 1) if d['value'] == 'solid' else v)), bare='text' not in d)
        old = inches(v) if d.get('inch') else None                      # sold and spoken of in inches: that first, then the same in mm
        if old:
            q.update(text='%s (%s mm)' % (old, say(v)), draw='%s\n%s mm' % (old, say(v)), bare=False)
        tol = float(d.get('off_mm', 0.02))
        if d['kind'] == 'said':                                         # goes into the name and the legend only
            q['z0'] = q['z1'] = lo
        elif d['kind'] == 'along':
            q['z0'], q['z1'] = (lo, lo + v) if q['at'] == 'low' else (hi - v, hi)
            inner = q['z1'] if q['at'] == 'low' else q['z0']
            if q['z0'] < lo - tol or q['z1'] > hi + tol:
                raise ValueError('%s of %s mm is longer than the solid, %s mm' % (d['what'], say(v), say(hi - lo)))
            if lo + tol < inner < hi - tol and abs(wide(inner - 0.6, inner - 0.05) - wide(inner + 0.05, inner + 0.6)) < 0.02 * wide(lo, hi) and not np.any(np.abs(P[:, 2] - inner) < tol):
                raise ValueError('%s of %s mm ends where the solid shows nothing' % (d['what'], say(v)))
        else:
            third = (hi - lo) / 8.0
            z = dict(low=(lo, lo + third), high=(hi - third, hi), widest=(lo, hi))[q['at']]
            there = P[(P[:, 2] >= z[0] - 1e-6) & (P[:, 2] <= z[1] + 1e-6)]
            across = float(np.ptp(there[:, 0])) if d.get('flats') else wide(*z)
            if abs(across - v) > tol and not (d.get('flats') and abs(wide(*z) - v) <= tol):
                raise ValueError('%s: %s mm stated, %s mm on the solid' % (d['what'], say(v), say(across)))
            q['z0'] = q['z1'] = lo if q['at'] in ('low', 'widest') else hi
        out.append(q)
    return out


def paper(D, eye, mid, k, view, line, cap, box):
    """what to draw round one picture, in mm from its middle: (lines [[a, b]], arrow heads [triangle], texts [(string, x middle, y middle)]). eye(points) gives a
    point's place in the picture, mid the picture's middle there, box the half size of the part on paper"""
    L, A, T = [], [], []
    thin, off = line, 2.2 * line
    place = lambda p: (np.asarray(eye(np.array([p], float)))[0, :2] - mid) * k  # noqa: E731
    ax = place((0, 0, 1.0)) - place((0, 0, 0.0))
    end_on = np.linalg.norm(ax) < 1e-6
    used = {}
    for d in D:
        half = d['value'] / 2.0
        if d['kind'] == 'along':
            if end_on:
                continue
            u = ax / np.linalg.norm(ax)
            n = np.array([u[1], -u[0]])                                 # to the right of a part that stands
            a, b = place((0, 0, d['z0'])), place((0, 0, d['z1']))
            reach = abs(n) @ box
            side = 'along'
        else:
            n = np.array([0.0, -1.0]) if end_on else ax / np.linalg.norm(ax) * (-1.0 if d['at'] in ('low', 'widest') else 1.0)
            u = np.array([n[1], -n[0]]) * (-1.0 if end_on else 1.0)
            c = place((0, 0, d['z0'])) if not end_on else np.zeros(2)
            a, b = c - u * half * k, c + u * half * k
            reach = abs(n) @ box
            side = 'across' + ('' if end_on else d['at'].replace('widest', 'low'))
        _c, w, tall = letters(d['say'], cap)
        deep = abs(n) @ np.array([w, tall])                              # how far the text goes outward
        r0 = used.get(side, reach) + off
        used[side] = r0 + 1.5 * line + deep
        pa, pb = a + n * (r0 - a @ n), b + n * (r0 - b @ n)
        for p, q in ((a, pa), (b, pb)):                                 # from the part out to the dimension line
            start = p + n * (max(0.0, min(reach, r0) - p @ n) * 0 + 1.2 * line)
            L.append((start, q + n * line))
        gap = np.linalg.norm(pb - pa)
        t = (pb - pa) / max(gap, 1e-9)
        s = 2.6 * line
        inside = gap > 2.8 * s
        L.append((pa, pb) if inside else (pa - t * 2.2 * s, pb + t * 2.2 * s))
        for p, way in ((pa, t if inside else -t), (pb, -t if inside else t)):
            m = np.array([-t[1], t[0]]) * 0.42 * s
            A.append(np.array([p, p + way * s + m, p + way * s - m]))
        T.append((d['say'], *((pa + pb) / 2.0 + n * (1.5 * line + thin / 2.0 + deep / 2.0))))
    return L, A, T


def bounds(L, A, T, cap, line, box):
    """(least, most) corner of the part and everything round it"""
    p = [-box, box] + [q for s in L for q in s] + [q for t in A for q in t]
    for s, x, y in T:
        _c, w, tall = letters(s, cap)
        p += [np.array([x - w / 2.0, y - tall / 2.0]), np.array([x + w / 2.0, y + tall / 2.0])]
    p = np.array(p)
    return p.min(0) - line / 2.0, p.max(0) + line / 2.0


def put(Z, L, A, T, cap, line, px, x, y):
    """drawn into the picture Z (rows from the bottom up) with the part's middle at x, y mm"""
    from PIL import Image, ImageChops, ImageDraw
    ny, nx = Z.shape
    S = 3
    at = lambda p: ((float(p[0]) + x) / px * S, (float(p[1]) + y) / px * S)  # noqa: E731
    im = Image.new('1', (nx * S, ny * S), 0)
    dr = ImageDraw.Draw(im)
    for a, b in L:
        dr.line([at(a), at(b)], fill=1, width=max(1, int(round(line / px * S))))
    for t in A:
        dr.polygon([at(p) for p in t], fill=1)
    for s, tx, ty in T:
        curves, w, tall = letters(s, cap)
        one = Image.new('1', im.size, 0)
        for c in curves:
            q = Image.new('1', im.size, 0)
            ImageDraw.Draw(q).polygon([at((p[0] + tx - w / 2.0, p[1] + ty - tall / 2.0)) for p in c], fill=1)
            one = ImageChops.logical_xor(one, q)
        im = ImageChops.logical_or(im, one)
        dr = ImageDraw.Draw(im)
    return np.maximum(Z, np.asarray(im, float).reshape(ny, S, nx, S).mean((1, 3)))
