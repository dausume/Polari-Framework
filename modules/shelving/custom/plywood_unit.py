"""
@module shelving.custom.plywood_unit

The shelf of printed_unit in PLYWOOD, every piece cut on our laser and nothing else (Dustin 2026-12-30: "prioritize using laser cutting as much as possible"; every step must be one a machine can
do). Same requirements as the printed one: same room in a drawer, a full drawer right out stays in, the unit stands printed_unit.STANDS times over.

  BODY    sheets of `body_t`, glued flat in layers: a side is a plain layer and a grooved one, a middle side has a grooved layer on each face, base and top are two layers. The grooved layer is
          just strips with gaps between them, so nothing is milled. The plain layers have tabs that go into slots of base and top. (Layers: econ 2026-12-30.)
  DRAWER  sheets of `drawer_t`, finger joints (material_origami joint-finger), a runner glued on each side; it covers the joint of floor and side.
  BACK    one a column, dropped through a slot in the top into a slot in the base: no glue, no screw. It stands `proud` of the top to be held by. Drawers go in from behind, before it.
  JIG     cut from the same sheets: a tray for the layers of a side, and a comb that fills the grooves and so places the strips. No hole in the product. Turned over, the comb makes the other side.

  design(given)               -> dict(pieces, u, sizes...). given: FIRST's keys, all stated; thicknesses are what the sheet MEASURES, not its name
  region(adds, cuts)          -> (cells, loops): a flat piece from rectangles; outer loop anticlockwise, holes clockwise
  boxes(piece, dy, dz)        the piece as boxes in the unit's frame; clashes(a, b) the volume two sets share
  stands(d, kg_m3_body, kg_m3_drawer) every full drawer right out; solve_foot(given, want, densities, longest_mm) the shortest foot
  cut_list(pieces)            alike pieces counted; nest(cuts, bed_mm, edge_mm, gap_mm) sheets, never turned against the grain; dxf(sheet, kerf_mm)
  jig(d), strips(d, ...)      the gluing jig; test pieces of the corner joint

Frame: x across from the left, y from the front face (0) to the back, z up from the table. mm, kg; pure. Nothing has a default. NOT here: how fast our laser cuts, its kerf (measure it), what a glued
finger joint bears (test it), wear of wood on wood, swelling with damp (play is all there is against it).
"""
import bisect

from shelving.custom import printed_unit as P

#: proposed, nothing cut yet. play_side/play_up: wood on wood, waxed; fit: air each side between a tab and its slot; finger: about how wide a finger is; notch: (wide, deep) in a front's upper edge to pull by
FIRST = dict(columns=2, drawers=2, inside_w=82.4, inside_d=69, inside_h=44, body_t=6.0, drawer_t=3.0, play_side=0.5, play_up=0.3, tail=30, mouth=6, step=5, runner_h=17, bearing=12, land=16, end_gap=1,
             back_play=0.4, back_over=5, rim=10, proud=10, tab=22, fit=0.1, finger=9, notch=(30, 12), foot=50)


