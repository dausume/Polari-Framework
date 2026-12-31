"""
@module shelving.custom.plywood_cabinet

A plywood cabinet built to an ORDER: columns of drawers, each with its own height and its own load, for a parameter search to call (Dustin 2026-12-31: "building out different variants that can be used
for parameter searching to optimize for shelving needed for specific builds and parts"). The construction is plywood_unit's: glued laser-cut layers, finger-jointed drawers, backs that drop in. Everything
is cut on our own laser, out of sheets it can cut in one pass; what must be thicker is glued from two (Dustin: "constrained to specifically using parts and materials we know can be processed by open
source tools").

  build(order, knobs)  -> the common answer: dict(fits, why_not [words], outer_mm, foot_mm, tail_mm, floors [dict(column, drawer, floor_mm, layers, reason, ...)], blanks, sheets, sheet_m2 {thickness: m2},
                          empty_kg, margins, not_checked [words], design)
  order   dict(inside_mm (wide, deep), columns [[drawer, ...] from the bottom up], load_factor, tip_margin, open_rule, form); a drawer: dict(high_mm, kg, heaviest dict(kg, size_mm (a, b)) or None)
          open_rule 'one' (any one drawer right out, the others shut and EMPTY) or 'all' (all full and right out); form 'kit' (its own foot) or 'bench' (held down by what it is built into: no foot)
  knobs   KNOBS, all stated; laser(name) reads the bed from maker_projects.custom.open_tools
  design(order, knobs, picks)   the pieces for floors, runners, tail and foot already chosen

HOW IT CHOOSES. For each drawer the thinnest floor, then walls and runners of 3 or 6; for the cabinet the shortest tail and the shortest foot, so that no stress goes over the strength that is left after
years under load (STRENGTH), the load taken `load_factor` times, and no floor sags into the drawer below. When nothing in stock will do, it says so and why.

mm, N, MPa, kg; pure.
"""
import math

from shelving.custom import plywood_unit as W

G = 9.80665
SOURCE = 'Handbook of Finnish Plywood, Finnish Forest Industries Federation, tables 3-1, 3-2, 3-7, 4-1 and 4-2 (figures cited; the book is not ours to copy)'
#: birch plywood, characteristic, by number of plies: bending and stiffness along and across the outer grain, pressing on the sheet's edge (the weaker way), shear between plies (the weaker way held).
#: thinnest in the book: 3.6 mm of 3 plies. OUR 3 mm sheet is taken to have its figures: an assumption, the strips and corners of case_studies are there to test it
PLIES = {3: dict(bend=(65.9, 10.6), e=(16471.0, 1029.0), press=20.2, between=2.77), 5: dict(bend=(50.9, 29.0), e=(12737.0, 4763.0), press=22.8, between=1.78)}
#: more than ten years, indoors: what is left of the strength, the safety factor of the material, and how much further it sags in time
LASTS, SAFETY, SAGS_ON = 0.60, 1.3, 0.80
DENSITY = 680.0

#: stock: {name: (measured thickness, plies)}. bearing: length over which a runner presses on the end of its groove; spread: how much longer the glue behind it works, in runner heights; air: over each drawer;
#: tails and feet are tried in steps
KNOBS = dict(stock={'thin': (3.0, 3), 'thick': (6.0, 5)}, bed_mm=(600.0, 400.0), edge_mm=5.0, gap_mm=3.0, play_side=0.5, play_up=0.3, air=2.0, mouth=6.0, step=5.0, runner_h=(17.0, 10.0), bearing=12.0, spread=1.0,
             land=16.0, least_land=8.0, end_gap=1.0, back_play=0.4, back_over=5.0, rim=10.0, proud=10.0, tab=22.0, fit=0.1, finger=9.0, notch=(30.0, 12.0), sag_share=140.0, tails=(30.0, 120.0, 5.0),
             feet=(0.0, 150.0, 5.0))
NOT_CHECKED = ('the strength of a glued finger joint: only its load is given', 'glue between runner and wall, but for its mean stress', 'wear of the runners', 'a person leaning on an open drawer', 'parts heaped to the front of a drawer',
               'a drawer let fall onto its stop', 'damp: plywood swells, play is all there is against it')


def laser(name):
    from maker_projects.custom.open_tools import OPEN_TOOLS
    t = next((t for t in OPEN_TOOLS if t['name'] == name and t['process'] == 'laser-cut'), None)
    if t is None:
        raise ValueError('plywood_cabinet: %s is not a laser among our open tools' % name)
    return t['limits']['build_x'][0], t['limits']['build_y'][0]


