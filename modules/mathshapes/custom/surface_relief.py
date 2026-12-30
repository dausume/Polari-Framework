"""
@module mathshapes.custom.surface_relief

Text, pictures and patterns put onto designated surfaces of a part, raised or sunk by a stated depth, by CONFIGURATION (Dustin 2026-12-30:
"put designs and/or text onto designated surfaces of our parts ... either concave or convex layers and how much different parts pop or
push in ... text or images or some combination. And then we can just use configuration to assign them to surfaces").

  config = {"surfaces": {name: surface}, "designs": {name: design}, "assign": [{"surface": .., "design": .., "at_mm": [u, v]}], "printing": {..}}
  surface   origin_mm, u, v (directions along it; u x v points OUT of the part), size_mm [along u, along v], raise_max_mm, sink_max_mm (how far
            the part allows; 0 = never), faces: 'up' | 'side' | 'down' on the printer, keep_out_mm [[u0, v0, u1, v1], ...]
  design    size_mm, layers: each {"kind": "text" | "image" | "pattern" | "clear", "depth_mm": + raised / - sunk, "at_mm": [u, v] lower left corner, ...}
              text     text, font (a font file), cap_mm (height of a capital H), align 'left' | 'centre' (at_mm is then its middle)
              image    pixels (rows of 0..255, top row first) or file, size_mm, mode 'solid' (dark or light is in, by `threshold` and `invert`) |
                       'relief' (grey = depth)
              pattern  pattern 'stripes' | 'grid' | 'dots', pitch_mm, line_mm, size_mm
              clear    size_mm: that rectangle is flat again (no depth_mm), so that text can stand in a pattern
              ornament a design of the catalogue (module `ornament`, econ), laid in by ornament(): an image layer that brings its origin along
            EVERY picture says where it comes from: `origin` {"title", "by", "licence", "proof"} (your own drawing: say so there), or it is refused
            (Dustin 2026-12-30: only what is open or expired).
            NOTHING IS ALTERED (Dustin 2026-12-30: the originals must not be): a layer with `exact` True goes on point for point, never resampled, stretched,
            smoothed or thickened, or it is refused; ornament() always sets it. What is too fine for the nozzle is refused by check(), not mended.
            A later layer lies over an earlier one where it has something to say.
  printing  nozzle_mm, layer_mm, side_raise_max_mm (how far a relief may stand out of a SIDE face with nothing under it), thin_share_max

  heights(design, cell_mm) -> grid of mm, lowest row first     check(config, name) -> problems in words, colour_change_mm
  put(part, config, cell_mm) -> the part's triangles with every assigned design sewn into its flat face, raised and sunk alike

Flat faces only. Shaded pictures, materials and textures for looking at stay Blender's (cutting solids there took over five minutes a drawer; sewing
takes seconds). Depths are mm; nothing has a default. Fonts are the caller's: name one you may use.
"""
import math

import numpy as np

FLAT, SAME = 1e-3, 1e-5    # mm: how flat a face must be; two points closer than this are one
KINDS, FACES, PATTERNS = ('text', 'image', 'pattern'), ('up', 'side', 'down'), ('stripes', 'grid', 'dots')


def _need(what, d, keys, may=()):
    miss, extra = [k for k in keys if k not in d], sorted(set(d) - set(keys) - set(may))
    if miss or extra:
        raise ValueError('%s: %s%s' % (what, 'state ' + ', '.join(miss) if miss else '', (' not known: ' + ', '.join(extra)) if extra else ''))