def region(adds, cuts=()):
    xs = sorted({v for r in list(adds) + list(cuts) for v in r[:2]})
    ys = sorted({v for r in list(adds) + list(cuts) for v in r[2:]})
    xs, ys = ([v for i, v in enumerate(q) if i == 0 or v - q[i - 1] > 1e-6] for q in (xs, ys))
    mx, my = ([(a + b) / 2.0 for a, b in zip(q, q[1:])] for q in (xs, ys))      # the middles of the grid's cells, rising: each rectangle marks its own cells only
    grid = [bytearray(len(my)) for _ in mx]
    for rs, v in ((adds, 1), (cuts, 0)):
        for a, b, c, d in rs:
            j0, j1 = bisect.bisect_right(my, c), bisect.bisect_left(my, d)
            if j1 > j0:
                for i in range(bisect.bisect_right(mx, a), bisect.bisect_left(mx, b)):
                    grid[i][j0:j1] = bytes([v]) * (j1 - j0)
    full = {(i, j) for i, row in enumerate(grid) for j, v in enumerate(row) if v}
    cells = []
    for j in range(len(ys) - 1):                              # runs along x as one rectangle
        i = 0
        while i < len(xs) - 1:
            k = i
            while (k, j) in full:
                k += 1
            if k > i:
                cells.append((xs[i], xs[k], ys[j], ys[j + 1]))
            i = max(k, i + 1)
    edges = set()
    for i, j in full:
        p = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        for a, b in zip(p, p[1:] + p[:1]):
            edges.remove((b, a)) if (b, a) in edges else edges.add((a, b))
    after = dict(edges)
    if len(after) != len(edges):
        raise ValueError('region: two parts of a piece meet in a point only')
    loops = []
    while after:
        a = next(iter(after))
        loop = [a]
        while after[loop[-1]] != a:
            loop.append(after[loop[-1]])
        for v in loop:
            del after[v]
        n = len(loop)
        loops.append([(xs[v[0]], ys[v[1]]) for k, v in enumerate(loop) if not (loop[k - 1][0] == v[0] == loop[(k + 1) % n][0] or loop[k - 1][1] == v[1] == loop[(k + 1) % n][1])])
    return cells, sorted(loops, key=lambda q: -area(q))


def area(loop):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1])) / 2.0


def _piece(name, kind, sheet, t, plane, at, grain, adds, cuts=()):
    """grain: the axis of the unit its outer grain runs along; one of the two in `plane`."""
    cells, loops = region(adds, cuts)
    if sum(area(q) > 0 for q in loops) != 1:
        raise ValueError('plywood_unit: %s falls into %d pieces' % (name, sum(area(q) > 0 for q in loops)))
    return dict(name=name, kind=kind, sheet=sheet, t=t, plane=plane, at=at, grain=grain, cells=cells, loops=loops, area_mm2=sum(area(q) for q in loops))


def boxes(p, dy=0.0, dz=0.0):
    out = []
    for a, b, c, d in p['cells']:
        q = dict(zip(p['plane'], ((a, b), (c, d))))
        q[next(k for k in 'xyz' if k not in p['plane'])] = (p['at'], p['at'] + p['t'])
        out.append((q['x'], tuple(v + dy for v in q['y']), tuple(v + dz for v in q['z'])))
    return out


def clashes(a, b):
    """volume shared by two lists of boxes, mm3; less than a hundredth of a millimetre deep is touching"""
    total = 0.0
    for p in a:
        for q in b:
            s = [min(p[k][1], q[k][1]) - max(p[k][0], q[k][0]) for k in range(3)]
            if min(s) > 0.01:
                total += s[0] * s[1] * s[2]
    return total


def _fingers(lo, hi, about):
    """an odd number of equal lengths, at least 3 -> (those of the piece that has both ends, the others)"""
    n = max(3, int(round((hi - lo) / about)))
    n += 1 - n % 2
    s = [(lo + (hi - lo) * i / n, lo + (hi - lo) * (i + 1) / n) for i in range(n)]
    return s[::2], s[1::2]


def _u(g):
    """the same shelf in printed_unit's words, for its loads and its tipping"""
    t, b = g['drawer_t'], g['body_t']
    return P.unit(**dict(P.FIRST, **{k: g[k] for k in ('columns', 'drawers', 'inside_w', 'inside_d', 'inside_h', 'play_side', 'play_up', 'tail', 'mouth', 'step', 'bearing', 'end_gap', 'back_play', 'foot')},
                         drawer_wall=t, drawer_floor=t, drawer_front=t, flange_out=t, flange_t=g['runner_h'], land_t=g['land'], side_t=2 * b, top_t=2 * b, sole_t=2 * b, back_t=b, back_rim=g['rim'],
                         rib_t=0, rib_h=0, rib_play=0, fin_t=0, fin_h=0))


