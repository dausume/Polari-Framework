"""
@module shelving.custom.metal_unit

The sample shelf of printed_unit in SHEET METAL, one design for aluminium and steel (Dustin 2026-12-30: small sample shelves of comparable size, "to learn and make datapoints about structural
properties of our core materials"). Same room in a drawer, a full drawer right out stays in, stands printed_unit.STANDS times over. Plain bends on a folding leaf and blind rivets; every blank has only
straight edges and one size of round hole, so steel can be sheared and notched and aluminium milled. No slots in a fold, no weld, no glue.

  DRAWER  one blank: floor, four walls, a lip to pull by; the sides run on behind as a tail and have a RIM turned out at the top, which hangs on a ledge. The rim's end is turned up: the STOP.
  LEDGES  angles riveted to the panels: a long one under the rim, a short one over it in front. The short one holds the tail down, and the stop meets its end when the drawer is right out.
  BODY    three panels with flanges, a base turned down at its edges with a rib under the middle panel, a top turned down in front, and one back, riveted on LAST, when the drawers are in.

  design(given)            -> dict(parts, rivets, sizes). given: exactly the keys of FIRST
  boxes(part, dy)          the bent part as boxes in the unit's frame, corners square; rivet_boxes(r, dy) its head and its blind end
  flat(part, k)            -> dict(outline, holes, bends): the blank, by material_origami.custom.bend_allowance; k (K factor) stated by the caller
  dxf(flat, note)          CUT_OUTER, DRILL, BEND_UP and BEND_DOWN (as seen lying on the bench); stands(d, density), solve_foot(...), demands(d, e_mpa)
  strips(...)              bend and corner test pieces

Frame: x across from the left panel's outer face, y from the front face to the back, z up from the table; the foot reaches to -foot. mm, N, MPa, kg; pure. Nothing has a default. NOT here: springback
and k (a test bend gives both), what a rivet of 3.2 mm bears, dents, burrs (deburr every edge: it is a drawer people reach into).
"""
from material_origami.custom import bend_allowance as BA
from shelving.custom import plywood_unit as W
from shelving.custom import printed_unit as P

#: proposed, nothing made yet. clear: from a ledge's free edge to the drawer; gap: between a drawer and a panel, room for ledges and rivets; reach: how far the rim stands out; leg: of every flange that takes a rivet; hole/head/blind: for a blind rivet
#: of 3.2 mm (hole d, head d, head height, blind end d, blind end length: this plan's room for it, check the rivet bought)
FIRST = dict(columns=2, drawers=2, inside_w=82.4, inside_d=69, inside_h=44, t=1.0, r=1.0, gap=8, clear=2.0, reach=7.5, leg=12, tail=30, stop=6, lip=10, play_up=0.3, air=1.5, end_gap=1, under=6, over=15, base_h=12,
             rivet=(3.3, 6.5, 1.3, 5.0, 4.0), foot=52)
#: foot: what solve_foot finds for 5052 at 2680 kg/m3; steel is heavier and gets its own
STEEL_FOOT = 43
CUTTER = 3.0                  # mm; two parts of one blank stand at least this far apart


def _add(a, b, k=1.0):
    return tuple(x + k * y for x, y in zip(a, b))


def _neg(a):
    return tuple(-x for x in a)


class Sheet:
    """One bent part. Its panels are slabs: O a corner on face 0, U and V along it, N through it; face 0 lies on the bench."""

    def __init__(self, name, kind, t, r, O, U, V, N, size):
        self.name, self.kind, self.t, self.r, self.holes = name, kind, t, r, []
        self.panels = [dict(O=O, U=U, V=V, N=N, rects=[(0.0, float(size[0]), 0.0, float(size[1]))], edge=None)]

    def bend(self, of, edge, at, a, b, leg, up, rects=None):
        """a flange on panel `of`: along its edge 'u+', 'u-', 'v+' or 'v-' lying at `at`, from a to b; leg: outer height; up: to the side of N. rects: its shape as (out, out, along, along)."""
        p, s = self.panels[of], 1.0 if edge[1] == '+' else -1.0
        axis, lat = (p['U'], p['V']) if edge[0] == 'u' else (p['V'], p['U'])
        out = tuple(s * x for x in axis)
        O = _add(p['O'], axis, at)
        new = dict(O=O, U=p['N'], V=lat, N=_neg(out)) if up else dict(O=_add(_add(O, p['N'], self.t), out, -self.t), U=_neg(p['N']), V=lat, N=out)
        new.update(rects=[tuple(float(x) for x in q) for q in (rects or [(0.0, leg, a, b)])], edge=(of, edge, float(at), float(a), float(b), up))
        self.panels.append(new)
        return len(self.panels) - 1


