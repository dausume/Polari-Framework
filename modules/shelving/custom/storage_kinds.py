"""
@module shelving.custom.storage_kinds

THE WAYS A SET OF PARTS MAY BE KEPT, each drawer sized to its purpose, with what a way costs in room and wood and gives in access (Dustin 2026-12-31: "each individual kind of shelf being tailored to purposes"; "engineered for easy
assembly and organization access by both robotic and human arms"). maker_kits kit-storage-search chooses for a whole parts list; this is the calculator it asks, one kind of parts at a time.

  piled      on each other, the largest below; what lies above a part is moved first
  lanes      a lane for each kind, alike ones on each other: the top one is as good as any, so nothing is moved
  lying      each on the floor by itself
  on edge    each on its long edge in two combs, taken by its upper edge
  standing   each on its end, through two plates with a hole for each, taken by its upper end

  layout(way, parts, inside, order) -> dict(drawers, access, wood_m2) or dict(why)
  store(way, order)                 the best cabinet over the inside sizes, plywood_cabinet.build has the last word -> the common answer: dict(fits, why_not, way, outer_mm, inside_mm, columns, litres, empty_kg, sheets_used, own_kg,
                                    own_m2 (combs, plates with holes: 3 mm, not in sheets_used), drawers [[from the bottom up]], access, not_checked)
  a drawer   dict(high_mm, kg, heaviest, puts [dict(part, at_mm, size_mm, turned, up_mm, before)]): at_mm its corner, up_mm how high it reaches, before: how many others are moved first
  access     one a kind: dict(part, count, before, hand, jaw, span_mm, clear_mm, lift_mm, by): hand, jaw 'yes' | 'no' | 'unknown'; clear_mm: air beside it at its worst; by 'shape' | 'box': where its span is from
  order      dict(parts [dict(name, size_mm, g, count, shape or None)], hand dict(finger_mm) or None, jaw dict(opens_mm, thick_mm, wide_mm, deep_mm) or None, wides, deeps, columns, pile_mm, by 'litres' | 'empty_kg', load_factor,
             tip_margin, open_rule). hand or jaw None: nobody asks for it, its answer is 'unknown'. The gap between parts is what the widest of those named needs

LEANING. In a comb or hole with `play` on each side a part leans: held over the lower `hold` of its height its top comes PLAY * (2 / HOLD - 1) out of place, two neighbours that much towards each other; the gap is wider by both.
SHAPE, as in part_trays: grips say how far a jaw opens over the part as it LIES. Without one it is its outer box.
NOT here: a part that bows, tips over in the hand or is scratched; the arm's reach and what it carries; whether a part bears standing on its edge or end. mm, kg, g as named; pure; no order has a default.
"""
import json

from polariNoCode.analysis_calls import read_only
from shelving.custom import plywood_cabinet as PC

WAYS = ('piled', 'lanes', 'lying', 'on edge', 'standing')
OVER, LEAST = 2.0, 20.0                       # air over the parts; the lowest drawer that still takes a runner
HOLD, PLAY, WEB, PLY = 0.5, 0.3, 4.0, 3.0     # share of its height a comb holds; air on each side in it; wood between two holes end to end; the sheet it is cut from
JAW_PLAY = 1.0                                # as part_trays
LEAN = PLAY * (2.0 / HOLD - 1.0)
KEYS = {'parts', 'hand', 'jaw', 'wides', 'deeps', 'columns', 'pile_mm', 'by', 'load_factor', 'tip_margin', 'open_rule'}
NOT_CHECKED = ('a part that bows, or tips as it is let go', 'the reach and the load of the arm', 'whether a part bears standing on its edge or end', 'scratches between parts that lie on each other', 'the combs\' strength and how they are fastened')


def _need(o):
    """air a finger or a jaw asks beside a part: the wider of those named"""
    if o['hand'] is None and o['jaw'] is None:
        raise ValueError('storage_kinds: say who reaches in: hand, jaw or both')
    return max(([o['hand']['finger_mm']] if o['hand'] else []) + ([o['jaw']['thick_mm'] + JAW_PLAY] if o['jaw'] else []))


