"""
@module shelving.custom.part_trays

TRAYS THAT LIFT OUT OF A DRAWER, a place for every single part, so that a hand or a gripper finds it where it was put and gets its fingers round it (Dustin 2026-12-31: "holding the parts effectively for them
to be well organized and easily retrieved per part. For kits to be nestable"). Built to an order, printed in one piece each, for the orchestrators that already exist: every part comes with where it lies, how
it is turned, and how it is taken.

  build(order, knobs) -> dict(fits, why_not, trays, not_checked)
  order   dict(drawer_mm (wide, deep, high), parts [dict(name, size_mm (a, b, c), g, count, need, screw, and if it is known shape)], jaw dict(opens_mm, thick_mm, wide_mm, deep_mm), carry_kg)
          need 'body' | 'board': posed one by one; 'small': posed if `screw` says dict(shank_mm, head_mm, long_mm), else POURED into a cell, by hand only
  a tray  dict(outer_mm, kg, full_kg, stacks_mm (height one more tray adds), handles, places [dict(part, no, at_mm (its middle, on the pocket's floor), turned (0 | 90), size_mm as it lies, grip dict(width_mm,
          along 'x' | 'y', from 'above', reach_mm, lift_mm) or None)], cells [poured: dict(part, at_mm, size_mm, count)], solid dict(boxes, holes))
  solids(trays)       the parts file for custom/freecad/printed_solids.py

FRAME: the tray's front left corner on the drawer's floor, seen from in front of the open drawer: x to the right, y from the front to the back, z up, as in the cabinets (plywood_unit). Not mirrored.

HOW A PART LIES. On its largest face, in a pocket with `play` round it. It is gripped across its narrower way: beside it the pocket is wider by a jaw's thickness and play, over a jaw's width, so the fingers go
down along the part and the pocket still holds it in place at its ends. Neighbours share that gap where they can stand side by side. A screw stands head up in a hole, its head on the tray.
Every pocket has walls of its own, as high as it needs, on one thin floor: light, and quick to print. TRAYS STACK: a foot under each fits into the rim of the one below. A handle slot at each short end takes a
hand or a gripper; in a drawer too low for it the tray has none and is taken by its rim (handles is then empty).

SHAPES. A part may bring shape dict(high_mm, outline_mm [(x, y), ...] as it rests, seen from above, 0, 0 under its middle of weight, grips [dict(opens_mm, along_deg, touch_mm)] narrowest first): econ's
export from a machine's CAD. Then it lies as it rests, turned so that the jaws of its best grip close straight across the tray; its place says by how much (turn_deg) and how much of the jaw bears. With a shape
small parts are posed one by one too. CUT BY LASER INSTEAD (econ 2026-12-31: a printed set for one Voron 0.2 weighs 5.1 kg): build_laser() lays the same places out in plywood layers glued on a thin floor: a thin upper layer, and under it as
many thick ones as the tallest part asks for, the pockets cut right through; no print, minutes instead of days. Two boards with a slot stand up at its ends to lift it by.

WHAT IS FLAT (under `flat` high: nuts, washers) stands on a low pad narrower than its grip, so that the jaws reach below it and bear on all of it.
Without a shape a part is its box: a real one may lie less steadily, or be gripped on a softer or curved place. mm, g and kg as named; pure; nothing has a default.
"""
import bisect
import json
import math

from polariNoCode.analysis_calls import read_only
from shelving.custom import plywood_cabinet as PC
from shelving.custom import printed_unit as P

#: a tray's own sizes. most: the largest tray, as printed on a Prusa CORE One with room to spare; play: round a part; fill: how much of a poured cell parts take; handle: (long, high) of the slot, over which a
#: bridge stays; foot: how deep one tray sits in the rim of another
KNOBS = dict(most=(240.0, 200.0), floor=1.6, wall=1.6, play=0.5, jaw_play=1.0, fill=0.35, deep_share=0.6, least_deep=6.0, foot=2.0, foot_play=0.3, handle=(80.0, 18.0), bridge=5.0, flat=6.0, pad=3.0, least_touch=3.0, screw_gap=4.0, hole_play=0.4, over=2.0)
NOT_CHECKED = ('the true shape of a part that brings none: it is taken as its box', 'holes and hollows under a part: only its outer outline is known', 'whether the jaw reaches every place from where the arm stands', 'a part that tips as it is let go', 'wear and warping of the print', 'trays that nest into one '
               'another when empty: these stack, full or empty')