def allowed(plies):
    k = LASTS / SAFETY
    p = PLIES[plies]
    return dict(bend=p['bend'][0] * k, bend_across=p['bend'][1] * k, press=p['press'] * k, between=p['between'] * k, e=p['e'][0], e_across=p['e'][1])


def _check(order, k):
    if set(k) != set(KNOBS):
        raise ValueError('plywood_cabinet: state exactly the knobs %s' % ', '.join(KNOBS))
    if set(order) != {'inside_mm', 'columns', 'load_factor', 'tip_margin', 'open_rule', 'form'}:
        raise ValueError('plywood_cabinet: an order states inside_mm, columns, load_factor, tip_margin, open_rule, form')
    if order['open_rule'] not in ('one', 'all') or order['form'] not in ('kit', 'bench') or order['load_factor'] < 1 or order['tip_margin'] < 1:
        raise ValueError("plywood_cabinet: open_rule is 'one' or 'all', form 'kit' or 'bench', the factors 1 or more")
    if not order['columns'] or not all(order['columns']) or min(order['inside_mm']) <= 0:
        raise ValueError('plywood_cabinet: at least one column with one drawer, and sizes above 0')
    for c in order['columns']:
        for d in c:
            if set(d) != {'high_mm', 'kg', 'heaviest'} or d['high_mm'] <= 0 or d['kg'] < 0 or (d['heaviest'] and (d['heaviest']['kg'] > d['kg'] or min(d['heaviest']['size_mm']) <= 0)):
                raise ValueError('plywood_cabinet: a drawer states high_mm, kg and its heaviest part (or None), which is not heavier than all')


# ---- one drawer ---------------------------------------------------------------------------------------------------------------------------------------
def floor_options(k):
    """thinnest first: [(thickness, [sheet names])]"""
    a, b = 'thin', 'thick'
    return sorted((sum(k['stock'][n][0] for n in q), q) for q in ([a], [b], [a, b], [b, b]))


def floor_bears(d, wide, deep, layers, k, factor):
    """The floor as a strip over its shorter way, its outer grain along it, held by the two long walls. The heaviest part lies in the middle on no more than its own width, turned the worse way. Glued layers share
    the load by their stiffness; the bend of each is that of the whole."""
    span, long_ = min(wide, deep), max(wide, deep)
    ts = [k['stock'][n] for n in layers]
    t = sum(x for x, _ in ts)
    e, bend = min(allowed(p)['e'] for _, p in ts), min(allowed(p)['bend'] for _, p in ts)
    spot = d['heaviest'] or dict(kg=0.0, size_mm=(1.0, 1.0))
    q = (d['kg'] - spot['kg']) * G / (span * long_)
    m, sag = q * span ** 2 / 8.0, 5.0 * q * span ** 4 / (384.0 * e * t ** 3 / 12.0)
    worst = (0.0, 0.0)
    for a, b in (spot['size_mm'], spot['size_mm'][::-1]):       # a along the span, b along the walls
        a, b, f = min(a, span), min(b, long_), spot['kg'] * G
        worst = max(worst, (f / b * (2.0 * span - a) / 8.0, f / b * (8.0 * span ** 3 - 4.0 * span * a ** 2 + a ** 3) / (384.0 * e * t ** 3 / 12.0)))
    return dict(t=t, mpa=factor * 6.0 * (m + worst[0]) / t ** 2, allow=bend, sag=(1 + SAGS_ON) * (sag + worst[1]), span=span)


def wall_bears(d, wide, deep, h, t, plies, factor):
    """a long wall as a beam between the corners, half of everything on it, its own middle if there is one heavy part"""
    long_, a = max(wide, deep), allowed(plies)
    spot = d['heaviest']['kg'] if d['heaviest'] else 0.0
    f, p = (d['kg'] - spot) * G / 2.0, spot * G / 2.0
    i = t * h ** 3 / 12.0
    return dict(mpa=factor * (f * long_ / 8.0 + p * long_ / 4.0) / (t * h ** 2 / 6.0), allow=a['bend'], sag=(1 + SAGS_ON) * (5.0 * f * long_ ** 3 / (384.0 * a['e'] * i) + p * long_ ** 3 / (48.0 * a['e'] * i)), joint_n_mm=factor * (f / long_ + p / 50.0))