def _pack(items, wide, deep, most=float('inf')):
    """most: grams one floor may carry, unless a single item is heavier. items [(w, d, item)] onto as few floors as this simple laying takes -> [[(x, y, w, d, turned, item)]] or None"""
    floors = []
    for w, d, it in sorted(items, key=lambda i: -i[0] * i[1]):
        best = None
        for n, f in enumerate(floors + [dict(free=[(0.0, 0.0, wide, deep)], put=[], g=0.0)]):
            if f['put'] and f['g'] + sum(p['g'] for p in it) > most:
                continue
            for a, b, turned in ((w, d, 0), (d, w, 90)):
                at = PC._place(f['free'], a, b)
                if at and (best is None or at[:2] < best[0]):
                    best = (at[:2], n, at[2], a, b, turned)
            if best:
                break
        if best is None:
            return None
        _, n, i, a, b, turned = best
        if n == len(floors):
            floors.append(dict(free=[(0.0, 0.0, wide, deep)], put=[], g=0.0))
        (x, y), floors[n]['free'] = PC._take(floors[n]['free'], i, a, b)
        floors[n]['put'].append((x, y, a, b, turned, it))
        floors[n]['g'] += sum(p['g'] for p in it)
    return [f['put'] for f in floors]


def _rows(items, wide, deep, turned, most=float('inf')):
    """combs run straight, so all parts of a drawer stand the same way: items [(long, thick with its gap, item)] side by side in rows, the longest first"""
    along, across = (wide, deep) if turned else (deep, wide)       # along: the parts' long way
    floors = []                                                    # each with its rows, the length they use and the grams they bear, kept as it fills
    for long_, thick, it in sorted(items, key=lambda i: (-i[0], -i[1])):
        if long_ > along or thick > across:
            return None
        g, row, f = sum(p['g'] for p in it), None, None
        for f in floors:
            if f['g'] + g <= most:
                row = next((r for r in f['rows'] if r['used'] + thick <= across + 1e-9), None)
                if row is not None:
                    break
        if row is None:
            f = next((f for f in floors if f['g'] + g <= most and f['long'] + long_ <= along + 1e-9), None)
            if f is None:
                f = dict(rows=[], g=0.0, long=0)
                floors.append(f)
            row = dict(at=f['long'], long=long_, used=0.0, put=[])
            f['rows'].append(row)
            f['long'] += long_
        u, v = row['at'] + (row['long'] - long_) / 2.0, row['used']       # its middle over the row's middle
        row['put'].append((u, v, long_, thick, 90, it) if turned else (v, u, thick, long_, 0, it))
        row['used'] += thick
        f['g'] += g
    return [[q for r in f['rows'] for q in r['put']] for f in floors]


def _stood(row, wide, deep, gap, end, most=float('inf')):
    """parts of like height share a drawer: every way to cut the row, sorted by height, into up to three. end: standing on the end, not the edge"""
    dims = lambda p: (p['s'][1], p['s'][0]) if end else (p['s'][0], p['s'][1])          # (long way on the floor, height)
    row = sorted(row, key=lambda p: -dims(p)[1])
    n, best, done = len(row), None, {}
    steps = [i for i in range(1, n) if dims(row[i])[1] < dims(row[i - 1])[1]]
    if len(steps) > 12:                                                                   # the largest steps matter
        steps = sorted(sorted(steps, key=lambda i: dims(row[i])[1] - dims(row[i - 1])[1])[:12])
    for c in [()] + [(i,) for i in steps] + [(i, j) for i in steps for j in steps if i < j]:
        got = []
        for a, b in zip((0,) + c, c + (n,)):
            if (a, b) in done:                                                            # the same piece of the row in another cut
                got += done[a, b]
                continue
            fs = [f for f in (_rows([(dims(p)[0] + WEB, p['s'][2] + gap, [p]) for p in row[a:b]], wide - gap, deep - gap, t, most) for t in (0, 90)) if f]
            if not fs:
                return None
            done[a, b] = min(fs, key=len)
            got += done[a, b]
        h = sum(max(OVER + PLY + max(dims(q[5][0])[1] for q in f), LEAST) + 8.0 for f in got)       # 8: about what floor and air add to a drawer
        if best is None or h < best[0]:
            best = (h, got)
    return best[1]


