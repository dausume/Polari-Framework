"""
@module shelving.custom.plate_store

LARGE FLAT PARTS (plates, panels) kept three ways, each drawer sized to its purpose, and what each way costs in room and wood and gives in access (Dustin 2026-12-31: "each individual kind of shelf being tailored to purposes";
"engineered for easy assembly and organization access by both robotic and human arms"). maker_kits kit_storage chooses the storage of a whole parts list and lies its flat parts in piles; this is the calculator for the other ways.

  piled     on each other, the largest below; what lies above a plate must be moved first
  lying     each on the floor by itself, a finger's gap beside it
  on edge   each in a slot, standing on its long edge, the same gap beside it; taken by its upper edge

  layout(way, parts, inside, order) -> dict(drawers [dict(high_mm, kg, heaviest, puts [dict(part, at_mm, size_mm)])], access) or dict(why)
  store(way, order)                 the best cabinet over the inside sizes: plywood_cabinet.build has the last word. dict(fits, inside_mm, outer_mm, litres, empty_kg, drawers, access, tried) or dict(fits False, why_not)
  order   dict(parts [dict(name, size_mm, g, count)], gap_mm, jaw_mm (how far the gripper opens), wides, deeps, columns, pile_mm (highest pile), by 'litres' | 'empty_kg', load_factor, tip_margin, open_rule)
  access  dict(moved_mean, moved_most: how many other parts are lifted away to get one, a full drawer, over every part; jaw: how many parts the gripper spans from above; jaw_no: the names it does not)

A part is its outer box: a hole or a bulge is not seen. A gripper takes a lying plate across its narrower way, one on edge across its thickness.
NOT here: the slots' own pieces and weight, a plate that bows or leans in its slot, scratches, the arm's reach. mm, kg, g as named; pure; nothing has a default.
"""
from shelving.custom import plywood_cabinet as PC

WAYS = ('piled', 'lying', 'on edge')
OVER, LEAST, SLOT = 2.0, 20.0, 3.0      # air over the parts; lowest drawer that still takes a runner; what a plate on edge stands on
KEYS = {'parts', 'gap_mm', 'jaw_mm', 'wides', 'deeps', 'columns', 'pile_mm', 'by', 'load_factor', 'tip_margin', 'open_rule'}


def _pack(items, wide, deep):
    """items [(w, d, item)] onto as few floors as this simple laying takes -> [[(x, y, w, d, item)]] or None"""
    floors = []
    for w, d, it in sorted(items, key=lambda i: -i[0] * i[1]):
        best = None
        for n, f in enumerate(floors + [dict(free=[(0.0, 0.0, wide, deep)], put=[])]):
            for a, b in ((w, d), (d, w)):
                at = PC._place(f['free'], a, b)
                if at and (best is None or (n, at[:2]) < best[0]):
                    best = ((n, at[:2]), n, at[2], a, b)
            if best:
                break
        if best is None:
            return None
        _, n, i, a, b = best
        if n == len(floors):
            floors.append(dict(free=[(0.0, 0.0, wide, deep)], put=[]))
        (x, y), floors[n]['free'] = PC._take(floors[n]['free'], i, a, b)
        floors[n]['put'].append((x, y, a, b, it))
    return [f['put'] for f in floors]


def _drawer(puts, high):
    """puts [(x, y, w, d, [parts from below up])]"""
    each = [p for q in puts for p in q[4]]
    top = max(puts, key=lambda q: sum(p['g'] for p in q[4]))
    kg = sum(p['g'] for p in top[4]) * 1e-3
    return dict(high_mm=max(high, LEAST), kg=sum(p['g'] for p in each) * 1e-3, heaviest=dict(kg=kg, size_mm=(top[2], top[3])),
                puts=[dict(part=p['name'], at_mm=q[:2], size_mm=q[2:4], under=len(q[4]) - 1 - i) for q in puts for i, p in enumerate(q[4])])