def design(given):
    if set(given) != set(FIRST):
        raise ValueError('plywood_unit: state exactly %s' % ', '.join(FIRST))
    g = dict(given)
    t, T, ps, fit = g['drawer_t'], g['body_t'], g['play_side'], g['fit']
    if min(t, T) <= 0 or t - 2 * ps < 1 or t + ps > T:
        raise ValueError('plywood_unit: a runner of %g mm must hold by 1 mm with all play on one side, and fit a groove %g deep' % (t, T))
    u = _u(g)
    s = P.sizes(u)
    bw, l, h, whole, pitch, nc, nd = s['box_w'], s['box_l'], s['box_h'], s['drawer_l'], s['pitch'], int(g['columns']), int(g['drawers'])
    sd, side_h, col = whole + g['end_gap'], s['side_h'], bw + 2 * ps + 3 * T
    if not 0 < g['back_over'] < 1.5 * T:
        raise ValueError('plywood_unit: two backs would meet behind a middle side')
    W, D = 4 * T + 3 * T * (nc - 1) + nc * (bw + 2 * ps), sd + T + g['back_play'] + g['rim']
    z1, z2 = 2 * T, 2 * T + side_h                             # under and over the sides
    x0 = [2 * T + ps + k * col for k in range(nc)]             # the left of each column's drawers
    lows = [z1 + g['land'] + i * pitch for i in range(nd)]
    plain, tall = g['runner_h'] + 2 * g['play_up'], g['runner_h'] + g['step'] + 2 * g['play_up']
    out = []

    # ---- sides: the plain layers with their tabs, the strips between the grooves
    tabs = [(sd * q - g['tab'] / 2.0, sd * q + g['tab'] / 2.0) for q in (0.25, 0.75)]
    plains = [0.0] + [2 * T + k * col - 2 * T for k in range(1, nc)] + [W - T]
    strips_ = [('land', [(0.0, sd, z1, lows[0])])]
    for i, z in enumerate(lows):
        end = lows[i + 1] if i + 1 < nd else z2
        strips_.append(('strip over groove %d' % (i + 1), [(0.0, sd, z + tall, end), (0.0, float(g['mouth']), z + plain, end)]))
    for k, x in enumerate(plains):
        who = 'side left' if k == 0 else 'side right' if k == nc else 'middle %d' % k
        out.append(_piece('%s, plain layer' % who, 'side', 'body', T, 'yz', x, 'z', [(0.0, sd, z1, z2)] + [(a, b, z1 - T, z1) for a, b in tabs] + [(a, b, z2, z2 + T) for a, b in tabs]))
        for face, at in ([('right', x + T)] if k < nc else []) + ([('left', x - T)] if k else []):
            out += [_piece('%s, %s, %s face' % (who, n, face), 'side', 'body', T, 'yz', at, 'y', r) for n, r in strips_]
    # ---- base and top, two layers each; slots for the tabs and the backs
    tab_slots = [(x - fit if x else -1.0, x + T + (fit if x < W - T - 1e-6 else 1.0), a - fit, b + fit) for x in plains for a, b in tabs]
    backs = [(x - ps - g['back_over'], x + bw + ps + g['back_over']) for x in x0]
    back_slots = [(a - fit, b + fit, sd, sd + T + g['back_play']) for a, b in backs]
    flat = lambda name, z, front, cuts, grain: out.append(_piece(name, 'flat', 'body', T, 'xy', z, grain, [(0.0, W, front, D)], cuts))
    flat('base, lower layer', 0.0, -float(g['foot']), [], 'y')
    flat('base, upper layer', T, -float(g['foot']), tab_slots + back_slots, 'y')
    flat('top, lower layer', z2, 0.0, tab_slots + back_slots, 'x')
    flat('top, upper layer', z2 + T, 0.0, back_slots, 'x')
    for k, (a, b) in enumerate(backs):
        out.append(_piece('back, column %d' % (k + 1), 'back', 'body', T, 'xz', sd + g['back_play'] / 2.0, 'z', [(a, b, T, z2 + 2 * T + g['proud'])]))
    # ---- drawers. The sides have every corner; floor, front and rear wall go together first, then both sides are pressed on from left and right
    for k, x in enumerate(x0):
        for i, low in enumerate(lows):
            z, X, who = low + g['play_up'], x + bw, 'drawer %d, column %d' % (i + 1, k + 1)
            fs, ff = _fingers(t, l - t, g['finger'])             # floor and side, along y: the side's, the floor's
            wf, fw = _fingers(x + t, X - t, g['finger'])         # floor and front or rear wall, along x: the wall's, the floor's
            sf, fr = _fingers(z + t, z + h, g['finger'])         # side and front, up z: the side's, the front's
            _, rr = _fingers(z + t, z + h, (h - t) / 5.0)        # the rear wall's two tabs through the side
            put = lambda name, *a: out.append(_piece('%s, %s' % (who, name), 'drawer', 'drawer', t, *a))
            put('floor', 'xy', z, 'x', [(x + t, X - t, t, l - t)] + [r for a, b in ff for r in ((x, x + t, a, b), (X - t, X, a, b))] + [r for a, b in fw for r in ((a, b, 0.0, t), (a, b, l - t, l))])
            wall = lambda up: [(x + t, X - t, z + t, z + h)] + [(a, b, z, z + t) for a, b in wf] + [r for a, b in up for r in ((x, x + t, a, b), (X - t, X, a, b))]
            nw, nh = g['notch']
            put('front', 'xz', 0.0, 'x', wall(fr), [((x + X - nw) / 2.0, (x + X + nw) / 2.0, z + h - nh, z + h + 1)] if nw and nh else [])
            put('rear wall', 'xz', l - t, 'x', wall(rr))
            holes = [(a, b, z - 1, z + t) for a, b in ff] + [(-1.0, t, a, b) for a, b in fr] + [(l - t, l, a, b) for a, b in rr]
            for name, at in (('side left', x), ('side right', X - t)):
                put(name, 'yz', at, 'y', [(0.0, whole, z, z + h)], holes)
            for name, at in (('runner left', x - t), ('runner right', X)):
                put(name, 'yz', at, 'y', [(0.0, whole, z, z + g['runner_h']), (l + g['mouth'], whole, z + g['runner_h'], z + g['runner_h'] + g['step'])])
    return dict(given=g, u=u, pieces=out, width=W, depth=D, height=z2 + 2 * T, box_l=l, side_d=sd, side_h=side_h, z1=z1, lows=lows, plain=plain, tall=tall, tabs=tabs, box=(bw, whole, h))