def layout(way, parts, inside, o):
    if way not in WAYS:
        raise ValueError('storage_kinds: way is one of %s' % ', '.join(WAYS))
    wide, deep = inside
    one = [dict(name=p['name'], g=p['g'], s=sorted((float(v) for v in p['size_mm']), reverse=True)) for p in parts for _ in range(p['count'])]
    stands = way in ('on edge', 'standing')
    need, most = _need(o), 1000.0 * (o.get('kg_most') or float('inf'))
    gap, wood = need + (2.0 * LEAN if stands else 0.0), 0.0
    # each part has its gap on one side, and the wall's side keeps one more: air on both sides of every part
    if stands:
        got = _stood(one, wide, deep, gap, way == 'standing', most)
        high = lambda p: PLY + p['s'][0 if way == 'standing' else 1]
        for p in one:
            a, b, c = p['s']
            wood += (2 * (c + gap) * HOLD * b if way == 'on edge' else 2 * (b + WEB) * (c + gap)) * 1e-6
    else:
        piles = []
        for p in sorted(one, key=lambda p: (-p['s'][0] * p['s'][1], p['name'])):
            may = lambda u: way != 'lying' and sum(q['s'][2] for q in u) + p['s'][2] <= o['pile_mm'] and (way == 'piled' and u[-1]['s'][0] >= p['s'][0] and u[-1]['s'][1] >= p['s'][1] or u[0]['name'] == p['name'] and u[0]['s'] == p['s'])
            u = next((u for u in piles if may(u)), None)
            u.append(p) if u else piles.append([p])
        got = _pack([(u[0]['s'][0], u[0]['s'][1] + gap, u) for u in piles], wide - gap, deep - gap, most)
    if got is None:
        return dict(why='a part does not go into %g x %g mm %s' % (wide, deep, way))
    drawers, first = [], {}
    for puts in got:
        out = []
        level = max(high(p) for q in puts for p in q[5]) if stands and o.get('level_tops') else None      # low parts stand on strips in their comb, so that no taller neighbour keeps a hand off them
        for x, y, w, d, turned, u in puts:
            z = 0.0
            if level is not None:
                wood += 2 * w * (level - high(u[0])) * 1e-6 if not turned else 2 * d * (level - high(u[0])) * 1e-6
            for i, p in enumerate(u):
                z = (level or high(p)) if stands else z + p['s'][2]
                out.append(dict(part=p['name'], at_mm=(x, y), size_mm=(w, d), turned=turned, up_mm=z, before=len(u) - 1 - i))
                first[p['name']] = min(first.get(p['name'], 99), len(u) - 1 - i)
        top = max(puts, key=lambda q: sum(p['g'] for p in q[5]))
        drawers.append(dict(high_mm=max(OVER + max(p['up_mm'] for p in out), LEAST), kg=sum(p['g'] for q in puts for p in q[5]) * 1e-3, heaviest=dict(kg=sum(p['g'] for p in top[5]) * 1e-3, size_mm=(top[2], top[3])), puts=out))
    own = wood * PLY * PC.DENSITY * 1e-3
    for d in drawers:                                             # combs weigh on the drawers they stand in, by the number of parts
        d['kg'] += own * len(d['puts']) / len(one)
    access, clear = [], need
    for p in parts:
        s = sorted((float(v) for v in p['size_mm']), reverse=True)
        grips = [g['opens_mm'] for g in (p.get('shape') or {}).get('grips', [])]
        span, by = (s[2], 'box') if stands else (min(grips), 'shape') if grips else (s[1], 'box')
        yes = lambda ok: 'yes' if ok else 'no'
        access.append(dict(part=p['name'], count=p['count'], before=first[p['name']], span_mm=span, by=by, clear_mm=clear, lift_mm=max(d['high_mm'] for d in drawers if any(q['part'] == p['name'] for q in d['puts'])) + 5.0,
                           hand='unknown' if o['hand'] is None else yes(clear >= o['hand']['finger_mm'] - 1e-9),
                           jaw='unknown' if o['jaw'] is None else yes(span + JAW_PLAY <= o['jaw']['opens_mm'] and clear >= o['jaw']['thick_mm'] + JAW_PLAY - 1e-9)))
    return dict(drawers=drawers, access=access, wood_m2=wood)


def _parts(parts):
    for p in parts:
        if set(p) != {'name', 'size_mm', 'g', 'count', 'shape'} or len(p['size_mm']) != 3 or min(p['size_mm']) <= 0 or p['g'] < 0 or p['count'] < 1:
            raise ValueError('a part states name, size_mm (three), g, count and shape (or null)')
    if len({p['name'] for p in parts}) != len(parts):
        raise ValueError('two parts bear one name')


def _check(o):
    if set(o) != KEYS or o['by'] not in ('litres', 'empty_kg') or not o['parts'] or not o['wides'] or not o['deeps'] or not o['columns']:
        raise ValueError('an order states exactly %s; by is litres or empty_kg' % ', '.join(sorted(KEYS)))
    _parts(o['parts'])