def layout(way, parts, inside, o):
    if way not in WAYS:
        raise ValueError('plate_store: way is one of %s' % ', '.join(WAYS))
    wide, deep = inside
    one = [dict(name=p['name'], g=p['g'], s=sorted((float(v) for v in p['size_mm']), reverse=True)) for p in parts for _ in range(p['count'])]
    gap, out = o['gap_mm'], []
    # a gap to one side of each and one more along the wall: every plate has a gap on both sides
    if way == 'piled':
        piles = []
        for p in sorted(one, key=lambda p: -p['s'][0] * p['s'][1]):
            u = next((u for u in piles if u[0]['s'][0] >= p['s'][0] and u[0]['s'][1] >= p['s'][1] and sum(q['s'][2] for q in u) + p['s'][2] <= o['pile_mm']), None)
            u.append(p) if u else piles.append([p])
        groups = [[(u[0]['s'][0], u[0]['s'][1] + gap, u) for u in piles]]
        high = lambda puts: OVER + max(sum(p['s'][2] for p in q[4]) for q in puts)
    elif way == 'lying':
        groups = [[(p['s'][0], p['s'][1] + gap, [p]) for p in one]]
        high = lambda puts: OVER + max(q[4][0]['s'][2] for q in puts)
    else:
        # plates of like height share a drawer: every way to cut the row, sorted by height, into up to three
        row = sorted(one, key=lambda p: -p['s'][1])
        n = len(row)
        cuts = [()] + [(i,) for i in range(1, n)] + [(i, j) for i in range(1, n) for j in range(i + 1, n)]
        groups = None
        high = lambda puts: SLOT + OVER + max(q[4][0]['s'][1] for q in puts)
        best = None
        for c in cuts:
            if any(row[i]['s'][1] == row[i - 1]['s'][1] for i in c):
                continue
            got = []
            for a, b in zip((0,) + c, c + (n,)):
                f = _pack([(p['s'][0], p['s'][2] + gap, [p]) for p in row[a:b]], wide - gap, deep - gap)
                if f is None:
                    return dict(why='a plate is longer than %g x %g mm' % (wide, deep))
                got += f
            h = sum(max(high(f), LEAST) + 8.0 for f in got)       # 8: about what floor and air add to a drawer
            if best is None or h < best[0]:
                best = (h, got)
        out = best[1]
    if groups:
        for g in groups:
            f = _pack(g, wide - gap, deep - gap)
            if f is None:
                return dict(why='a plate is larger than %g x %g mm' % (wide, deep))
            out += f
    drawers = [_drawer(puts, high(puts)) for puts in out]
    over = [p['under'] for d in drawers for p in d['puts']]
    span = lambda p: p['s'][2] if way == 'on edge' else p['s'][1]
    no = sorted({p['name'] for p in one if span(p) > o['jaw_mm']})
    return dict(drawers=drawers, access=dict(moved_mean=sum(over) / len(over), moved_most=max(over), jaw=sum(span(p) <= o['jaw_mm'] for p in one), of=len(one), jaw_no=no))


def store(way, o):
    if set(o) != KEYS or o['by'] not in ('litres', 'empty_kg') or not o['parts']:
        raise ValueError('plate_store: an order states exactly %s; by is litres or empty_kg' % ', '.join(sorted(KEYS)))
    best, tried, why = None, 0, ''
    seen = []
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
        tried += 1
        a = PC.build(dict(inside_mm=(wide, deep), columns=[[dict(high_mm=d['high_mm'], kg=d['kg'], heaviest=d['heaviest']) for d in c] for c in cols], load_factor=o['load_factor'], tip_margin=o['tip_margin'], open_rule=o['open_rule'],
                          form='kit'), PC.KNOBS)
        if not a['fits']:
            why = a['why_not'][0]
            continue
        W, D, H = a['outer_mm']
        r = dict(fits=True, way=way, inside_mm=(wide, deep), columns=nc, outer_mm=(W, D, H), litres=W * D * H * 1e-6, empty_kg=a['empty_kg'], foot_mm=a['foot_mm'], drawers=cols, access=x['access'], floors=a['floors'])
        if best is None or r[o['by']] < best[o['by']]:
            best = r
    return dict(best, tried=tried) if best else dict(fits=False, way=way, why_not=why, tried=tried)