def boxes(part, dy=0.0):
    out = []
    for p in part.panels:
        for a, b, c, d in p['rects']:
            q = [_add(_add(_add(p['O'], p['U'], u), p['V'], v), p['N'], n) for u in (a, b) for v in (c, d) for n in (0.0, part.t)]
            out.append(tuple((min(x[k] for x in q) + (dy if k == 1 else 0.0), max(x[k] for x in q) + (dy if k == 1 else 0.0)) for k in range(3)))
    return out


def rivet_boxes(r, dy=0.0):
    """head and blind end, clear of the sheets it holds"""
    k, (_, hd, hh, bd, bl) = r['axis'], r['size']
    out = []
    for d, lo, hi in ((hd, r['hi'], r['hi'] + hh), (bd, r['lo'] - bl, r['lo'])) if r['head'] > 0 else ((hd, r['lo'] - hh, r['lo']), (bd, r['hi'], r['hi'] + bl)):
        b = [(r['at'][i] - d / 2.0, r['at'][i] + d / 2.0) for i in range(3)]
        b[k] = (lo, hi)
        b[1] = (b[1][0] + dy, b[1][1] + dy)
        out.append(tuple(b))
    return out


def _rivet(parts, names, at, axis, head, size, kind):
    """one rivet through the named parts at a point (the coordinate along its axis is only to find the sheets near it); makes the holes"""
    lo, hi = [], []
    for name in names:
        s, found = next(p for p in parts if p.name == name), []
        for i, p in enumerate(s.panels):
            if abs(p['N'][axis]) < 0.5:
                continue
            d = tuple(at[j] - p['O'][j] for j in range(3))
            u, v, n = (sum(x * y for x, y in zip(d, p[w])) for w in 'UVN')
            room = max((min(u - a, b - u, v - c, e - v) for a, b, c, e in p['rects']), default=-1)
            if room > 0:
                found.append((abs(n - s.t / 2.0), i, u, v, room))
        if not found or min(found)[0] > 3 * s.t + 1:
            raise ValueError('metal_unit: no sheet of %s at rivet %s' % (name, (at,)))
        _, i, u, v, room = min(found)
        p = s.panels[i]
        bent = [u] if p['edge'] else []                        # distance from the bends this panel hangs on or carries
        for q in s.panels:
            if q['edge'] and q['edge'][0] == i:
                bent.append(abs((u if q['edge'][1][0] == 'u' else v) - q['edge'][2]))
        s.holes.append(dict(panel=i, u=u, v=v, d=size[0], edge_mm=room, bend_mm=min(bent, default=1e9) - s.t - s.r))
        c = sorted((p['O'][axis], p['O'][axis] + p['N'][axis] * s.t))
        lo.append(c[0])
        hi.append(c[1])
    return dict(at=at, axis=axis, head=head, size=size, lo=min(lo), hi=max(hi), names=names, kind=kind, stack=sum(1 for _ in names))


