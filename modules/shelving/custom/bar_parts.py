"""
@module shelving.custom.bar_parts

The PRINTED bar shelves as parts to print: every hole for every screw, each part with the way it lies on the printer. For bar_unit (T- and V-slot) and angle_unit (punched angle). Numbers only; the solids
are made by custom/freecad/printed_solids.py, which also checks them.

  slotted(d)      parts and screws of a design of bar_unit;  angles(d) of angle_unit
  -> dict(parts [dict(name, kind, up, boxes | bar, cuts)], screws [dict(at, axis, d, lo, hi, through [names])], room_mm)

cuts: ('cyl', (x, y, z), axis, d, lo, hi) or ('slot', (x, y, z), normal, long axis, wide, long, lo, hi). axis 0 x, 1 y, 2 z. up: the axis that points up on the printer, with its sign.
Slotted bars: a screw M5 cuts its own thread in the 4.2 bore of the bar's end (tap it if it splits); its head sits in the slot of the bar it goes through. Drawers hang on slot nuts M3, the strips on slot
nuts M5, both for slot 6. Angles: obround holes every `pitch` as in steel; where a bolt does not meet one, a round hole is added and counted, so the difference from bought angle is known.
"""
from shelving.custom import angle_unit as A
from shelving.custom import bar_unit as B

ROOM = (250.0, 220.0, 270.0)          # Prusa CORE One, mm
M5, M3 = 5.5, 3.4                     # holes a screw passes through
HEAD = 9.5                            # room for a cap head M5
PHASE = {'rail': 16.0, 'post left': 14.5, 'post right': 14.5, 'middle strip': 14.5}      # where an angle's holes begin from its front or lower end, chosen so that the bolts meet them; else half a pitch


def _slot_long(d):
    return dict(room_mm=ROOM, parts=[], screws=[])


def slotted(d):
    from mech.custom.families import extrusion_lattice as X
    g, b, out = d['given'], float(d['given']['bar']), _slot_long(d)
    tree = X.profile_tree(X.normalize(B.profile(g['slot'])))[0]
    parts = {}
    for p in d['parts']:
        if p['kind'] == 'nut':
            continue
        q = dict(name=p['name'], cuts=[], kind=p['name'].split(',')[0].rstrip('0123456789 ') if p['kind'] in ('frame', 'strip') else p['kind'])
        if p['bar']:
            lo = [min(x[k][0] for x in p['boxes']) for k in range(3)]
            hi = [max(x[k][1] for x in p['boxes']) for k in range(3)]
            axis = max(range(3), key=lambda k: hi[k] - lo[k])
            q.update(bar=dict(tree=tree, area_mm2=B.section(g['slot'])['area_mm2'], axis=axis, lo=lo, hi=hi), up='+' + 'xyz'[axis])
        else:
            q.update(boxes=p['boxes'], up={'strip': '+y', 'pad': '-z', 'drawer': '+z'}[p['kind']])
        parts[p['name']] = q
    deep = g['depth']

    def screw(at, axis, dia, lo, hi, through, head=None):
        out['screws'].append(dict(at=at, axis=axis, d=5.0 if dia == M5 else 3.0, lo=lo, hi=hi, through=through))
        for n in through:
            parts[n]['cuts'].append(('cyl', at, axis, dia, lo - 1.0, hi + 1.0))
        if head:
            parts[through[0]]['cuts'].append(('cyl', at, axis, HEAD, *head))

    for k, x in enumerate(d['xs']):
        for y in (b / 2.0, d['depth'] - b / 2.0):                # up through the foot bar into a post
            screw((x + b / 2.0, y, 0.0), 2, M5, 0.0, b, ['foot bar %d' % (k + 1)], (-1.0, deep))
    nc = int(g['columns'])
    for k in range(nc):
        x0 = d['xs'][k] + b + g['clear']
        for m in (x0 + b / 2.0, x0 + d['box'][0] - b / 2.0):
            for i, z in enumerate(d['levels'][:-1]):              # through a cross bar into a rail's end, in front and behind
                screw((m, 0.0, z + b / 2.0), 1, M5, 0.0, b, ['cross bar %d, front, column %d' % (i + 1, k + 1)], (-1.0, deep))
                screw((m, 0.0, z + b / 2.0), 1, M5, d['depth'] - b, d['depth'], ['cross bar %d, rear, column %d' % (i + 1, k + 1)], (d['depth'] - deep, d['depth'] + 1.0))
                who, t = 'drawer %d, column %d' % (i + 1, k + 1), z + b
                screw((m, d['nut_y'], t), 2, M3, t - g['lip'] - g['play'], t + g['tail_floor'], [who, who + ', pads'])
    mid = (d['col'] - b) / 2.0
    for i, z in enumerate(d['levels']):
        for n, (lo, hi) in (('front', (-g['strip'], 0.0)), ('rear', (d['depth'], d['depth'] + g['strip']))):
            for x in [x + b / 2.0 for x in d['xs']] + [x + b + mid + s for x in d['xs'][:-1] for s in (-25.0, 25.0)]:
                screw((x, 0.0, z + b / 2.0), 1, M5, lo, hi, ['strip %d, %s' % (i + 1, n)])
    out['parts'] = list(parts.values())
    return out