def store(way, o):
    _check(o)
    best, why, seen = None, '', []
    for wide in o['wides']:
        for deep in o['deeps']:
            x = layout(way, o['parts'], (wide, deep), o)
            if 'why' in x:
                why = why or x['why']
                continue
            ds = sorted(x['drawers'], key=lambda d: -d['kg'])                      # heavy ones low
            for nc in o['columns']:
                if nc <= len(ds):
                    cols = [[] for _ in range(nc)]
                    for d in ds:
                        min(cols, key=lambda c: sum(q['high_mm'] + 8.0 for q in c)).append(d)
                    seen.append((nc * wide * deep * max(sum(d['high_mm'] + 8.0 for d in c) for c in cols), wide, deep, nc, cols, x))
    for _, wide, deep, nc, cols, x in sorted(seen, key=lambda s: s[:4])[:40]:      # the builder judges the 40 smallest
        a = PC.build(dict(inside_mm=(wide, deep), columns=[[dict(high_mm=d['high_mm'], kg=d['kg'], heaviest=d['heaviest']) for d in c] for c in cols], load_factor=o['load_factor'], tip_margin=o['tip_margin'], open_rule=o['open_rule'],
                          form='kit'), PC.KNOBS)
        if not a['fits']:
            why = a['why_not'][0]
            continue
        W, D, H = a['outer_mm']
        own = x['wood_m2'] * PLY * PC.DENSITY * 1e-3
        r = dict(fits=True, why_not=[], way=way, inside_mm=(wide, deep), columns=nc, outer_mm=(W, D, H), litres=W * D * H * 1e-6, empty_kg=a['empty_kg'] + own, own_kg=own, own_m2=x['wood_m2'], foot_mm=a['foot_mm'], margins=a['margins'],
                 sheets_used={'%g' % t: v for t, v in a['sheets_used'].items()}, drawers=cols, access=x['access'], not_checked=list(NOT_CHECKED) + a['not_checked'])
        if best is None or r[o['by']] < best[o['by']]:
            best = r
    return best or dict(fits=False, way=way, why_not=[why], not_checked=list(NOT_CHECKED))


@read_only
def kinds_store(manager=None, order_json='', way=''):
    """the analysis shelving-storage-kinds: one order as store() takes it, as JSON -> every way's answer, or that of the one way named"""
    try:
        o = json.loads(order_json) if isinstance(order_json, str) else order_json
        ways = {w: store(w, o) for w in ([way] if way else WAYS)}
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
    return dict(ok=True, fits=any(a['fits'] for a in ways.values()), ways=ways)


@read_only
def kinds_layout(manager=None, order_json='', way=''):
    """the analysis shelving-storage-layout: the drawers alone, for a search that puts them into a cabinet of its own. order: parts, hand, jaw, pile_mm as in store(), and insides [[wide, deep], ...];
    level_tops, if true: parts on edge or standing are raised on strips until their tops are level (the strips counted in own_m2); kg_most, if stated: the parts one drawer may hold, unless a single part or pile is heavier (combs come on top).
    -> dict(ok, ways {way: [one answer for each inside size, in the order given]}); an answer: dict(fits, inside_mm, why_not, and if it fits drawers, access, own_m2, own_kg (already in the drawers' kg))"""
    try:
        o = json.loads(order_json) if isinstance(order_json, str) else order_json
        if set(o) - {'kg_most', 'level_tops'} != {'parts', 'hand', 'jaw', 'pile_mm', 'insides'} or (o.get('kg_most') is not None and o['kg_most'] <= 0) or not o['parts'] or not o['insides']:
            raise ValueError('an order states exactly parts, hand, jaw, pile_mm and insides [[wide, deep], ...], kg_most (above 0) if drawers have a limit, and level_tops if wanted')
        if any(len(i) != 2 or min(i) <= 0 for i in o['insides']):
            raise ValueError('an inside size is [wide, deep], above 0')
        _parts(o['parts'])
        ways = {}
        for w in ([way] if way else WAYS):
            ways[w] = []
            for i in o['insides']:
                x = layout(w, o['parts'], tuple(i), o)
                ways[w].append(dict(fits=False, inside_mm=i, why_not=[x['why']]) if 'why' in x else
                               dict(fits=True, inside_mm=i, why_not=[], drawers=x['drawers'], access=x['access'], own_m2=x['wood_m2'], own_kg=x['wood_m2'] * PLY * PC.DENSITY * 1e-3))
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
    return dict(ok=True, ways=ways, not_checked=list(NOT_CHECKED))