def runner_bears(d, deep, front, h, tw, tail, runner, k, factor):
    """right out: the tail is pressed up at its end, the groove's front end carries that and the drawer. front: thickness of the front wall. For ONE side"""
    t, plies, rh = runner
    arm = tail - k['bearing']
    if arm <= 0:
        return dict(ok=False, front_n=math.inf)
    w = factor * d['kg'] * G
    m = w * (front + deep / 2.0)
    f = (m / arm + w) / 2.0
    a = allowed(plies)
    press = f / (k['bearing'] * (t - k['play_side']))
    glue = f / (rh * (k['bearing'] + 2.0 * k['spread'] * rh))
    side = m / 2.0 / (tw[0] * h ** 2 / 6.0)
    ok = press <= a['press'] and glue <= min(a['between'], allowed(tw[1])['between']) and side <= allowed(tw[1])['bend']
    return dict(ok=ok, front_n=f, press_mpa=press, press_allow=a['press'], glue_mpa=glue, glue_allow=min(a['between'], allowed(tw[1])['between']), side_mpa=side, side_allow=allowed(tw[1])['bend'])


def pick_drawer(d, wide, deep, k, factor):
    """floor and walls -> dict(ok, layers, wall, floor_mm, reason) or the reason why nothing will do"""
    limit = min(min(wide, deep) / k['sag_share'], k['air'])
    last = ''
    for wall in ('thin', 'thick'):
        tw = k['stock'][wall]
        for t, layers in floor_options(k):
            fl = floor_bears(d, wide, deep, layers, k, factor)
            wl = wall_bears(d, wide, deep, d['high_mm'] + t, *tw, factor)
            sag = fl['sag'] + (wl['sag'] if max(wide, deep) == wide else 0.0)      # the side walls rest on their runners, front and rear hang free
            bad = [w for w, x in (('the floor would sag %.2f mm, %.2f allowed' % (sag, limit), sag > limit), ('the floor would bear %.1f MPa, %.1f allowed' % (fl['mpa'], fl['allow']), fl['mpa'] > fl['allow']),
                                  ('its long walls would bear %.1f MPa, %.1f allowed' % (wl['mpa'], wl['allow']), wl['mpa'] > wl['allow'])) if x]
            if not bad:
                return dict(ok=True, layers=layers, wall=wall, floor_mm=t, sag_mm=sag, sag_limit=limit, floor_mpa=fl['mpa'], floor_allow=fl['allow'], joint_n_mm=wl['joint_n_mm'], span=fl['span'],
                            reason=('thinnest sheet we cut' if not last else 'thinner: ' + last))
            last = bad[0]
    return dict(ok=False, reason=last)