def _clip(boxes, axis, lo, hi):
    out = []
    for q in boxes:
        a, b = max(q[axis][0], lo), min(q[axis][1], hi)
        if b - a > 1e-6:
            out.append(tuple((a, b) if k == axis else q[k] for k in range(3)))
    return out


def angles(d):
    g, out = d['given'], _slot_long(d)
    a, t = float(g['a']), float(g['t'])
    c = d['width'] / 2.0
    parts, legs = {}, {}
    for p in d['parts']:
        if p['kind'] == 'bolt':
            continue
        n, long_ = p['name'], None
        if n.startswith('tie'):                                  # too long for the printer: two halves, holes counted from each outer end
            for h, lo, hi in (('left half', 0.0, c), ('right half', c, d['width'])):
                parts['%s, %s' % (n, h)] = dict(name='%s, %s' % (n, h), kind='tie half', boxes=_clip(p['boxes'], 0, lo, hi), cuts=[], up='+z' if ' low' in n else '-z')
                legs['%s, %s' % (n, h)] = (0, (lo + a / 2.0, 1.0) if h == 'left half' else (hi - a / 2.0, -1.0))
            continue
        kind = n.split(',')[0].rstrip('0123456789 ') if p['kind'] != 'drawer' else 'drawer'
        up = '+z'
        if kind.startswith('post'):
            up, long_ = ('-x' if 'left' in n else '+x'), 2
        elif kind in ('middle strip', 'cleat'):
            up, long_ = '+x', 2 if kind == 'middle strip' else None
        elif kind in ('rail', 'foot'):
            long_ = 1
        parts[n] = dict(name=n, kind='post' if kind.startswith('post') else kind, boxes=p['boxes'], cuts=[], up=up)
        if long_ is not None:
            legs[n] = (long_, (min(q[long_][0] for q in p['boxes']) + PHASE.get(kind, a / 2.0), 1.0))
    made = {}
    for n, (axis, (start, way)) in legs.items():                  # the punched pattern, holes that would meet an end left out
        bx = parts[n]['boxes']
        lo, hi = min(q[axis][0] for q in bx), max(q[axis][1] for q in bx)
        made[n] = []
        for q in bx:
            thin = min((k for k in range(3) if k != axis), key=lambda k: q[k][1] - q[k][0])
            other = 3 - axis - thin
            heel = min(((abs(q[other][e] - r[other][f]), e) for r in bx if r is not q for e in (0, 1) for f in (0, 1)), default=(0, 0))[1]
            side = q[other][heel] + (a / 2.0 if heel == 0 else -a / 2.0)   # half a leg from the corner's outside
            k, s = 0, start
            while lo + g['slot'] / 2.0 + 1.0 <= s <= hi - g['slot'] / 2.0 - 1.0 or k == 0:
                if lo + g['slot'] / 2.0 + 1.0 <= s <= hi - g['slot'] / 2.0 - 1.0:
                    at = [0.0, 0.0, 0.0]
                    at[axis], at[other], at[thin] = s, side, q[thin][0]
                    cut = ('slot', tuple(at), thin, axis, g['hole'], g['slot'], q[thin][0] - 1.0, q[thin][1] + 1.0)
                    parts[n]['cuts'].append(cut)
                    made[n].append(cut)
                k += 1
                s = start + way * k * g['pitch']
    added = []

    def bolt(at, axis, names):
        spans = []
        for n in names:
            q = min((q for q in parts[n]['boxes'] if all(q[k][0] < at[k] < q[k][1] for k in range(3) if k != axis)), key=lambda q: q[axis][1] - q[axis][0])
            spans.append(q[axis])
            inside = False
            for _, p, thin, long_, w, l, _, _ in made.get(n, []):
                if thin == axis:
                    other = 3 - thin - long_
                    inside |= abs(at[other] - p[other]) <= (w - 5.0) / 2.0 + 1e-6 and abs(at[long_] - p[long_]) <= (l - w) / 2.0 + 1e-6
            if not inside:
                parts[n]['cuts'].append(('cyl', at, axis, M5, q[axis][0] - 1.0, q[axis][1] + 1.0))
                added.append(n)
        out['screws'].append(dict(at=at, axis=axis, d=5.0, lo=min(s[0] for s in spans), hi=max(s[1] for s in spans), through=names))

    nc = int(g['columns'])
    top = d['height'] - a
    xs = sorted({q[0][0] for p in d['parts'] if p['name'].startswith('foot') for q in [p['boxes'][0]]})
    side = lambda k, n: ('post left, %s' if k == 0 else 'post right, %s' if k == nc else 'middle strip %d, %%s' % k) % n
    ym = {'front': d['yb'], 'rear': d['depth'] - d['yb']}
    for k in range(nc + 1):
        for n, y in ym.items():
            bolt((xs[k] + t / 2.0, y, a / 2.0), 0, ['foot %d' % (k + 1), side(k, n)])
            for i, z in enumerate(d['levels']):
                rails = (['rail %d, column %d, right' % (i + 1, k)] if k else []) + (['rail %d, column %d, left' % (i + 1, k + 1)] if k < nc else [])
                bolt((xs[k], d['yb'] if n == 'front' else d['yr'], z + a / 2.0), 0, rails + [side(k, n)])
    for n in ym:
        for m, z, zc in (('low', a + 11.0, a + 19.7), ('high', top + 14.0, top + 5.3)):
            tie = 'tie %s, %s, %%s half' % (m, n)
            y = d['yb'] - a / 2.0 if n == 'front' else d['depth'] - g['back']
            zt = a * 1.5 if m == 'low' else top + a / 2.0
            bolt((a / 2.0, y, zt), 1, [tie % 'left', side(0, n)])
            bolt((d['width'] - a / 2.0, y, zt), 1, [tie % 'right', side(nc, n)])
            # the splice plate on the tie's outer face; one of its bolts also takes the cleat
            e = y - 2 * t if n == 'front' else y + t
            plate = 'splice %s, %s' % (m, n)
            parts[plate] = dict(name=plate, kind='splice', boxes=[((c - 50.0, c + 50.0), (e, e + t), (a + t, 2 * a) if m == 'low' else (top, top + a - t))], cuts=[], up='+y')
            for dx in (-37.5, -(t + a) / 2.0, (t + a) / 2.0, 37.5):
                near = abs(dx - (t + a) / 2.0) < 1e-6
                bolt((c + dx, y, z), 1, [plate, tie % ('left' if dx < 0 else 'right')] + (['cleat 1, %s, %s' % (n, m)] if near else []))
            bolt((c, ym[n], zc), 0, ['cleat 1, %s, %s' % (n, m), 'middle strip 1, %s' % n])
    out['parts'], out['added'] = list(parts.values()), added
    return out