def design(given):
    if set(given) != set(FIRST):
        raise ValueError('metal_unit: state exactly %s' % ', '.join(FIRST))
    g = dict(given)
    t, r, gap, leg, nc, nd = g['t'], g['r'], g['gap'], g['leg'], int(g['columns']), int(g['drawers'])
    z_, o_ = t + r, t + r + 0.5                                 # where a bend ends; where the next edge may begin
    X, Y, Z, nX, nY = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0), (0.0, -1.0, 0.0)
    bw, l, h = g['inside_w'] + 2 * t, g['inside_d'] + 2 * t, g['inside_h'] + t
    whole, sd = l + g['tail'], l + g['tail'] + g['end_gap']
    col = bw + 2 * gap + t
    width = nc * col + t
    base, zs = float(g['base_h']), [g['base_h'] + g['under'] + i * (h + g['air']) for i in range(nd)]
    ztop = zs[-1] + h + g['over']                               # the panels' upper edge, under the top
    parts, rivets = [], []

    def sheet(name, kind, O, U, V, N, size):
        parts.append(Sheet(name, kind, t, r, O, U, V, N, size))
        return parts[-1]

    fix = lambda names, at, axis, head, kind='body': rivets.append(_rivet(parts, names, at, axis, head, g['rivet'], kind))
    # ---- body
    names = ['panel left'] + ['panel middle %d' % k for k in range(1, nc)] + ['panel right']
    xs = [k * col for k in range(nc + 1)]                       # left face of each panel
    for k, (n, x) in enumerate(zip(names, xs)):
        s = sheet(n, 'panel', (x + t, 0.0, base) if k == nc else (x, 0.0, base), Y, Z, nX if k == nc else X, (sd, ztop - base))
        for e, at in (('v-', 0.0), ('v+', ztop - base)):
            s.bend(0, e, at, 0.0, sd, leg, True)
    b = sheet('base', 'base', (0.0, -float(g['foot']), base - t), X, Y, Z, (width, g['foot'] + sd))
    b.bend(0, 'u-', 0.0, o_, g['foot'] + sd, base, False)
    b.bend(0, 'u+', width, o_, g['foot'] + sd, base, False)
    b.bend(0, 'v-', 0.0, o_, width - o_, base, False)
    top = sheet('top', 'top', (0.0, -t, ztop), X, Y, Z, (width, sd + t))
    top.bend(0, 'v-', 0.0, 0.0, width, 10.0, False)
    for k in range(1, nc):
        s = sheet('rib %d' % k, 'rib', (xs[k], -g['foot'] + z_ + 1.0, base - 2 * t), X, Y, Z, (leg, g['foot'] + sd - z_ - 1.0))
        s.bend(0, 'u-', 0.0, 0.0, g['foot'] + sd - z_ - 1.0, base - t, False)
    ys = (10.0, sd / 2.0, sd - 15.0)
    for k, x in enumerate(xs):
        c = x + t - leg + 5.0 if k == nc else x + leg - 5.0
        for y in ys:
            fix(['base', names[k]] + (['rib %d' % k] if 0 < k < nc else []), (c, y, base), 2, -1)                      # headed from below, where the tool gets in
            fix(['top', names[k]], (c, y, ztop), 2, 1)
    # ---- ledges: under the rim all along, over it in front
    under, over = [z + h - t - g['play_up'] for z in zs], [z + h + g['play_up'] for z in zs]
    front = g['tail'] - t                                      # the stop at the rim's end meets the end of the short ledge
    for k, x in enumerate(xs):
        for i in range(nd):
            hang = []
            for side, sgn, face in (('right', X, x + t), ('left', nX, x)):
                if (side == 'left' and k == 0) or (side == 'right' and k == nc):
                    continue
                n1, n2 = 'ledge %d, %s, %s' % (i + 1, names[k], side), 'holder %d, %s, %s' % (i + 1, names[k], side)
                s = sheet(n1, 'ledge', (face, 0.0, under[i] - t), sgn, Y, Z, (gap - g['clear'], sd))
                s.bend(0, 'u-', 0.0, 0.0, sd, leg, False)
                s = sheet(n2, 'holder', (face, 0.0, over[i]), sgn, Y, Z, (gap - g['clear'], front))
                s.bend(0, 'u-', 0.0, 0.0, front, leg, True)
                hang.append((n1, n2))
            for y in ys:
                fix([names[k]] + [a for a, _ in hang], (x, y, under[i] - leg + 5.0), 0, 1 if k == nc else -1)
            for y in (6.0, front - 6.0):
                fix([names[k]] + [a for _, a in hang], (x, y, over[i] + leg - 5.0), 0, 1 if k == nc else -1)
    # ---- the back, over the panels' rear edges
    s = sheet('back', 'back', (-t, sd + t, 1.0), X, Z, nY, (width + 2 * t, ztop + t - 1.0))
    for e, at in (('u-', 0.0), ('u+', width + 2 * t)):
        s.bend(0, e, at, 0.0, ztop + t - 1.0, leg, True)
    for z in [z + h / 2.0 for z in zs]:
        fix(['back', 'panel left'], (0.0, sd + t - leg + 5.0, z), 0, -1)
        fix(['back', 'panel right'], (width, sd + t - leg + 5.0, z), 0, 1)
    # ---- drawers
    for k in range(nc):
        for i, z in enumerate(zs):
            x, who = xs[k] + t + gap, 'drawer %d, column %d' % (i + 1, k + 1)
            s = sheet(who, 'drawer', (x, 0.0, z), X, Y, Z, (bw, l))
            f = s.bend(0, 'v-', 0.0, o_, bw - o_, h, True, [(0.0, o_, o_, bw - o_), (o_, h, -t, bw + t)])
            s.bend(f, 'u+', h, -t, bw + t, g['lip'] + t, False)
            for e, at in (('v-', -t), ('v+', bw + t)):            # tabs over the sides
                s.bend(f, e, at, 10.0, h - 14.0, leg + 2.0, True)
            q = s.bend(0, 'v+', l, o_, bw - o_, h, True, [(0.0, o_, o_, bw - o_), (o_, h, t, bw - t)])
            for e, at in (('v-', t), ('v+', bw - t)):             # tabs to the tail, above where the tail's blank ends
                s.bend(q, e, at, g['tail'] + 5.0, h, leg, False)
            for e, at in (('u-', 0.0), ('u+', bw)):
                w = s.bend(0, e, at, o_, l, h, True, [(0.0, h, o_, l), (o_ + 2.0, h, l, whole)])
                m = s.bend(w, 'u+', h, o_, whole, g['reach'] + t, False)
                s.bend(m, 'v+', whole, z_ + 0.5, g['reach'] + t, g['stop'] + t, True)
            for sx, face, hd in ((1, x, -1), (-1, x + bw, 1)):
                rivets.append(_through(s, (face, 2.5 + leg - 7.0, z + (h - 4.0) / 2.0), hd, g['rivet'], who))
                rivets.append(_through(s, (face, l + leg - 5.0 - t, z + (g['tail'] + 5.0 + h) / 2.0), hd, g['rivet'], who))
    return dict(given=g, parts=parts, rivets=rivets, width=width, depth=sd + t, height=ztop + t, box=(bw, whole, h), box_l=l, zs=zs, xs=xs, u=_u(g))