# ---- the pieces ---------------------------------------------------------------------------------------------------------------------------------------
def design(order, k, picks, tail, foot):
    """picks: per column, per drawer dict(layers, wall, runner (sheet name), runner_h)"""
    T, ps, fit = k['stock']['thick'][0], k['play_side'], k['fit']
    thick = lambda n: k['stock'][n][0]
    wide, deep = order['inside_mm']
    nc = len(order['columns'])
    wall_most = max(thick(p['wall']) for c in picks for p in c)
    bw, l = wide + 2 * wall_most, deep + 2 * wall_most           # one outside for all drawers, so that they run in one body; a thinner wall gives its drawer a little more room
    whole, sd = l + tail, l + tail + k['end_gap']
    # ---- heights
    lows, tops = [], []
    for c, ps_ in zip(order['columns'], picks):
        z, at = k['land'], []
        for i, (d, p) in enumerate(zip(c, ps_)):
            at.append(z)
            z += d['high_mm'] + p['floor_mm'] + 2 * k['play_up'] + k['air']
        lows.append(at)
        tops.append(z)
    side_h = max(tops)
    col = bw + 2 * ps + 3 * T
    width, depth = 4 * T + 3 * T * (nc - 1) + nc * (bw + 2 * ps), sd + T + k['back_play'] + k['rim']
    z1, z2 = 2 * T, 2 * T + side_h
    x0 = [2 * T + ps + i * col for i in range(nc)]
    out = []
    piece = lambda name, kind, sheet, plane, at, grain, adds, cuts=(): out.append(W._piece(name, kind, sheet, thick(sheet), plane, at, grain, adds, cuts))
    # ---- sides
    tabs = [(sd * q - k['tab'] / 2.0, sd * q + k['tab'] / 2.0) for q in (0.25, 0.75)]
    plains = [0.0] + [2 * T + i * col - 2 * T for i in range(1, nc)] + [width - T]

    def strips(c):
        res, ends = [('land', [(0.0, sd, z1, z1 + lows[c][0])])], lows[c][1:] + [side_h]
        for i, (z, end) in enumerate(zip(lows[c], ends)):
            p = z + picks[c][i]['runner_h'] + 2 * k['play_up']
            res.append(('strip over groove %d' % (i + 1), [(0.0, sd, z1 + p + k['step'], z1 + end), (0.0, k['mouth'], z1 + p, z1 + end)]))
        return res

    for i, x in enumerate(plains):
        who = 'side left' if i == 0 else 'side right' if i == nc else 'middle %d' % i
        piece('%s, plain layer' % who, 'side', 'thick', 'yz', x, 'z', [(0.0, sd, z1, z2)] + [(a, b, z1 - T, z1) for a, b in tabs] + [(a, b, z2, z2 + T) for a, b in tabs])
        for face, at, c in ([('right', x + T, i)] if i < nc else []) + ([('left', x - T, i - 1)] if i else []):
            for n, r in strips(c):
                piece('%s, %s, %s face' % (who, n, face), 'side', 'thick', 'yz', at, 'y', r)
    # ---- base and top
    slots = [(x - fit if x else -1.0, x + T + (fit if x < width - T - 1e-6 else 1.0), a - fit, b + fit) for x in plains for a, b in tabs]
    backs = [(x - ps - k['back_over'], x + bw + ps + k['back_over']) for x in x0]
    back_slots = [(a - fit, b + fit, sd, sd + T + k['back_play']) for a, b in backs]
    for name, z, front, cuts, grain in (('base, lower layer', 0.0, -float(foot), [], 'y'), ('base, upper layer', T, -float(foot), slots + back_slots, 'y'), ('top, lower layer', z2, 0.0, slots + back_slots, 'x'),
                                        ('top, upper layer', z2 + T, 0.0, back_slots, 'x')):
        piece(name, 'flat', 'thick', 'xy', z, grain, [(0.0, width, front, depth)], cuts)
    # ---- backs, in as many as the laser needs, one standing on the other
    lo, hi = T, z2 + 2 * T + k['proud']
    a_, b_ = sorted((k['bed_mm'][0] - 2 * k['edge_mm'], k['bed_mm'][1] - 2 * k['edge_mm']))
    most = b_ if bw + 2 * ps + 2 * k['back_over'] <= a_ else a_
    n = max(1, int(math.ceil((hi - lo) / most - 1e-9)))
    for i, (a, b) in enumerate(backs):
        for j in range(n):
            piece('back %d, column %d' % (j + 1, i + 1), 'back', 'thick', 'xz', sd + k['back_play'] / 2.0, 'z', [(a, b, lo + (hi - lo) * j / n, lo + (hi - lo) * (j + 1) / n)])
    # ---- drawers
    for c, x in enumerate(x0):
        for i, (d, p) in enumerate(zip(order['columns'][c], picks[c])):
            who, z, X = 'drawer %d, column %d' % (i + 1, c + 1), z1 + lows[c][i] + k['play_up'], x + bw
            t, tf, h = thick(p['wall']), p['floor_mm'], d['high_mm'] + p['floor_mm']
            fs, ff = W._fingers(t, l - t, k['finger'])
            wf, fw = W._fingers(x + t, X - t, k['finger'])
            _, fr = W._fingers(z + tf, z + h, k['finger'])
            _, rr = W._fingers(z + tf, z + h, (h - tf) / 5.0)
            short = 'x' if wide <= deep else 'y'
            zz = z
            for j, s in enumerate(p['layers']):
                piece('%s, floor%s' % (who, '' if len(p['layers']) == 1 else ' layer %d' % (j + 1)), 'drawer', s, 'xy', zz, short,
                      [(x + t, X - t, t, l - t)] + [r for a, b in ff for r in ((x, x + t, a, b), (X - t, X, a, b))] + [r for a, b in fw for r in ((a, b, 0.0, t), (a, b, l - t, l))])
                zz += thick(s)
            up = lambda f: [(x + t, X - t, z + tf, z + h)] + [(a, b, z, z + tf) for a, b in wf] + [r for a, b in f for r in ((x, x + t, a, b), (X - t, X, a, b))]
            nw, nh = min(k['notch'][0], wide / 3.0), min(k['notch'][1], d['high_mm'] / 3.0)
            piece('%s, front' % who, 'drawer', p['wall'], 'xz', 0.0, 'x', up(fr), [((x + X - nw) / 2.0, (x + X + nw) / 2.0, z + h - nh, z + h + 1)] if nw and nh else [])
            piece('%s, rear wall' % who, 'drawer', p['wall'], 'xz', l - t, 'x', up(rr))
            holes = [(a, b, z - 1, z + tf) for a, b in ff] + [(-1.0, t, a, b) for a, b in fr] + [(l - t, l, a, b) for a, b in rr]
            r = thick(p['runner'])
            for side, wx, rx in (('left', x, x - r), ('right', X - t, X)):
                piece('%s, side %s' % (who, side), 'drawer', p['wall'], 'yz', wx, 'y', [(0.0, whole, z, z + h)], holes)
                piece('%s, runner %s' % (who, side), 'drawer', p['runner'], 'yz', rx, 'y', [(0.0, whole, z, z + p['runner_h']), (l + k['mouth'], whole, z + p['runner_h'], z + p['runner_h'] + k['step'])])
    return dict(pieces=out, width=width, depth=depth, foot=float(foot), height=z2 + 2 * T, box_l=l, box_w=bw, whole=whole, side_h=side_h, lows=lows, tail=tail)