def kg(p, density):
    return p['area_mm2'] * p['t'] * density[p['sheet']] * 1e-9


def stands(d, density, out=None):
    """density {'body': kg/m3, 'drawer': kg/m3}. Every drawer full and right out, contents heaped as badly as can be (printed_unit.tipping); glue not weighed."""
    foot, need, have, total = d['given']['foot'], 0.0, 0.0, 0.0
    for p in d['pieces']:
        m, bx = kg(p, density), boxes(p)
        v = [(q[0][1] - q[0][0]) * (q[1][1] - q[1][0]) * (q[2][1] - q[2][0]) for q in bx]
        y = sum(w * (q[1][0] + q[1][1]) / 2.0 for w, q in zip(v, bx)) / sum(v)
        have += m * (y - (d['box_l'] if p['kind'] == 'drawer' else 0.0) + foot)
        total += m
    need = d['given']['columns'] * d['given']['drawers'] * P.tipping(d['u'], 1)['need_kg_mm']
    return dict(margin=have / need, kg=total, need_kg_mm=need, have_kg_mm=have)


def solve_foot(given, want, density, longest_mm):
    """the shortest whole foot with which it stands `want` times over, or None; longest_mm: the base from front to back, what the laser takes"""
    foot = 1
    while True:
        d = design(dict(given, foot=foot))
        if d['depth'] + foot > longest_mm:
            return None
        if stands(d, density)['margin'] >= want:
            return foot
        foot += 1