def _through(s, at, head, size, who):
    """a rivet through a drawer's side and the tab beside it: its own sheet twice"""
    lo, hi = [], []
    for i, p in enumerate(s.panels):
        if abs(p['N'][0]) < 0.5:
            continue
        d = tuple(at[j] - p['O'][j] for j in range(3))
        u, v, n = (sum(a * b for a, b in zip(d, p[w])) for w in 'UVN')
        room = max(min(u - a, b - u, v - c, e - v) for a, b, c, e in p['rects'])
        if room > 0 and abs(n) < 3 * s.t:
            s.holes.append(dict(panel=i, u=u, v=v, d=size[0], edge_mm=room, bend_mm=u - s.t - s.r))
            c = sorted((p['O'][0], p['O'][0] + p['N'][0] * s.t))
            lo.append(c[0])
            hi.append(c[1])
    if len(lo) != 2:
        raise ValueError('metal_unit: a drawer rivet goes through %d sheets' % len(lo))
    return dict(at=at, axis=0, head=head, size=size, lo=min(lo), hi=max(hi), names=[s.name], kind=who, stack=2)


def _u(g):
    """the same drawers in printed_unit's words, for loads and tipping: only its room, its front wall, its tail and the foot count there"""
    t = g['t']
    return P.unit(**dict(P.FIRST, **{k: g[k] for k in ('columns', 'drawers', 'inside_w', 'inside_d', 'inside_h', 'tail', 'end_gap', 'play_up', 'foot')}, drawer_wall=t, drawer_floor=t, drawer_front=t,
                         rib_t=0, rib_h=0, rib_play=0, fin_t=0, fin_h=0, foot_lap=80, sole_at=(12, 40, 68)))