def _mid_y(p):
    bx = W.boxes(p)
    v = [(q[0][1] - q[0][0]) * (q[1][1] - q[1][0]) * (q[2][1] - q[2][0]) for q in bx]
    return sum(w * (q[1][0] + q[1][1]) / 2.0 for w, q in zip(v, bx)) / sum(v)


def stands(d, order):
    """-> dict(one, all): how many times over it stands about the front edge of its foot. one: the worst single drawer full and right out, every other shut and empty. Contents in the middle of the drawer."""
    foot, deep = d['foot'], order['inside_mm'][1]
    front = (d['box_l'] - deep) / 2.0
    kg = lambda p: p['area_mm2'] * p['t'] * DENSITY * 1e-9
    body = sum(kg(p) * (_mid_y(p) + foot) for p in d['pieces'] if p['kind'] != 'drawer')
    own = {}
    for p in d['pieces']:
        if p['kind'] == 'drawer':
            m, y = own.get(p['name'].rsplit(', ', 1)[0], (0.0, 0.0))
            own[p['name'].rsplit(', ', 1)[0]] = (m + kg(p), y + kg(p) * _mid_y(p))
    shut = {n: y + m * foot for n, (m, y) in own.items()}
    out = {n: y + m * (foot - d['box_l']) for n, (m, y) in own.items()}
    pull = {}
    for c, col in enumerate(order['columns']):
        for i, q in enumerate(col):
            pull['drawer %d, column %d' % (i + 1, c + 1)] = q['kg'] * (d['box_l'] - front - deep / 2.0 - foot)      # forward of the foot's edge, kg mm
    ratio = lambda have, need: math.inf if need <= 0 else have / need
    one = min(ratio(body + sum(shut.values()) - shut[n] + out[n], pull[n]) for n in pull)
    return dict(one=one, all=ratio(body + sum(out.values()), sum(max(0.0, v) for v in pull.values())), kg=sum(kg(p) for p in d['pieces']))


def blanks(pieces, k):
    """-> (sheets, why_not): each piece with its grain along the bed or, cut from a sheet whose grain runs the other way, across it; the two kinds of sheet are never mixed"""
    bed, room = k['bed_mm'], (k['bed_mm'][0] - 2 * k['edge_mm'], k['bed_mm'][1] - 2 * k['edge_mm'])
    along, across, bad = [], [], []
    for c in W.cut_list(pieces):
        w, h = c['size_mm']
        if w <= room[0] and h <= room[1]:
            along.append(c)
        elif h <= room[0] and w <= room[1]:
            across.append(dict(c, loops=[[(b, a) for a, b in reversed(q)] for q in c['loops']], size_mm=(h, w)))
        else:
            bad.append('%s, %.0f x %.0f mm, does not go on the laser (%.0f x %.0f free)' % (c['name'], max(w, h), min(w, h), *room))
    sheets = []
    for g, cs in (('along', along), ('across', across)):
        sheets += [dict(s, grain=g) for s in W.nest(sorted(cs, key=lambda c: (c['sheet'], -c['size_mm'][1], -c['size_mm'][0])), bed, k['edge_mm'], k['gap_mm'])]
    return sheets, bad