# ---- cutting ------------------------------------------------------------------------------------------------------------------------------------------
def flat(p):
    """its loops with the outer grain along the sheet's x, from 0, 0 (a piece may lie face down: cut square through, that is the same piece)"""
    turn = p['grain'] != p['plane'][0]
    loops = [[(b, a) for a, b in reversed(q)] if turn else list(q) for q in p['loops']]
    x, y = min(a for q in loops for a, _ in q), min(b for q in loops for _, b in q)
    return [[(round(a - x, 6), round(b - y, 6)) for a, b in q] for q in loops]


def _shape(loops):
    """the same for a piece and for the piece turned over or half round"""
    w, h = max(a for a, _ in loops[0]), max(b for _, b in loops[0])
    ways = [lambda a, b: (a, b), lambda a, b: (w - a, b), lambda a, b: (a, h - b), lambda a, b: (w - a, h - b)]
    return min(tuple(sorted(tuple(sorted((round(f(a, b)[0], 3) + 0.0, round(f(a, b)[1], 3) + 0.0) for a, b in q)) for q in loops)) for f in ways)


def cut_list(pieces):
    """-> [dict(name of the first, names, sheet, t, loops, size_mm, count)], largest first"""
    seen = {}
    for p in pieces:
        loops = flat(p)
        c = seen.setdefault((p['sheet'], _shape(loops)), dict(name=p['name'], names=[], sheet=p['sheet'], t=p['t'], loops=loops, size_mm=(max(a for a, _ in loops[0]), max(b for _, b in loops[0])), count=0))
        c['names'].append(p['name'])
        c['count'] += 1
    return sorted(seen.values(), key=lambda c: (c['sheet'], -c['size_mm'][1], -c['size_mm'][0]))


def nest(cuts, bed_mm, edge_mm, gap_mm):
    """Rows on as many sheets as it takes; one thickness a sheet; nothing is turned, so the grain stays right. Simple, not the least waste.
    -> [dict(sheet, t, items [dict(name, x, y, loops, size_mm)], used: the share of the bed)]"""
    out = []
    for kind in sorted({c['sheet'] for c in cuts}):
        rows = []                                              # [sheet index, y, height, next x]
        sheets = []
        for c in [c for c in cuts if c['sheet'] == kind]:
            w, h = c['size_mm']
            if w > bed_mm[0] - 2 * edge_mm or h > bed_mm[1] - 2 * edge_mm:
                raise ValueError('nest: %s, %.0f x %.0f mm, does not go on the bed' % (c['name'], w, h))
            for name in c['names']:
                row = next((r for r in rows if h <= r[2] + 1e-9 and r[3] + w <= bed_mm[0] - edge_mm + 1e-9), None)
                if row is None:
                    for i, s in enumerate(sheets):
                        if s['top'] + h <= bed_mm[1] - edge_mm + 1e-9:
                            break
                    else:
                        i, s = len(sheets), dict(sheet=kind, t=c['t'], items=[], top=float(edge_mm))
                        sheets.append(s)
                    row = [i, s['top'], h, float(edge_mm)]
                    rows.append(row)
                    s['top'] += h + gap_mm
                sheets[row[0]]['items'].append(dict(name=name, x=row[3], y=row[1], loops=c['loops'], size_mm=(w, h)))
                row[3] += w + gap_mm
        out += [dict(sheet=s['sheet'], t=s['t'], items=s['items'], used=sum(area(q) for i in s['items'] for q in i['loops']) / (bed_mm[0] * bed_mm[1])) for s in sheets]
    return out


def widened(loop, by):
    """the loop moved outwards from the material by `by`; a hole gets smaller. Right angles only."""
    n, out = len(loop), []
    for i, (x, y) in enumerate(loop):
        for (ax, ay), (bx, by_) in ((loop[i - 1], loop[i]), (loop[i], loop[(i + 1) % n])):
            x, y = x + by * ((by_ > ay) - (by_ < ay)), y - by * ((bx > ax) - (bx < ax))
        out.append((x, y))
    return out