# ---- blanks -------------------------------------------------------------------------------------------------------------------------------------------
def flat(part, k):
    t, r = part.t, part.r
    less = 2 * (r + t) - BA.allowance(t, r, 90.0, k)
    line = r + t - BA.allowance(t, r, 90.0, k) / 2.0          # the middle of the bend, back from the outer edge
    at = [((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))]
    rects, bends = [], []
    pt = lambda f, u, v: (f[0][0] + f[1][0] * u + f[2][0] * v, f[0][1] + f[1][1] * u + f[2][1] * v)
    for i, p in enumerate(part.panels):
        if p['edge']:
            of, edge, e, a, b, up = p['edge']
            f, s = at[of], 1.0 if edge[1] == '+' else -1.0
            ax, lat = (f[1], f[2]) if edge[0] == 'u' else (f[2], f[1])
            out = (s * ax[0], s * ax[1])
            o = (f[0][0] + ax[0] * e - out[0] * less, f[0][1] + ax[1] * e - out[1] * less)
            at.append((o, out, lat))
            m = (f[0][0] + ax[0] * e - out[0] * line, f[0][1] + ax[1] * e - out[1] * line)
            bends.append(dict(a=(m[0] + lat[0] * a, m[1] + lat[1] * a), b=(m[0] + lat[0] * b, m[1] + lat[1] * b), up=up, panel=i))
        for q in p['rects']:
            c = [pt(at[i], u, v) for u in q[:2] for v in q[2:]]
            rects.append((min(x for x, _ in c), max(x for x, _ in c), min(y for _, y in c), max(y for _, y in c)))
    cells, loops = W.region(rects)
    x0, y0 = min(a for a, _ in loops[0]), min(b for _, b in loops[0])
    inside = lambda x, y: any(a < x < b and c < y < d for a, b, c, d in cells)
    holes = [dict(at=pt(at[q['panel']], q['u'], q['v']), d=q['d'], why='rivet') for q in part.holes]
    for q in bends:                                            # a bend that ends within the sheet gets a round hole there, or it tears
        for e in (q['a'], q['b']):
            near = next((h for h in holes if h['why'] == 'relief' and abs(h['at'][0] - e[0]) + abs(h['at'][1] - e[1]) < h['d']), None)
            if near:                                           # two bends that end beside one another share one hole
                near['at'] = ((near['at'][0] + e[0]) / 2.0, (near['at'][1] + e[1]) / 2.0)
            elif sum(inside(e[0] + i, e[1] + j) for i in (-0.6, 0.6) for j in (-0.6, 0.6)) >= 3:
                holes.append(dict(at=e, d=part.holes[0]['d'] if part.holes else 2 * (r + t), why='relief'))
    move = lambda q: (q[0] - x0, q[1] - y0)
    return dict(name=part.name, t=t, loops=[[move(q) for q in w] for w in loops], holes=[dict(q, at=move(q['at'])) for q in holes], bends=[dict(q, a=move(q['a']), b=move(q['b'])) for q in bends],
                size_mm=(max(a for a, _ in loops[0]) - x0, max(b for _, b in loops[0]) - y0), area_mm2=sum(W.area(q) for q in loops))