def printer(name, edge=5.0):
    """the largest tray a printer makes, by its name among our tools (voron.voron_capability_seed): voron-0.2-fdm, voron-2.4-250-fdm, -300-, -350- (Dustin 2026-12-31: the 350 first, all sizes kept). Its
    figures are how far the axes travel, so `edge` stays free all round. -> (long, wide), and how high"""
    from voron.voron_capability_seed import SEED_VORON_LIMITS as L
    v = {x['key']: x['value'] for x in L if x['capability_ref'] == name and x['key'].startswith('build_')}
    if len(v) != 3:
        raise ValueError('part_trays: %s is not a printer among our tools' % name)
    return (v['build_x'] - 2 * edge, v['build_y'] - 2 * edge), v['build_z']


def _lie(p):
    """(the longer way, the narrower way, height) as it lies on its largest face"""
    a, b, c = sorted((float(v) for v in p['size_mm']), reverse=True)
    return a, b, c


def _cell(p, jaw, k):
    """what one posed part takes on the tray's floor, walls not counted: -> dict(size (x, y) with the part's long way along x, grip)"""
    a, b, c = _lie(p)
    gap = jaw['thick_mm'] + k['jaw_play']
    w = b + 2 * k['play']
    if w > jaw['opens_mm'] or a < jaw['wide_mm']:
        return dict(size=(a + 2 * k['play'], b + 2 * k['play']), grip=None, high=c)
    return dict(size=(a + 2 * k['play'], b + 2 * k['play'] + 2 * gap), grip=dict(width_mm=b, gap=gap), high=c)


def _shaped(p, jaw, k):
    """as _cell(), for a part that brings its shape; its own frame is turned so that the jaws move along y"""
    q = p['shape']
    good = [g for g in q['grips'] if g['opens_mm'] + 2 * k['play'] <= jaw['opens_mm']]
    g = next((g for g in good if g['touch_mm'] >= k['least_touch']), max(good, key=lambda g: g['touch_mm'], default=None))
    turn = 90.0 - g['along_deg'] if g else 0.0
    c, s_ = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    pts = [(x * c - y * s_, x * s_ + y * c) for x, y in q['outline_mm']]
    x0, x1, y0, y1 = min(x for x, _ in pts), max(x for x, _ in pts), min(y for _, y in pts), max(y for _, y in pts)
    pocket = (x0 - k['play'], x1 + k['play'], y0 - k['play'], y1 + k['play'])
    flat = q['high_mm'] < k['flat'] and g is not None
    if g is None:
        return dict(size=(pocket[1] - pocket[0], pocket[3] - pocket[2]), grip=None, high=q['high_mm'], frame=dict(turn=turn, pocket=pocket, pts=pts, pad=None))
    # where the outline meets the jaws: over the jaw's width about the middle of weight
    half = jaw['wide_mm'] / 2.0
    ys = [y for x, y in _along(pts) if -half <= x <= half] or [y0, y1]
    lo, hi, room = min(ys), max(ys), jaw['thick_mm'] + k['jaw_play']
    if hi - lo + 2 * k['play'] > jaw['opens_mm']:                # the outline is wider there than its grip says: no jaw spans it
        return dict(size=(pocket[1] - pocket[0], pocket[3] - pocket[2]), grip=None, high=q['high_mm'], frame=dict(turn=turn, pocket=pocket, pts=pts, pad=None))
    slot = (-half - k['jaw_play'], half + k['jaw_play'], min(lo - room, pocket[2]), max(hi + room, pocket[3]))
    whole = (min(pocket[0], slot[0]), max(pocket[1], slot[1]), slot[2], slot[3])
    pad = (max(pocket[0], -half - 20.0), min(pocket[1], half + 20.0), lo + 1.0, hi - 1.0) if flat and hi - lo > 2.5 else None
    return dict(size=(whole[1] - whole[0], whole[3] - whole[2]), high=q['high_mm'] + (k['pad'] if pad else 0.0), grip=dict(width_mm=hi - lo, middle=(lo + hi) / 2.0, touch_mm=g['touch_mm'], gap=room),
                frame=dict(turn=turn, pocket=pocket, slot=slot, whole=whole, pts=pts, pad=pad))


def _along(pts, step=0.5):
    """the outline as points close together"""
    out = []
    for (a, b), (c, d) in zip(pts, pts[1:] + pts[:1]):
        n = max(1, int(math.hypot(c - a, d - b) / step))
        out += [(a + (c - a) * i / n, b + (d - b) * i / n) for i in range(n)]
    return out