def dxf(sheet, kerf_mm):
    """DXF R12, 1 unit = 1 mm. Layers in the order to cut: MARK (names, not cut), CUT_INNER, CUT_OUTER. kerf_mm: the line is moved out by half of it; 0 = the true outline, and the laser's own
    program must allow for the kerf."""
    out = ['999', 'units: mm; sheet as measured %.2f mm; outer grain along x; kerf allowed for: %.3f mm' % (sheet['t'], kerf_mm), '0', 'SECTION', '2', 'ENTITIES']
    for i in sheet['items']:
        out += ['0', 'TEXT', '8', 'MARK', '10', '%.3f' % (i['x'] + 3), '20', '%.3f' % (i['y'] + 3), '40', '3.0', '1', i['name']]
    for layer in ('CUT_INNER', 'CUT_OUTER'):
        for i in sheet['items']:
            for q in i['loops']:
                if (area(q) > 0) == (layer == 'CUT_OUTER'):
                    out += ['0', 'POLYLINE', '8', layer, '66', '1', '70', '1']
                    for x, y in widened(q, kerf_mm / 2.0):
                        out += ['0', 'VERTEX', '8', layer, '10', '%.4f' % (x + i['x']), '20', '%.4f' % (y + i['y'])]
                    out += ['0', 'SEQEND', '8', layer]
    return '\n'.join(out + ['0', 'ENDSEC', '0', 'EOF']) + '\n'


# ---- jig and test pieces ----------------------------------------------------------------------------------------------------------------------------
def jig(d, wide):
    """The tray (a floor, then three levels as thick as the layers: strips, plain layer, strips), two combs, two press plates. wide: of its rim, mm; more than the tabs are long.
    In the frame of the left side's grooved layers, levels along x from 0."""
    g, T, f, sd = d['given'], d['given']['body_t'], d['given']['fit'], d['side_d']
    if wide <= T + f:
        raise ValueError('jig: the tabs would cut its rim through')
    a, b = d['z1'], d['z1'] + d['side_h']
    rim, room = (-float(wide), sd + wide, a - wide, b + wide), (0.0, sd + wide + 1, a - f, b + f)
    notches = [r for p, q in d['tabs'] for r in ((p - f, q + f, a - T - f, a), (p - f, q + f, b, b + T + f))]
    out = [_piece('jig, floor', 'jig', 'body', T, 'yz', -T, 'y', [rim])]
    out += [_piece('jig, level %d' % (i + 1), 'jig', 'body', T, 'yz', i * T, 'y', [rim], [room] + (notches if i == 1 else [])) for i in range(3)]
    teeth = []
    for z in d['lows']:
        teeth += [(0.0, sd + f + 1, z + f, z + d['plain'] - f), (g['mouth'] + f, sd + f + 1, z + f, z + d['tall'] - f)]
    out += [_piece('jig, comb %d' % (i + 1), 'jig', 'body', T, 'yz', 2 * i * T, 'y', teeth + [(sd + f, sd + wide, a, b)]) for i in range(2)]
    return out + [_piece('jig, press plate %d' % (i + 1), 'jig', 'body', T, 'yz', (3 + i) * T, 'y', [(f, sd - f, a + f, b - f)]) for i in range(2)]


def strips(d, wide, leg, hang_at, hole):
    """Two pieces that make one corner like that of floor and side, `wide` along the joint, each `leg` long outside. Glue them, hold the upright one, hang the weight through the hole, hang_at from the
    corner: it opens the joint."""
    t = d['given']['drawer_t']
    mine, other = _fingers(0.0, float(wide), d['given']['finger'])
    m = wide / 2.0
    return [_piece('corner test, lying', 'test', 'drawer', t, 'xy', 0.0, 'x', [(t, float(leg), 0.0, float(wide))] + [(0.0, t, a, b) for a, b in other], [(hang_at - hole / 2.0, hang_at + hole / 2.0, m - hole / 2.0, m + hole / 2.0)]),
            _piece('corner test, upright', 'test', 'drawer', t, 'yz', 0.0, 'y', [(0.0, float(wide), t, float(leg))] + [(a, b, 0.0, t) for a, b in mine])]