def build(order, knobs):
    _check(order, knobs)
    k, f, why = knobs, order['load_factor'], []
    wide, deep = order['inside_mm']
    picks, floors = [], []
    for c, col in enumerate(order['columns']):
        picks.append([])
        for i, d in enumerate(col):
            p = pick_drawer(d, wide, deep, k, f)
            floors.append(dict(column=c + 1, drawer=i + 1, **{a: b for a, b in p.items() if a != 'ok'}))
            if not p['ok']:
                why.append('drawer %d of column %d, %.1f kg: %s, and we glue no thicker floor' % (i + 1, c + 1, d['kg'], p['reason']))
            picks[-1].append(p)
    answer = dict(fits=False, why_not=why, floors=floors, not_checked=list(NOT_CHECKED), source=SOURCE)
    if why:
        return answer
    # ---- runners and tail: the shortest tail any choice of runners allows, because depth is what the laser has least of
    lo, hi, step = k['tails']
    tail, found = lo, None
    while tail <= hi and not found:
        rows, last = [], ''
        for c, col in enumerate(order['columns']):
            for i, d in enumerate(col):
                p, h = picks[c][i], d['high_mm'] + picks[c][i]['floor_mm']
                tw = k['stock'][p['wall']]
                got = None
                for rh in k['runner_h']:
                    if h + 2 * k['play_up'] + k['air'] - (rh + k['step'] + 2 * k['play_up']) < k['least_land']:
                        last = 'drawer %d of column %d is too low for a runner' % (i + 1, c + 1)
                        continue
                    for s in ('thin', 'thick'):
                        b = runner_bears(d, deep, tw[0], h, tw, tail, (*k['stock'][s], rh), k, f)
                        if b['ok']:
                            got = dict(runner=s, runner_h=rh, bears=b)
                            break
                        last = 'drawer %d of column %d, %.1f kg, presses %.0f N on a runner\'s end when right out' % (i + 1, c + 1, d['kg'], b['front_n'])
                    if got:
                        break
                rows.append(got)
        if all(rows):
            found = rows
        else:
            tail += step
    if not found:
        answer['why_not'] = ['%s; no tail up to %.0f mm will do' % (last, hi)]
        return answer
    it = iter(found)
    for col in picks:
        for p in col:
            p.update(next(it))
    for x, y in zip(floors, [p for col in picks for p in col]):
        x.update(runner=y['runner'], runner_h=y['runner_h'], runner_front_n=y['bears']['front_n'])
    # ---- foot
    lo, hi, step = k['feet']
    foot = lo
    while True:
        d = design(order, k, picks, tail, foot)
        s = stands(d, order)
        if order['form'] == 'bench' or s[order['open_rule']] >= order['tip_margin'] or foot >= hi:
            break
        foot += step
    if order['form'] == 'kit' and s[order['open_rule']] < order['tip_margin']:
        why.append('it stands only %.1f times over with a foot of %.0f mm, %.1f asked with %s out' % (s[order['open_rule']], foot, order['tip_margin'], 'every drawer' if order['open_rule'] == 'all' else 'one drawer'))
    sheets, bad = blanks(d['pieces'], k)
    why += bad
    if order['form'] == 'bench':
        answer['not_checked'].append('that the bench holds it down: by itself it stands %.1f times over with one full drawer out' % s['one'])
    m2 = {}
    for p in d['pieces']:
        m2[p['t']] = m2.get(p['t'], 0.0) + p['area_mm2'] * 1e-6
    bed = k['bed_mm'][0] * k['bed_mm'][1] * 1e-6
    answer.update(fits=not why, why_not=why, outer_mm=(d['width'], d['depth'] + foot, d['height'] + k['proud']), foot_mm=foot, tail_mm=tail, blanks=W.cut_list(d['pieces']), sheets=sheets, sheet_m2=m2,
                  sheets_used={t: dict(count=sum(x['t'] == t for x in sheets), m2=bed * sum(x['t'] == t for x in sheets)) for t in sorted({x['t'] for x in sheets})}, empty_kg=s['kg'],
                  margins=dict(one_out=s['one'], all_out=s['all']), design=d)
    return answer