def build(order, k):
    if set(k) != set(KNOBS) or set(order) != {'drawer_mm', 'parts', 'jaw', 'carry_kg'} or set(order['jaw']) != {'opens_mm', 'thick_mm', 'wide_mm', 'deep_mm'}:
        raise ValueError('part_trays: an order states drawer_mm, parts, jaw (opens_mm, thick_mm, wide_mm, deep_mm) and carry_kg; every knob is stated')
    for p in order['parts']:
        if set(p) - {'shape'} != {'name', 'size_mm', 'g', 'count', 'need', 'screw'} or p['need'] not in ('body', 'board', 'small') or min(p['size_mm']) <= 0 or p['g'] < 0 or p['count'] < 1:
            raise ValueError("part_trays: a part states name, size_mm, g, count, need ('body', 'board' or 'small') and screw (or None)")
    if not order['parts']:
        raise ValueError('part_trays: no parts')
    jaw, why = order['jaw'], []
    room = tuple(min(m, d - 1.0) for m, d in zip(k['most'], order['drawer_mm'][:2]))      # 1 mm of air in the drawer
    inner = (room[0] - 2 * k['wall'], room[1] - 2 * k['wall'])
    items = []
    for p in order['parts']:
        s = p['screw'] if p['need'] == 'small' else None
        if s:
            # head up in a hole, in rows; the driver's nose or a jaw takes it by the head
            pitch = s['head_mm'] + k['screw_gap']
            per = max(1, int(inner[0] // pitch))
            left = p['count']
            while left:
                rows = min(math.ceil(left / per), max(1, int(inner[1] // pitch)))
                here = min(left, rows * per)
                cols = min(here, per) if rows == 1 else max(1, math.ceil(here / rows))
                here = min(left, rows * cols)
                items.append(dict(kind='screws', part=p, n=here, size=(cols * pitch, rows * pitch), cols=cols, pitch=pitch, high=s['long_mm'] + s['head_mm'], floor=s['long_mm'] + 1.0, kg=here * p['g'] * 1e-3))
                left -= here
        elif p['need'] == 'small' and not p.get('shape'):
            vol = p['size_mm'][0] * p['size_mm'][1] * p['size_mm'][2] * p['count'] / k['fill']
            deep = max(k['least_deep'], 1.5 * max(p['size_mm']))
            deep = min(max(deep, vol / (inner[0] * inner[1])), 25.0) if vol / (inner[0] * inner[1]) <= 25.0 else 25.0
            side = max(math.sqrt(vol / deep), max(p['size_mm']) + 2.0, 20.0)      # 20: a fingertip must get in
            items.append(dict(kind='poured', part=p, n=p['count'], size=(side, max(vol / deep / side, max(p['size_mm']) + 2.0, 20.0)), high=deep, floor=0.0, kg=p['count'] * p['g'] * 1e-3))
        else:
            c = _shaped(p, jaw, k) if p.get('shape') else _cell(p, jaw, k)
            for _ in range(p['count']):
                items.append(dict(kind='posed', part=p, n=1, size=c['size'], grip=c['grip'], high=c['high'], frame=c.get('frame'), floor=0.0, kg=p['g'] * 1e-3))
    ok = []
    for it in items:
        w, d = it['size'][0] + k['wall'], it['size'][1] + k['wall']
        flat = (w <= inner[0] + k['wall'] and d <= inner[1] + k['wall']) or (d <= inner[0] + k['wall'] and w <= inner[1] + k['wall'])
        high = k['floor'] + max(it['high'], it['floor']) + k['over'] + k['foot'] <= order['drawer_mm'][2]
        if flat and high and it['kg'] < order['carry_kg']:
            ok.append(it)
        else:
            text = '%s %s' % (it['part']['name'], 'is larger than a tray' if not flat else 'is higher than its drawer' if not high else 'is too heavy to carry')
            if text not in why:
                why.append(text)
    keep = 0.1                                                   # kg kept for the tray itself, more when that proves too little
    for _ in range(6):
        trays = _lay(ok, inner, k, order['carry_kg'], keep, jaw)
        out = [_tray(t, k, order['drawer_mm'][2]) for t in trays]
        if all(t['full_kg'] <= order['carry_kg'] for t in out):
            break
        keep = max(t['kg'] for t in out) + 0.02
    for n, t in enumerate(out):
        if t['full_kg'] > order['carry_kg']:
            why.append('tray %d weighs %.1f kg full, %.1f may be carried' % (n + 1, t['full_kg'], order['carry_kg']))
    by_hand = sorted({p['part'] for t in out for p in t['places'] if p['grip'] is None} | {c['part'] for t in out for c in t['cells']})
    return dict(fits=not why, why_not=why, trays=out, only_by_hand=by_hand, not_checked=list(NOT_CHECKED))


def _lay(ok, inner, k, carry, keep, jaw):
    """tall ones and large ones first, so that a tray holds things of one height"""
    ok = sorted(ok, key=lambda i: (-i['high'], -i['size'][0] * i['size'][1], i['part']['name']))
    trays = []
    for it in ok:
        best = None
        for n, t in enumerate(trays):
            if t['laid'] and t['load'] + it['kg'] + keep > carry:
                continue
            for turn in (0, 90):
                w, d = it['size'] if not turn else it['size'][::-1]
                at = PC._place(t['free'], w + k['wall'], d + k['wall'])
                if at and (best is None or at[:2] < best[0]):
                    best = (at[:2], n, at[2], turn)
        if best is None:
            trays.append(dict(free=[(0.0, 0.0, inner[0] + k['wall'], inner[1] + k['wall'])], laid=[], load=0.0, jaw=jaw))
            t = trays[-1]
            opts = [(PC._place(t['free'], *(v + k['wall'] for v in (it['size'] if not turn else it['size'][::-1]))), turn) for turn in (0, 90)]
            at, turn = min((o for o in opts if o[0]), key=lambda o: o[0][:2])
            best = (at[:2], len(trays) - 1, at[2], turn)
        _, n, f, turn = best
        t = trays[n]
        w, d = it['size'] if not turn else it['size'][::-1]
        (x, y), t['free'] = PC._take(t['free'], f, w + k['wall'], d + k['wall'])
        t['laid'].append(dict(it, at=(x, y), turn=turn, lies=(w, d)))
        t['load'] += it['kg']
    return trays


def _tray(t, k, most_high):
    W, D = (max(i['at'][a] + i['lies'][a] for i in t['laid']) for a in (0, 1))
    hx, hy = k['handle'][0] + 2 * k['wall'], 0.0
    W, D = W + 2 * k['wall'], max(D + 2 * k['wall'], hx + hy)
    zf = k['foot'] + k['floor']
    tall = lambda i: max(k['least_deep'], k['deep_share'] * i['high']) if i['kind'] == 'posed' else i['high'] if i['kind'] == 'poured' else i['floor']      # how high its walls, or a screw block, stand
    zb = zf + max(tall(i) for i in t['laid'])
    top = zf + max(i['high'] for i in t['laid']) + k['over']       # the rim: over everything
    low = max((zf + tall(i) for i in t['laid']), default=zf)
    held = max(top, low + k['handle'][1] + k['bridge'])
    handles = held <= most_high
    top = held if handles else max(top, zb)
    pads, flat_ = [], []
    cuts, rings, places, cells, holes, used = [], [], [], [], [], {}
    jaw_wide = t['jaw']['wide_mm']
    for i in t['laid']:
        x, y = i['at'][0] + k['wall'], i['at'][1] + k['wall']
        w, d = i['lies']
        p, first, zi = i['part'], len(cuts), zf + tall(i)
        if i['kind'] == 'poured':
            cuts.append((x, x + w, y, y + d))
            flat_.append(dict(rects=cuts[first:], pad=None, high=i['high'], place=None))
            cells.append(dict(part=p['name'], at_mm=(x + w / 2.0, y + d / 2.0, zf), size_mm=(w, d, i['high']), count=i['n']))
        elif i['kind'] == 'screws':
            for n in range(i['n']):
                a, b = (n % i['cols'] + 0.5) * i['pitch'], (n // i['cols'] + 0.5) * i['pitch']
                a, b = (a, b) if not i['turn'] else (b, a)
                flat_.append(dict(hole=(x + a, y + b, p['screw']['shank_mm'] + k['hole_play']), long=p['screw']['long_mm'], head=p['screw']['head_mm'], place=len(places)))
                holes.append((x + a, y + b, p['screw']['shank_mm'] + k['hole_play'], zi - i['floor'], zi))
                used[p['name']] = used.get(p['name'], 0) + 1
                places.append(dict(part=p['name'], no=used[p['name']], at_mm=(x + a, y + b, zi - p['screw']['long_mm']), turned=0, size_mm=(p['screw']['head_mm'], p['screw']['head_mm'], i['high']),
                                   grip=dict(width_mm=p['screw']['head_mm'], along='x', **{'from': 'above'}, reach_mm=p['screw']['head_mm'], lift_mm=p['screw']['long_mm'] + top - zi + 5.0)))
        elif i.get('frame'):
            # the cell's own frame, turned or not, put onto the tray: u along the part's x, v along the way the jaws move
            fr, gp = i['frame'], i['grip']
            box = fr.get('whole', fr['pocket'])
            on = (lambda u, v: (x + u - box[0], y + v - box[2])) if not i['turn'] else (lambda u, v: (x + box[3] - v, y + u - box[0]))
            rect = lambda q: (lambda a, b: (min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])))(on(q[0], q[2]), on(q[1], q[3]))
            cuts += [rect(fr['pocket'])] + ([rect(fr['slot'])] if gp else [])
            up = k['pad'] if fr['pad'] else 0.0
            if fr['pad']:
                pads.append(rect(fr['pad']))
            mid = on(0.0, 0.0)
            outline = [on(u, v) for u, v in fr['pts']]
            grip = dict(width_mm=gp['width_mm'], along='y' if not i['turn'] else 'x', **{'from': 'above'}, at_mm=on(0.0, gp['middle']), touch_mm=gp['touch_mm'], weak=gp['touch_mm'] < k['least_touch'],
                        reach_mm=min(t['jaw']['deep_mm'], i['high'] - up + min(up, 2.0)), lift_mm=top - zf + 5.0) if gp else None
            used[p['name']] = used.get(p['name'], 0) + 1
            places.append(dict(part=p['name'], no=used[p['name']], at_mm=(mid[0], mid[1], zf + up), turned=i['turn'], turn_deg=(fr['turn'] + i['turn']) % 360.0,
                               size_mm=(max(u for u, _ in outline) - min(u for u, _ in outline), max(v for _, v in outline) - min(v for _, v in outline), i['high'] - up), outline_mm=outline, grip=grip))
            m = k['wall']
            rings.append((zi, [(a - m, b + m, c - m, e + m) for a, b, c, e in cuts[first:]]))
            flat_.append(dict(rects=cuts[first:], pad=pads[-1] if fr['pad'] else None, high=i['high'] - up, place=len(places) - 1))
        else:
            a, b, c = _lie(p)
            q = (a, b) if not i['turn'] else (b, a)
            if i['grip']:
                # the part's own pocket, and the two gaps for the jaws at the middle of its long sides
                g, half = i['grip']['gap'], (jaw_wide + 2 * k['jaw_play']) / 2.0
                mx, my = x + w / 2.0, y + d / 2.0
                if not i['turn']:
                    cuts += [(x, x + w, y + g, y + d - g), (mx - half, mx + half, y, y + d)]
                else:
                    cuts += [(x + g, x + w - g, y, y + d), (x, x + w, my - half, my + half)]
                grip = dict(width_mm=b, along='y' if not i['turn'] else 'x', **{'from': 'above'}, reach_mm=min(t['jaw']['deep_mm'], c), lift_mm=top - zf + 5.0)
            else:
                cuts.append((x, x + w, y, y + d))
                grip = None
            flat_.append(dict(rects=cuts[first:], pad=None, high=c, place=len(places)))
            used[p['name']] = used.get(p['name'], 0) + 1
            places.append(dict(part=p['name'], no=used[p['name']], at_mm=(x + w / 2.0, y + d / 2.0, zf), turned=i['turn'], size_mm=(q[0], q[1], c), grip=grip))
        m = k['wall']
        rings.append((zi, [(x, x + w, y, y + d)] if i['kind'] == 'screws' else [(a - m, b + m, c - m, e + m) for a, b, c, e in cuts[first:]]))
    # ---- the solid as boxes: foot, floor, the pockets' walls slice by slice, the rim with its handle slots
    f = k['wall'] + k['foot_play']
    hl, hh = k['handle']
    boxes = [((f, W - f), (f, D - f), (0.0, k['foot'])), ((0.0, W), (0.0, D), (k['foot'], zf))]
    below = zf
    for z in sorted({z for z, _ in rings}):                      # what stands at least so high, less every pocket
        for a, b, c, d in _cells([q for zz, qs in rings if zz >= z for q in qs] + [(0.0, W, 0.0, k['wall']), (0.0, W, D - k['wall'], D), (0.0, k['wall'], 0.0, D), (W - k['wall'], W, 0.0, D)], cuts, W, D):
            boxes.append(((a, b), (c, d), (below, z)))
        below = z
    boxes += [((0.0, W), (0.0, k['wall']), (zb, top)), ((0.0, W), (D - k['wall'], D), (zb, top))]
    for x0 in (0.0, W - k['wall']):
        if not handles:
            boxes.append(((x0, x0 + k['wall']), (0.0, D), (zb, top)))
            continue
        z0 = top - k['bridge'] - hh
        boxes += [((x0, x0 + k['wall']), (0.0, D), (zb, z0)), ((x0, x0 + k['wall']), (0.0, D), (top - k['bridge'], top)), ((x0, x0 + k['wall']), (0.0, (D - hl) / 2.0), (z0, top - k['bridge'])),
                  ((x0, x0 + k['wall']), ((D + hl) / 2.0, D), (z0, top - k['bridge']))]
    boxes += [((a, b), (c, d), (zf, zf + k['pad'])) for a, b, c, d in pads]
    boxes = [b for b in boxes if all(v[1] - v[0] > 1e-6 for v in b)]
    vol = sum(math.prod(v[1] - v[0] for v in b) for b in boxes) - sum(math.pi * d ** 2 / 4.0 * (z - a) for _, _, d, a, z in holes)
    kg = vol * P.PLA_KG_M3 * 1e-9
    return dict(outer_mm=(W, D, top), kg=kg, full_kg=kg + t['load'], stacks_mm=top - k['foot'], handles=[] if not handles else [dict(at_mm=(x, D / 2.0, top - k['bridge'] / 2.0), long_mm=hl, thick_mm=k['wall']) for x in (k['wall'] / 2.0, W - k['wall'] / 2.0)],
                places=places, cells=cells, solid=dict(boxes=boxes, holes=[('cyl', (x, y, 0.0), 2, d, a, z + 1.0) for x, y, d, a, z in holes]), block_mm=zb, load=t['load'], cutting=flat_)


def _cells(adds, cuts, W, D):
    """rectangles covering the walls less the pockets; pieces may touch at a point only, so this does not go through plywood_unit.region"""
    clip = lambda q: (max(q[0], 0.0), min(q[1], W), max(q[2], 0.0), min(q[3], D))
    adds = [clip(q) for q in adds]
    xs, ys = (sorted({round(v, 6) for q in adds + list(cuts) for v in q[a:a + 2]}) for a in (0, 2))
    mx, my = ([(a + b) / 2.0 for a, b in zip(q, q[1:])] for q in (xs, ys))
    rows = [bytearray(len(mx)) for _ in my]
    for rs, v in ((adds, 1), (cuts, 0)):
        for a, b, c, d in rs:
            i0, i1 = bisect.bisect_right(mx, a), bisect.bisect_left(mx, b)
            if i1 > i0:
                for j in range(bisect.bisect_right(my, c), bisect.bisect_left(my, d)):
                    rows[j][i0:i1] = bytes([v]) * (i1 - i0)
    out = []
    for j, row in enumerate(rows):                              # runs along x as one rectangle
        i = 0
        while i < len(row):
            if not row[i]:
                i += 1
                continue
            e = i
            while e < len(row) and row[e]:
                e += 1
            out.append((xs[i], xs[e], ys[j], ys[j + 1]))
            i = e
    return out


#: a tray cut by laser: walls between pockets no thinner than `wall`, the largest tray, so that two with their boards go on one sheet; hold: how much of a part's height its pocket takes, at most `layers` thick layers; board: (from
#: the tray's end inwards, how high over the parts)
LASER = dict(KNOBS, most=(281.0, 385.0), wall=4.0, hold=0.3, layers=3, board=6.0)


def build_laser(order, k):
    """as build(), cut from plywood: the same order, the same places, jaws, reasons; at_mm and lift_mm for this tray. Also blanks and sheets, all trays cut as one lot. A plywood tray weighs more than a printed one: where one comes out too
    heavy to carry, the parts are shared out over more trays; the answer as first worked out stays when that does not help"""
    first = a = _laser(order, k, order['carry_kg'])
    parts_kg = order['carry_kg']
    for _ in range(8):
        over = max([t['full_kg'] for t in a['trays']] or [0.0]) - order['carry_kg']
        if over <= 0:
            break
        parts_kg -= over + 0.005
        if parts_kg <= 0:
            break
        a = _laser(order, k, parts_kg)
        if a['fits']:
            return a
    return first


def _laser(order, k, parts_kg):
    """one try: parts_kg is what the printed tray is laid out for, the limit itself stays"""
    from shelving.custom import plywood_unit as W
    own = {n: v for n, v in k.items() if n in KNOBS}
    bk = PC.KNOBS
    thin, thick = bk['stock']['thin'][0], bk['stock']['thick'][0]
    high = order['drawer_mm'][2]
    a = build(dict(order, carry_kg=parts_kg, drawer_mm=[*order['drawer_mm'][:2], 1e4]), own)                       # heights are judged here
    why, pieces, out = [w for w in a['why_not']], [], []
    for n, t in enumerate(a['trays']):
        w, d = t['outer_mm'][:2]
        tall = max(q['high'] for q in t['cutting'] if 'hole' not in q) if any('hole' not in q for q in t['cutting']) else 0.0
        bolts = max((q['long'] for q in t['cutting'] if 'hole' in q), default=0.0)
        want = max(k['hold'] * tall, min(0.6 * bolts, thin + 2 * thick), thin + 1.0)
        m = min(k['layers'], max(1, math.ceil((want - thin) / thick)))
        deep = thin + m * thick
        end = k['board']                                          # room for the two boards, beside the pockets
        W_ = w + 2 * end
        name = 'tray %d' % (n + 1)
        move = lambda q: (q[0] + end, q[1] + end, q[2], q[3])
        all_, top_only, below = [], [], []
        for q in t['cutting']:
            if 'hole' in q:
                x, y, dia = q['hole']
                all_.append((x + end - dia / 2.0, x + end + dia / 2.0, y - dia / 2.0, y + dia / 2.0))
            elif q['pad']:
                # a flat part lies in the thin upper layer, on what is left standing of the next one between the two slots for the jaws
                top_only += [move(r_) for r_ in q['rects']]
                sx0, sx1, sy0, sy1 = q['rects'][-1]
                px0, px1, py0, py1 = q['pad']
                below += [move(r_) for r_ in ([(sx0, sx1, sy0, py0), (sx0, sx1, py1, sy1)] if (sy1 - sy0) - (py1 - py0) > (sx1 - sx0) - (px1 - px0) + 1e-6 else [(sx0, px0, sy0, sy1), (px1, sx1, sy0, sy1)])]
            else:
                all_ += [move(r_) for r_ in q['rects']]
        rise = max(max((c['size_mm'][2] for c in t['places']), default=0.0), deep)
        over = thin + rise + k['over']                             # to over everything that stands in it
        top = max(over, thin + deep + k['handle'][1] + k['bridge'] + 4.0)
        boards = top <= high
        if over > high:
            why.append('%s is %.0f mm high, its drawer %.0f' % (name, over, high))
        slot = [(x0, x0 + thick, d * f - 10.0, d * f + 10.0) for x0 in (0.0, W_ - thick) for f in (0.2, 0.8)] if boards else []
        slot = [(min(q[0], -1.0) if q[0] == 0.0 else q[0], q[1] if q[0] == 0.0 else W_ + 1.0, q[2], q[3]) for q in slot]
        mine = [W._piece(name + ', floor', 'tray', 'thin', thin, 'xy', 0.0, 'x', [(0.0, W_, 0.0, d)])]
        mine += [W._piece('%s, layer %d' % (name, j + 1), 'tray', 'thick', thick, 'xy', thin + j * thick, 'x', [(0.0, W_, 0.0, d)], all_ + below + slot) for j in range(m)]
        mine.append(W._piece(name + ', upper layer', 'tray', 'thin', thin, 'xy', thin + m * thick, 'x', [(0.0, W_, 0.0, d)], all_ + top_only + slot))
        if boards:
            hl, hh = min(k['handle'][0], d - 30.0), k['handle'][1]
            for x0, side in ((0.0, 'left'), (W_ - thick, 'right')):
                legs = [(d * f - 10.0 + 0.1, d * f + 10.0 - 0.1, thin, thin + deep) for f in (0.2, 0.8)]
                mine.append(W._piece('%s, %s handle' % (name, side), 'tray', 'thick', thick, 'yz', x0, 'y', [(0.0, d, thin + deep, top)] + legs, [((d - hl) / 2.0, (d + hl) / 2.0, top - k['bridge'] - hh, top - k['bridge'])]))
        kg = sum(p['area_mm2'] * p['t'] * PC.DENSITY * 1e-9 for p in mine)
        places = []
        for c, q in _pairs(t):
            c = dict(c)
            z = thin + deep - (q['long'] if 'hole' in q else 0.0) if 'hole' in q else thin + m * thick if q['pad'] else thin
            c['at_mm'] = (c['at_mm'][0] + end, c['at_mm'][1], max(z, thin))
            if c.get('outline_mm'):
                c['outline_mm'] = [(x + end, y) for x, y in c['outline_mm']]
            if c['grip']:
                g = dict(c['grip'], lift_mm=(top if boards else over) - c['at_mm'][2] + 5.0)
                if 'at_mm' in g:
                    g['at_mm'] = (g['at_mm'][0] + end, g['at_mm'][1])
                c['grip'] = g
            places.append(c)
        full = kg + t['load']
        if full > order['carry_kg']:
            why.append('%s weighs %.1f kg full, %.1f may be carried' % (name, full, order['carry_kg']))
        out.append(dict(outer_mm=(W_, d, top if boards else over), kg=kg, full_kg=full, deep_mm=deep, handles=[dict(at_mm=(x, d / 2.0, top - k['bridge'] / 2.0), long_mm=hl, thick_mm=thick) for x in (thick / 2.0, W_ - thick / 2.0)] if boards else [],
                        places=places, cells=[dict(c, at_mm=(c['at_mm'][0] + end, c['at_mm'][1], thin)) for c in t['cells']], pieces=mine))
        pieces += mine
    sheets, bad = PC.blanks(pieces, bk)
    why += bad
    bed = bk['bed_mm'][0] * bk['bed_mm'][1] * 1e-6
    count = {x: sum(q['t'] == x for q in sheets) for x in sorted({q['t'] for q in sheets})}
    return dict(fits=not why, why_not=why, trays=out, only_by_hand=a['only_by_hand'], sheets=sheets, sheets_used={x: dict(count=c, m2=c * bed) for x, c in count.items()},
                not_checked=list(NOT_CHECKED[:-1]) + ['trays cut by laser do not stack', 'burnt edges marking a part'])


def lot(answers):
    """the sheets when the trays of several orders are cut as one lot; never more than one order after the other. -> dict {thickness: dict(count, m2)}"""
    pieces = [dict(p, name='order %d: %s' % (n + 1, p['name'])) for n, a in enumerate(answers) for t in a['trays'] for p in t['pieces']]
    sheets, bad = PC.blanks(pieces, PC.KNOBS)
    if bad:
        raise ValueError('part_trays: %s' % '; '.join(bad))
    bed, each = PC.KNOBS['bed_mm'][0] * PC.KNOBS['bed_mm'][1] * 1e-6, {}
    for a in answers:
        for x, v in a['sheets_used'].items():
            each[x] = each.get(x, 0) + v['count']
    got = {x: sum(q['t'] == x for q in sheets) for x in sorted({q['t'] for q in sheets})}
    return {x: dict(count=min(c, each[x]), m2=bed * min(c, each[x])) for x, c in got.items()}


def _pairs(t):
    """each posed part with what is cut for it"""
    by = {q['place']: q for q in t['cutting'] if q['place'] is not None}
    return [(c, by[n]) for n, c in enumerate(t['places'])]


def solids(trays, room_mm):
    return dict(room_mm=room_mm, screws=[], parts=[dict(name='tray %d' % (n + 1), kind='tray', up='+z', boxes=[tuple(tuple(float(v) + (400.0 * n if a == 0 else 0.0) for v in q) for a, q in enumerate(b)) for b in t['solid']['boxes']],
                                                        cuts=[('cyl', (c[1][0] + 400.0 * n, c[1][1], c[1][2])) + tuple(c[2:]) for c in t['solid']['holes']]) for n, t in enumerate(trays)])


@read_only
def trays_build(manager=None, order_json='', printer_name='voron-2.4-350-fdm', made='printed'):
    """the analysis shelving-part-trays: an order as build() takes it, as JSON, and the printer the trays are for (the Voron 2.4 of 350 unless said), or made='laser' for plywood layers. A LIST of orders gives the
    answers apart and, by laser, the sheets of all cut as one lot; the answer without the solids"""
    try:
        if made not in ('printed', 'laser'):
            raise ValueError("made is 'printed' or 'laser'")
        orders = json.loads(order_json) if isinstance(order_json, str) else order_json
        if isinstance(orders, list):                             # several orders: each answer apart, and for the laser the sheets of all as one lot
            each = [trays_build(order_json=o, printer_name=printer_name, made=made) for o in orders]
            wrong = next((e for e in each if not e['ok']), None)
            if wrong or not each:
                return wrong or dict(ok=False, error='the order is not right: an empty list')
            fits = all(e['fits'] for e in each)
            sheets = {'%g' % t: v for t, v in lot([build_laser(o, LASER) for o in orders]).items()} if made == 'laser' and fits else {}
            return dict(ok=True, fits=fits, orders=each, sheets_used=sheets)
        if made == 'laser':
            a = build_laser(orders, LASER)
            words = {'%g' % t: v for t, v in a['sheets_used'].items()}
            return dict(a, ok=True, sheets_used=words, trays=[{n: v for n, v in t.items() if n != 'pieces'} for t in a['trays']])
        most, high = printer(printer_name or 'voron-2.4-350-fdm')
        o = json.loads(order_json) if isinstance(order_json, str) else order_json
        a = build(dict(o, drawer_mm=[*o['drawer_mm'][:2], min(o['drawer_mm'][2], high)]), dict(KNOBS, most=most))
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
    return dict(a, ok=True, trays=[{n: v for n, v in t.items() if n not in ('solid', 'cutting', 'load')} for t in a['trays']])