def dxf(f, note):
    out = ['999', 'units: mm; %s; sheet %.2f mm; bends 90 degrees, inside radius as planned; UP is towards you as it lies here. %s' % (f['name'], f['t'], note), '0', 'SECTION', '2', 'ENTITIES']
    for q in f['holes']:
        out += ['0', 'CIRCLE', '8', 'DRILL', '10', '%.4f' % q['at'][0], '20', '%.4f' % q['at'][1], '40', '%.4f' % (q['d'] / 2.0)]
    for q in f['bends']:
        out += ['0', 'LINE', '8', 'BEND_UP' if q['up'] else 'BEND_DOWN', '10', '%.4f' % q['a'][0], '20', '%.4f' % q['a'][1], '11', '%.4f' % q['b'][0], '21', '%.4f' % q['b'][1]]
    for w in f['loops']:
        out += ['0', 'POLYLINE', '8', 'CUT_OUTER', '66', '1', '70', '1']
        for a, b in w:
            out += ['0', 'VERTEX', '8', 'CUT_OUTER', '10', '%.4f' % a, '20', '%.4f' % b]
        out += ['0', 'SEQEND', '8', 'CUT_OUTER']
    return '\n'.join(out + ['0', 'ENDSEC', '0', 'EOF']) + '\n'


def strips(t, r, wide, leg, k):
    """a plain bend for springback and k; and the same legs for the corner test, load hung 50 mm out"""
    s = Sheet('bend test', 'test', t, r, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (leg, wide))
    s.bend(0, 'u-', 0.0, 0.0, wide, leg, True)
    s.holes.append(dict(panel=0, u=50.0, v=wide / 2.0, d=5.0, edge_mm=min(leg - 50.0, wide / 2.0), bend_mm=50.0 - r - t))
    return flat(s, k)


# ---- does it stand, what does it bear ---------------------------------------------------------------------------------------------------------------
def stands(d, density):
    """every drawer full and right out; density kg/m3 of the sheet; rivets not weighed"""
    foot, have, total = d['given']['foot'], 0.0, 0.0
    for p in d['parts']:
        m = flat(p, 0.4)['area_mm2'] * p.t * density * 1e-9          # k moves a blank's area by a few thousandths
        bx = boxes(p)
        v = [(q[0][1] - q[0][0]) * (q[1][1] - q[1][0]) * (q[2][1] - q[2][0]) for q in bx]
        y = sum(w * (q[1][0] + q[1][1]) / 2.0 for w, q in zip(v, bx)) / sum(v)
        have += m * (y + foot - (d['box_l'] if p.kind == 'drawer' else 0.0))
        total += m
    need = d['given']['columns'] * d['given']['drawers'] * P.tipping(d['u'], 1)['need_kg_mm']
    return dict(margin=have / need, kg=total)


def solve_foot(given, want, density, longest_mm):
    foot = 5
    while foot <= longest_mm:
        if stands(design(dict(given, foot=foot)), density)['margin'] >= want:
            return foot
        foot += 1
    return None


def demands(d, e_mpa):
    """one full drawer, right out (printed_unit.loads); stresses in MPa to be held against the yield point of the sheet, sags in mm. Strips and cantilevers without their neighbours' help: high."""
    g, load, t = d['given'], P.loads(d['u']), d['given']['t']
    a, dd = g['inside_w'], g['inside_d']
    q = load['contents_n'] / (a * dd)
    arm = g['tail'] - t                                         # from the ledge's front end to the stop end of the rim
    rear = load['moment_nmm'] / arm
    front = rear + load['contents_n'] + load['drawer_n']
    lever = g['gap'] - g['clear'] - t - g['r']                        # from the end of the bend to the ledge's free edge, where the load sits at worst
    ledge = 6 * front / 2.0 * lever / (lever + t) / t ** 2     # it spreads at 45 degrees, to one side only at the very front
    n_all = g['columns'] * g['drawers']
    # the foot: everything on its front edge, carried by the base's turned-down edges and rib alone
    on = n_all * load['contents_n'] + 9.80665 * 3.0
    legs, hh = 2 + (g['columns'] - 1), g['base_h']
    foot = 6 * on * g['foot'] / (legs * t * hh ** 2)
    return dict(floor_mpa=6 * q * a ** 2 / 8.0 / t ** 2, floor_sag_mm=5 * q * a ** 4 / (384 * e_mpa * t ** 3 / 12.0), ledge_mpa=ledge, front_n=front, rear_n=rear, rivet_n=front / 2.0, foot_mpa=foot)