def _pos(what, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        raise ValueError('%s: a number above 0 (got %r)' % (what, v))
    return float(v)


def _text(layer, cell, over=4):
    """-> (mask, lowest row first; the offset of its lower left corner from at_mm)"""
    from PIL import Image, ImageDraw, ImageFont
    _need('text layer', layer, ('kind', 'depth_mm', 'at_mm', 'text', 'font', 'cap_mm', 'align'))
    if not layer['text'].strip() or layer['align'] not in ('left', 'centre'):
        raise ValueError("text layer: some text, aligned 'left' or 'centre'")
    probe = ImageFont.truetype(layer['font'], 1000)
    box = probe.getbbox('H')
    px = _pos('cap_mm', layer['cap_mm']) / cell * over * 1000.0 / (box[3] - box[1])
    font = ImageFont.truetype(layer['font'], max(1, int(round(px))))
    for c in set(layer['text']) - {' '}:
        if font.getmask(c).getbbox() is None or (c != '￿' and bytes(font.getmask(c)) == bytes(font.getmask('￿')) and font.getlength(c) == font.getlength('￿')):
            raise ValueError("text layer: the font has no '%s'" % c)
    x0, y0, x1, y1 = font.getbbox(layer['text'])
    im = Image.new('L', (x1 - x0 + 2 * over, y1 - y0 + 2 * over), 0)
    ImageDraw.Draw(im).text((over - x0, over - y0), layer['text'], fill=255, font=font)
    a = np.asarray(im, float) / 255.0
    pad = lambda n: (-n) % over
    a = np.pad(a, ((pad(a.shape[0]), 0), (0, pad(a.shape[1]))))
    m = a.reshape(a.shape[0] // over, over, a.shape[1] // over, over).mean(axis=(1, 3))[::-1] >= 0.5
    base = font.getbbox('H')[3]                                             # the letters' base line sits at at_mm; what hangs below it hangs below
    low = -(y1 - base) / over - 1
    return m, (0.0 if layer['align'] == 'left' else -m.shape[1] / 2.0, low)


def _image(layer, cell):
    from mathshapes.custom.height_grid import height_grid
    _need('image layer', layer, ('kind', 'depth_mm', 'at_mm', 'size_mm', 'mode', 'invert', 'origin'), ('pixels', 'file', 'threshold', 'credit', 'exact'))
    for o in (layer['origin'] if isinstance(layer['origin'], list) else [layer['origin']]) or [None]:
        if not isinstance(o, dict) or not all(isinstance(o.get(k), str) and o[k].strip() for k in ('title', 'by', 'licence', 'proof')):
            raise ValueError('image layer: no origin: state title, by, licence and proof of every picture')
    if ('pixels' in layer) == ('file' in layer) or layer['mode'] not in ('solid', 'relief') or (layer['mode'] == 'solid') != ('threshold' in layer):
        raise ValueError("image layer: pixels or a file; mode 'solid' with a threshold (0..1), or 'relief' without one")
    if 'file' in layer:
        from PIL import Image
        with Image.open(layer['file']) as im:
            pixels = np.asarray(im.convert('L'), float)
    else:
        pixels = np.asarray(layer['pixels'], float)
    cols, rows = (max(1, int(round(_pos('image size', s) / cell))) for s in layer['size_mm'])
    if pixels.ndim != 2 or min(pixels.shape) < 1:
        raise ValueError('image layer: rows of grey values')
    if layer.get('exact'):
        if pixels.shape != (rows, cols):
            raise ValueError('image layer: an exact picture of %d x %d points would have to be resampled to %d x %d: ask for it at this cell size' % (pixels.shape[1], pixels.shape[0], cols, rows))
        g = pixels[::-1] / 255.0
        g = 1.0 - g if layer['invert'] else g
        return (g >= layer['threshold']).astype(float) if layer['mode'] == 'solid' else g
    # nearest sampling when the picture is coarser than the grid, means of what a cell covers when it is finer (height_grid)
    if pixels.shape[0] < rows or pixels.shape[1] < cols:
        r, c = (np.arange(n) * p // n for n, p in ((max(rows, pixels.shape[0]), pixels.shape[0]), (max(cols, pixels.shape[1]), pixels.shape[1])))
        pixels = pixels[np.ix_(r, c)]
    if float(pixels.max()) == float(pixels.min()):
        raise ValueError('image layer: the picture is one flat grey')
    grid, why = height_grid(pixels.tolist(), cols, rows)
    if grid is None:
        raise ValueError('image layer: %s' % why)
    g = np.asarray(grid, float)
    g = 1.0 - g if layer['invert'] else g
    return (g >= layer['threshold']).astype(float) if layer['mode'] == 'solid' else g


def _pattern(layer, cell):
    _need('pattern layer', layer, ('kind', 'depth_mm', 'at_mm', 'size_mm', 'pattern', 'pitch_mm', 'line_mm'))
    if layer['pattern'] not in PATTERNS or not 0 < layer['line_mm'] < layer['pitch_mm']:
        raise ValueError('pattern layer: one of %s, a line thinner than the pitch' % ', '.join(PATTERNS))
    cols, rows = (max(1, int(round(_pos('pattern size', s) / cell))) for s in layer['size_mm'])
    x, y = np.meshgrid((np.arange(cols) + 0.5) * cell, (np.arange(rows) + 0.5) * cell)
    p, w = layer['pitch_mm'], layer['line_mm']
    fx, fy = np.abs((x / p) % 1 - 0.5) * p, np.abs((y / p) % 1 - 0.5) * p
    return {'stripes': fx <= w / 2, 'grid': (fx <= w / 2) | (fy <= w / 2), 'dots': np.hypot(fx, fy) <= w / 2}[layer['pattern']].astype(float)


def heights(design, cell_mm):
    """-> (rows, cols) of mm: + raised, - sunk, 0 = the surface itself; lowest row first. A layer reaching outside the design is refused."""
    _need('design', design, ('size_mm', 'layers'))
    cell = _pos('cell_mm', cell_mm)
    cols, rows = (int(round(_pos('design size', s) / cell)) for s in design['size_mm'])
    out = np.zeros((rows, cols))
    if not design['layers']:
        raise ValueError('design: no layers')
    for n, layer in enumerate(design['layers']):
        if layer.get('kind') == 'clear':
            _need('clear layer', layer, ('kind', 'at_mm', 'size_mm'))
            (x, y), (w, d) = layer['at_mm'], (_pos('clear size', s) for s in layer['size_mm'])
            out[max(0, int(round(y / cell))):max(0, int(round((y + d) / cell))), max(0, int(round(x / cell))):max(0, int(round((x + w) / cell)))] = 0.0
            continue
        if layer.get('kind') not in KINDS or not isinstance(layer.get('depth_mm'), (int, float)) or not math.isfinite(layer['depth_mm']) or layer['depth_mm'] == 0:
            raise ValueError('layer %d: a kind (%s) and a depth, + raised or - sunk' % (n + 1, ', '.join(KINDS)))
        g, off = _text(layer, cell) if layer['kind'] == 'text' else ((_image if layer['kind'] == 'image' else _pattern)(layer, cell), (0.0, 0.0))
        g = np.asarray(g, float)
        c0, r0 = int(round(layer['at_mm'][0] / cell + off[0])), int(round(layer['at_mm'][1] / cell + off[1]))
        used = np.argwhere(g > 0)
        if len(used) == 0:
            raise ValueError('layer %d has nothing in it' % (n + 1))
        (a, b), (c, d) = used.min(0), used.max(0)
        if r0 + a < 0 or c0 + b < 0 or r0 + c >= rows or c0 + d >= cols:
            raise ValueError('layer %d (%s) reaches outside the %g x %g mm design' % (n + 1, layer.get('text', layer['kind']), *design['size_mm']))
        g = g[a:c + 1, b:d + 1]
        part = out[r0 + a:r0 + c + 1, c0 + b:c0 + d + 1]
        part[g > 0] = (g * layer['depth_mm'])[g > 0]
    return out


def ornament(pattern, depth_mm, at_mm, size_mm, cell_mm, grey, **asked):
    """A catalogue design as a layer. grey: the catalogue's function, already given its manager (ornament.custom.designs.grey); what it refuses (no open
    licence, no proof) is refused here in its words. asked: what else it takes (line_mm, repeat_mm, finest_mm: the finest
    stroke the tool makes, the nozzle's width)."""
    g = grey(pattern, size_mm[0], size_mm[1], cell_mm, **asked)
    if not g.get('ok'):
        raise ValueError("ornament '%s': %s" % (pattern, g.get('refusal') or 'refused without a reason'))
    if g.get('clear') is False:                             # it would print as a patch, not a picture
        which = ['%s %s' % (p.get('part', ''), p.get('view', '')) for p in g.get('pictures') or [] if p.get('clear') is False]
        raise ValueError("ornament '%s': its lines run together at this size%s; %s" % (pattern, (' (%s)' % ', '.join(w.strip() for w in which)) if which else '', g.get('advice') or 'no advice given'))
    layer = dict(kind='image', pixels=g['rows'], size_mm=[g['width_mm'], g['height_mm']], at_mm=list(at_mm), depth_mm=depth_mm, mode=g['suits'], invert=False, origin=g['origin'], credit=g.get('credit') or '', exact=True)
    if g['suits'] == 'solid':
        layer['threshold'] = 0.5
    return layer


def origins(config):
    """-> [dict(surface, design, title, by, licence, proof, needs_credit, share_alike, credit)]: whose work a part carries, to go with its files.
    needs_credit, share_alike: True | False, or None where the entry does not say; credit: the line to give with it ('' = none stated)."""
    out = []
    for a in config['assign']:
        for layer in config['designs'][a['design']]['layers']:
            if layer.get('kind') == 'image':
                for o in layer['origin'] if isinstance(layer['origin'], list) else [layer['origin']]:
                    row = dict(surface=a['surface'], design=a['design'], needs_credit=o.get('needs_credit'), share_alike=o.get('share_alike'), credit=o.get('credit') or layer.get('credit', ''),
                               **{k: o[k] for k in ('title', 'by', 'licence', 'proof')})
                    if row not in out:
                        out.append(row)
    return out


def notice(config):
    """The words that must go with the files of a part that carries these designs ('' = no pictures). Raises where a credit is owed but none is stated,
    or where two share-alike licences ask for different ones."""
    rows = origins(config)
    owed = [r for r in rows if r['needs_credit'] and not r['credit'].strip()]
    if owed:
        raise ValueError("notice: '%s' (%s) must be credited, and no credit line is stated" % (owed[0]['title'], owed[0]['licence']))
    alike = sorted({r['licence'] for r in rows if r['share_alike']})
    if len(alike) > 1:
        raise ValueError('notice: the designs ask for different licences on the whole: %s' % ' and '.join(alike))
    lines = ['%s, by %s. %s. %s%s' % (r['title'], r['by'], r['licence'], r['proof'], (' ' + r['credit']) if r['credit'] else '') for r in rows]
    unsaid = ['%s: not stated whether it must be credited or shared alike' % r['title'] for r in rows if r['needs_credit'] is None or r['share_alike'] is None]
    return '\n'.join(lines + ['The files of this part must carry the same licence: %s' % a for a in alike] + unsaid)


def _axes(name, s):
    _need("surface '%s'" % name, s, ('origin_mm', 'u', 'v', 'size_mm', 'raise_max_mm', 'sink_max_mm', 'faces', 'keep_out_mm'))
    u, v = np.asarray(s['u'], float), np.asarray(s['v'], float)
    if abs(np.linalg.norm(u) - 1) > 1e-6 or abs(np.linalg.norm(v) - 1) > 1e-6 or abs(u @ v) > 1e-6:
        raise ValueError("surface '%s': u and v are unit directions, square to one another" % name)
    if s['faces'] not in FACES or s['raise_max_mm'] < 0 or s['sink_max_mm'] < 0:
        raise ValueError("surface '%s': faces %s; the depths it allows are 0 or more" % (name, ', '.join(FACES)))
    return np.asarray(s['origin_mm'], float), u, v, np.cross(u, v)


def _thin(mask, width_cells):
    """The share of a mask that a round tip of this width cannot reach."""
    from scipy import ndimage
    if not mask.any():
        return 0.0
    k = int(math.ceil(width_cells / 2.0))
    y, x = np.mgrid[-k:k + 1, -k:k + 1]
    tip = np.hypot(x, y) <= width_cells / 2.0
    big = np.pad(mask, k + 1)
    return 1.0 - (ndimage.binary_opening(big, tip) & big).sum() / float(mask.sum())


def check(config, cell_mm):
    """-> dict(ok, problems [words], placed [dict(surface, design, raised_mm, sunk_mm, thin_share, colour_change_mm)]). colour_change_mm: on a face that
    lies UP, the height over the surface at which a change of filament colours the raised parts alone (None: that face cannot be coloured so)."""
    _need('config', config, ('surfaces', 'designs', 'assign', 'printing'))
    p = config['printing']
    _need('printing', p, ('nozzle_mm', 'layer_mm', 'side_raise_max_mm', 'thin_share_max'))
    problems, placed, boxes = [], [], {}
    for a in config['assign']:
        _need('assign', a, ('surface', 'design', 'at_mm'))
        if a['surface'] not in config['surfaces'] or a['design'] not in config['designs']:
            raise ValueError("assign: no surface '%s' or no design '%s'" % (a['surface'], a['design']))
        s, d = config['surfaces'][a['surface']], config['designs'][a['design']]
        _axes(a['surface'], s)
        h = heights(d, cell_mm)
        up, down = float(max(0.0, h.max())), float(max(0.0, -h.min()))
        say = lambda w: problems.append("'%s' on '%s': %s" % (a['design'], a['surface'], w))
        x0, y0 = a['at_mm']
        box = (x0, y0, x0 + d['size_mm'][0], y0 + d['size_mm'][1])
        if box[0] < -1e-9 or box[1] < -1e-9 or box[2] > s['size_mm'][0] + 1e-9 or box[3] > s['size_mm'][1] + 1e-9:
            say('%g x %g mm at %g, %g does not lie within the %g x %g mm surface' % (*d['size_mm'], x0, y0, *s['size_mm']))
        cross = lambda q: box[0] < q[2] - 1e-9 and q[0] < box[2] - 1e-9 and box[1] < q[3] - 1e-9 and q[1] < box[3] - 1e-9
        rows, cols = np.nonzero(h)
        for q in s['keep_out_mm']:
            if cross(q) and (((cols + 0.5) * cell_mm + x0 > q[0]) & ((cols + 0.5) * cell_mm + x0 < q[2]) & ((rows + 0.5) * cell_mm + y0 > q[1]) & ((rows + 0.5) * cell_mm + y0 < q[3])).any():
                say('it runs into a place kept free (%g, %g to %g, %g)' % tuple(q))
        for other in boxes.setdefault(a['surface'], []):
            if cross(other[1]):
                say("it overlaps '%s'" % other[0])
        boxes[a['surface']].append((a['design'], box))
        if up > s['raise_max_mm'] + 1e-9:
            say('raised %.2f mm where the surface allows %g' % (up, s['raise_max_mm']))
        if down > s['sink_max_mm'] + 1e-9:
            say('sunk %.2f mm where the surface allows %g' % (down, s['sink_max_mm']))
        if s['faces'] == 'side' and up > p['side_raise_max_mm'] + 1e-9:
            say('raised %.2f mm out of a side face: its lower edges would hang over more than %g mm' % (up, p['side_raise_max_mm']))
        if s['faces'] == 'down' and up > 0:
            say('raised from the face that lies on the printer\'s bed')
        flat = [l for l in d['layers'] if l['kind'] != 'clear' and not (l['kind'] == 'image' and l['mode'] == 'relief')]
        if s['faces'] in ('up', 'down'):
            for l in flat:
                k = abs(l['depth_mm']) / p['layer_mm']
                if abs(k - round(k)) > 1e-6 or round(k) < 1:
                    say('%g mm is not a whole number of %g mm layers' % (l['depth_mm'], p['layer_mm']))
        thin = max(_thin(h > 0, p['nozzle_mm'] / cell_mm), _thin(h < 0, p['nozzle_mm'] / cell_mm))
        if thin > p['thin_share_max']:
            say('%.0f %% of it is finer than the %g mm nozzle' % (100 * thin, p['nozzle_mm']))
        placed.append(dict(surface=a['surface'], design=a['design'], raised_mm=up, sunk_mm=down, thin_share=thin, colour_change_mm=0.0 if s['faces'] == 'up' and up > 0 and down == 0 else None))
    return dict(ok=not problems, problems=problems, placed=placed)


def _clip(poly, axis, at, keep_low):
    """The part of a convex polygon (k, 2) on one side of a line x or y = at."""
    out, sign = [], 1.0 if keep_low else -1.0
    for a, b in zip(poly, np.roll(poly, -1, axis=0)):
        da, db = sign * (at - a[axis]), sign * (at - b[axis])
        if da >= 0:
            out.append(a)
        if da * db < 0:
            c = a + (b - a) * (da / (da - db))
            c[axis] = at
            out.append(c)
    return np.array(out).reshape(-1, 2)


def _area(poly):
    x, y = poly[:, 0], poly[:, 1]
    return abs(float(x @ np.roll(y, -1) - y @ np.roll(x, -1))) / 2.0


def _fan(poly, extra):
    """A convex polygon (k, 3) as triangles, every point of `extra` that lies on one of its edges made a corner."""
    ring, added = [], False
    for a, b in zip(poly, np.roll(poly, -1, axis=0)):
        d = b - a
        length = float(np.linalg.norm(d))
        if length < SAME:
            continue
        ring.append(a)
        if len(extra):
            s = (extra - a) @ d / length
            on = (s > SAME) & (s < length - SAME)
            if on.any():
                q, sq = extra[on], s[on]
                near = np.linalg.norm(q - a - sq[:, None] * d / length, axis=1) < SAME
                if near.any():
                    added = True
                    ring += list(q[near][np.argsort(sq[near])])
    if len(ring) < 3:
        return np.zeros((0, 3, 3))
    r = np.array(ring)
    if len(r) == 3 and not added:
        return r[None]
    m = r.mean(axis=0)
    return np.stack([np.broadcast_to(m, r.shape), r, np.roll(r, -1, axis=0)], axis=1)


def put(part, config, cell_mm):
    """part: the triangles (m, 3, 3) of a closed part, in the frame its surfaces are given in. -> its triangles with every assigned design in its
    face. The face is opened where the design lies and the relief, which ends at the height of the face all round, is sewn in: no cutting of solids,
    so it is exact, and closed if the part was. Refused if check() finds a problem or the part is not one flat face there (an edge, a hole)."""
    c = check(config, cell_mm)
    if not c['ok']:
        raise ValueError('; '.join(c['problems']))
    part = np.asarray(part, float)
    for a in config['assign']:
        o, u, v, n = _axes(a['surface'], config['surfaces'][a['surface']])
        h = np.pad(heights(config['designs'][a['design']], cell_mm), 1)
        xs, ys = (a['at_mm'][k] + (np.arange(h.shape[1 - k]) - 0.5) * cell_mm for k in (0, 1))
        X, Y = np.meshgrid(xs, ys)
        P = o + X[..., None] * u + Y[..., None] * v + h[..., None] * n
        q00, q01, q11, q10 = P[:-1, :-1], P[:-1, 1:], P[1:, 1:], P[1:, :-1]
        patch = np.concatenate([np.stack([q00, q01, q11], -2).reshape(-1, 3, 3), np.stack([q00, q11, q10], -2).reshape(-1, 3, 3)])
        local = part - o
        up = np.abs(local @ n) < FLAT
        facing = np.cross(part[:, 1] - part[:, 0], part[:, 2] - part[:, 0]) @ n > 0
        face = up.all(axis=1) & facing
        pieces, inside = [], 0.0
        for tri in local[face]:
            left = np.stack([tri @ u, tri @ v], axis=1)
            for axis, at, low in ((0, xs[0], True), (0, xs[-1], False), (1, ys[0], True), (1, ys[-1], False)):
                away = _clip(left, axis, at, low)
                if len(away) >= 3 and _area(away) > 1e-9:
                    pieces.append(away)
                left = _clip(left, axis, at, not low)
                if len(left) < 3:
                    break
            else:
                inside += _area(left)
        want = (xs[-1] - xs[0]) * (ys[-1] - ys[0])
        if abs(inside - want) > 1e-4 * want:
            raise ValueError("'%s' on '%s': the part is not one flat face there (%.1f of %.1f mm2)" % (a['design'], a['surface'], inside, want))
        solid = [o + q[:, :1] * u + q[:, 1:] * v for q in pieces]
        edge = np.concatenate([P[0], P[-1], P[1:-1, 0], P[1:-1, -1]])
        points = np.concatenate([edge] + solid)
        extra = points[np.unique(np.round(points, 4), axis=0, return_index=True)[1]]      # one of each: twins a hair apart would leave slits
        rest = part[~face]
        touch = up[~face].sum(axis=1) >= 2                                      # only an edge IN the face's plane can have gained a corner
        px, py = (patch - o) @ u, (patch - o) @ v                                 # the relief's own rim takes the corners the cut face brings
        rim = ((np.minimum(np.abs(px - xs[0]), np.abs(px - xs[-1])) < SAME).sum(1) >= 2) | ((np.minimum(np.abs(py - ys[0]), np.abs(py - ys[-1])) < SAME).sum(1) >= 2)
        part = np.concatenate([rest[~touch]] + [_fan(t, extra) for t in rest[touch]] + [_fan(q, extra) for q in solid] + [_fan(t, extra) for t in patch[rim]] + [patch[~rim]])
    return part
