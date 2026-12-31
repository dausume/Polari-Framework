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

RIBBED FLOORS (Dustin 2026-12-31: supports "at the bottom or top or elsewhere if needed"): where one thin sheet is not enough, strips of the thick sheet are glued flat under it, their grain along the shorter
way, the floor itself lying as much higher in its walls: as high as a floor glued from both sheets, for a fraction of the wood. The lighter of the two is taken.

HOW IT CHOOSES. For each drawer the thinnest floor, then walls and runners of 3 or 6; for the cabinet the shortest tail and the shortest foot, so that no stress goes over the strength that is left after
years under load (STRENGTH), the load taken `load_factor` times, and no floor sags into the drawer below. When nothing in stock will do, it says so and why.

mm, N, MPa, kg; pure.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from shelving.custom import plywood_unit as W

G = 9.80665
SOURCE = 'Handbook of Finnish Plywood, Finnish Forest Industries Federation, tables 3-1, 3-2, 3-7, 4-1 and 4-2 (figures cited; the book is not ours to copy)'
#: birch plywood, characteristic, by number of plies: bending and stiffness along and across the outer grain, pressing on the sheet's edge (the weaker way), shear between plies (the weaker way held).
#: thinnest in the book: 3.6 mm of 3 plies. OUR 3 mm sheet is taken to have its figures: an assumption, the strips and corners of case_studies are there to test it
PLIES = {3: dict(bend=(65.9, 10.6), e=(16471.0, 1029.0), press=20.2, between=2.77), 5: dict(bend=(50.9, 29.0), e=(12737.0, 4763.0), press=22.8, between=1.78)}
#: more than ten years, indoors: what is left of the strength, the safety factor of the material, and how much further it sags in time
LASTS, SAFETY, SAGS_ON = 0.60, 1.3, 0.80
DENSITY = 680.0
#: for a pull of less than a week: table 4-1
SHORT_LASTS = 0.90

#: stock: {name: (measured thickness, plies)}. bearing: length over which a runner presses on the end of its groove; spread: how much longer the glue behind it works, in runner heights; air: over each drawer;
#: tails and feet are tried in steps. bolt, on a bench only: M6 carriage bolts, a square hole (side, washer across, height of head and washer), `bolt_in` from the drawers' space's side; bar: of the frame's bars it
#: stands on, one under its front and one under its back
KNOBS = dict(stock={'thin': (3.0, 3), 'thick': (6.0, 5)}, bed_mm=(600.0, 400.0), edge_mm=5.0, gap_mm=3.0, play_side=0.5, play_up=0.3, air=2.0, mouth=6.0, step=5.0, runner_h=(17.0, 10.0), bearing=12.0, spread=1.0,
             land=16.0, least_land=8.0, end_gap=1.0, back_play=0.4, back_over=5.0, rim=10.0, proud=10.0, tab=22.0, fit=0.1, finger=9.0, notch=(30.0, 12.0), sag_share=140.0, bolt=(6.5, 18.0, 6.0), bolt_in=40.0, bar=48.0, rib_wide=15.0, rib_counts=(2, 3, 4, 5, 6, 8, 10), tails=(30.0, 120.0, 5.0),
             feet=(0.0, 150.0, 5.0))
NOT_CHECKED = ('slip in the glue of a ribbed floor: any slip adds sag', 'the strength of a glued finger joint: only its load is given', 'glue between runner and wall, but for its mean stress', 'wear of the runners', 'a person leaning on an open drawer', 'parts heaped to the front of a drawer',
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


def ribs_bear(d, wide, deep, n, k, factor):
    """a thin floor on n strips of the thick sheet over its shorter way, evenly spread. All together bear what is spread; one strip with its share of the floor bears the heaviest part alone; the thin sheet spans
    from strip to strip, across its outer grain; the glue passes the sliding between them"""
    span, long_ = min(wide, deep), max(wide, deep)
    (t, p1), (h, p2) = k['stock']['thin'], k['stock']['thick']
    a, b = allowed(p1), allowed(p2)
    e, bend, w = min(a['e'], b['e']), min(a['bend'], b['bend']), k['rib_wide']
    pitch = long_ / n
    if pitch <= w:
        return None

    def t_beam(skin):
        area = skin * t + w * h
        c = (skin * t * t / 2.0 + w * h * (t + h / 2.0)) / area
        i = skin * t ** 3 / 12.0 + skin * t * (c - t / 2.0) ** 2 + w * h ** 3 / 12.0 + w * h * (t + h / 2.0 - c) ** 2
        return i, max(c, t + h - c), w * h * (t + h / 2.0 - c)

    i, far, first = t_beam(pitch)
    spot = d['heaviest'] or dict(kg=0.0, size_mm=(1.0, 1.0))
    q = (d['kg'] - spot['kg']) * G / (span * long_)
    m, v = q * pitch * span ** 2 / 8.0, q * pitch * span / 2.0
    sag = 5.0 * q * pitch * span ** 4 / (384.0 * e * i)
    f, worst, skin = spot['kg'] * G, (0.0, 0.0), (0.0, 0.0)
    for x, y in (spot['size_mm'], spot['size_mm'][::-1]):       # x along the strips, y across them
        x, y = min(x, span), min(y, long_)
        worst = max(worst, (f * (2.0 * span - x) / 8.0, f * (8.0 * span ** 3 - 4.0 * span * x ** 2 + x ** 3) / (384.0 * e * i)))
        gap = pitch - w
        y = min(y, gap)
        skin = max(skin, (f / x * (2.0 * gap - y) / 8.0, f / x * (8.0 * gap ** 3 - 4.0 * gap * y ** 2 + y ** 3) / (384.0 * a['e_across'] * t ** 3 / 12.0)))
    gap = pitch - w
    local = 6.0 * (q * gap ** 2 / 8.0 + skin[0]) / t ** 2
    sag += worst[1] + skin[1] + 5.0 * q * gap ** 4 / (384.0 * a['e_across'] * t ** 3 / 12.0)
    return dict(mpa=factor * (m + worst[0]) * far / i, allow=bend, skin_mpa=factor * local, skin_allow=a['bend_across'], glue_mpa=factor * (v + f) * first / i / w, glue_allow=min(a['between'], b['between']), sag=(1 + SAGS_ON) * sag, span=span)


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
    last, area = '', wide * deep * 1e-6 * DENSITY * 1e-3
    for wall in ('thin', 'thick'):
        tw, good = k['stock'][wall], []
        both = k['stock']['thin'][0] + k['stock']['thick'][0]
        ways = [(t * area, t, layers, 0) for t, layers in floor_options(k)] + [(area * (k['stock']['thin'][0] + n * k['rib_wide'] * k['stock']['thick'][0] / max(wide, deep)), both, ['thin'], n) for n in k['rib_counts']]
        for kg, t, layers, ribs in sorted(ways, key=lambda w: (w[0], w[1])):
            fl = ribs_bear(d, wide, deep, ribs, k, factor) if ribs else floor_bears(d, wide, deep, layers, k, factor)
            if fl is None:
                continue
            wl = wall_bears(d, wide, deep, d['high_mm'] + t, *tw, factor)
            sag = fl['sag'] + (wl['sag'] if max(wide, deep) == wide else 0.0)      # the side walls rest on their runners, front and rear hang free
            bad = [w for w, x in (('the floor would sag %.2f mm, %.2f allowed' % (sag, limit), sag > limit), ('the floor would bear %.1f MPa, %.1f allowed' % (fl['mpa'], fl['allow']), fl['mpa'] > fl['allow']),
                                  ('the floor between its ribs would bear %.1f MPa, %.1f allowed' % (fl.get('skin_mpa', 0.0), fl.get('skin_allow', 0.0)), fl.get('skin_mpa', 0.0) > fl.get('skin_allow', 0.0)),
                                  ('the glue of its ribs would bear %.2f MPa, %.2f allowed' % (fl.get('glue_mpa', 0.0), fl.get('glue_allow', 0.0)), fl.get('glue_mpa', 0.0) > fl.get('glue_allow', 0.0)),
                                  ('its long walls would bear %.1f MPa, %.1f allowed' % (wl['mpa'], wl['allow']), wl['mpa'] > wl['allow'])) if x]
            if not bad:
                return dict(ok=True, layers=layers, ribs=ribs, wall=wall, floor_mm=t, floor_kg=kg, sag_mm=sag, sag_limit=limit, floor_mpa=fl['mpa'], floor_allow=fl['allow'], joint_n_mm=wl['joint_n_mm'], span=fl['span'],
                            reason=('thinnest sheet we cut' if not last else 'lighter: ' + last))
            last = bad[0]
    return dict(ok=False, reason=last)


# ---- the pieces ---------------------------------------------------------------------------------------------------------------------------------------
def bolts(order, k, x0, bw, sd):
    """four to a column, over the middles of the two bars, their heads in the room under the lowest drawer"""
    return [(x, y) for a in x0 for x in (a + k['bolt_in'], a + bw - k['bolt_in']) for y in (k['bar'] / 2.0, sd - k['bar'] / 2.0)]


def held_down(d, order, k):
    """A bench's cabinet with EVERY drawer full and right out, the load taken load_factor times: it would turn about the front edge of its front bar, and its rear bolts hold it. A pull of minutes: SHORT_LASTS of
    the strength. -> dict(bolts, each_n: on a rear bolt, checks {what: (MPa, allowed)}, ok)"""
    s = stands(d, order)
    deep = order['inside_mm'][1]
    front = (d['box_l'] - deep) / 2.0
    pull = sum(q['kg'] * (d['box_l'] - front - deep / 2.0) for c in order['columns'] for q in c)
    net = max(0.0, order['load_factor'] * pull - s['all'] * pull if pull else 0.0) * G
    rear = max(y for _, y in d['bolts'])
    n = sum(1 for _, y in d['bolts'] if y == rear)
    each = net / rear / n
    hole, wash, _ = k['bolt']
    T, plies = k['stock']['thick']
    short = SHORT_LASTS / SAFETY
    checks = {'the washer pressed through the base': (each / (math.pi * wash * 2 * T), 9.5 * short),
              # from the side wall to the bolt the base is a short beam, as wide as that is long to each side; its weaker way
              'the base bent between bolt and side': (6.0 * each * k['bolt_in'] / (2.0 * k['bolt_in'] * (2 * T) ** 2), PLIES[plies]['bend'][1] * short),
              # the sides pull on their rear tab alone, glued on its two broad faces
              'the glue of a side\'s rear tab': (each * n / (len(order['columns']) + 1) / (2.0 * k['tab'] * T), PLIES[plies]['between'] * short)}
    return dict(bolts=len(d['bolts']), each_n=each, checks=checks, ok=all(a <= b for a, b in checks.values()))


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
    at = bolts(order, k, x0, bw, sd) if order['form'] == 'bench' else []
    b_ = k['bolt'][0] / 2.0
    holes_ = [(x - b_, x + b_, y - b_, y + b_) for x, y in at]
    for name, z, front, cuts, grain in (('base, lower layer', 0.0, -float(foot), holes_, 'y'), ('base, upper layer', T, -float(foot), slots + back_slots + holes_, 'y'), ('top, lower layer', z2, 0.0, slots + back_slots, 'x'),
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
            zz = z + (tf - sum(thick(s) for s in p['layers']) if p['ribs'] else 0.0)      # on ribs the floor lies as much higher
            rib = k['rib_wide']
            for j in range(p['ribs']):
                if short == 'y':
                    m = x + t + (bw - 2 * t) * (j + 0.5) / p['ribs']
                    piece('%s, rib %d' % (who, j + 1), 'drawer', 'thick', 'xy', z, 'y', [(m - rib / 2.0, m + rib / 2.0, t, l - t)])
                else:
                    m = t + (l - 2 * t) * (j + 0.5) / p['ribs']
                    piece('%s, rib %d' % (who, j + 1), 'drawer', 'thick', 'xy', z, 'x', [(x + t, X - t, m - rib / 2.0, m + rib / 2.0)])
            for j, s in enumerate(p['layers']):
                piece('%s, floor%s' % (who, '' if len(p['layers']) == 1 else ' layer %d' % (j + 1)), 'drawer', s, 'xy', zz, short,
                      [(x + t, X - t, t, l - t)] + [r for a, b in ff for r in ((x, x + t, a, b), (X - t, X, a, b))] + [r for a, b in fw for r in ((a, b, 0.0, t), (a, b, l - t, l))])
                zz += thick(s)
            zf = zz - sum(thick(s) for s in p['layers'])               # where the floor's fingers meet the walls; below it, on ribs, a wall is whole
            up = lambda f: [(x + t, X - t, z + tf, z + h)] + [(a, b, zf, z + tf) for a, b in wf] + ([(x + t, X - t, z, zf)] if p['ribs'] else []) + [r for a, b in f for r in ((x, x + t, a, b), (X - t, X, a, b))]
            nw, nh = min(k['notch'][0], wide / 3.0), min(k['notch'][1], d['high_mm'] / 3.0)
            piece('%s, front' % who, 'drawer', p['wall'], 'xz', 0.0, 'x', up(fr), [((x + X - nw) / 2.0, (x + X + nw) / 2.0, z + h - nh, z + h + 1)] if nw and nh else [])
            piece('%s, rear wall' % who, 'drawer', p['wall'], 'xz', l - t, 'x', up(rr))
            holes = [(a, b, zf if p['ribs'] else z - 1, z + tf) for a, b in ff] + [(-1.0, t, a, b) for a, b in fr] + [(l - t, l, a, b) for a, b in rr]
            r = thick(p['runner'])
            for side, wx, rx in (('left', x, x - r), ('right', X - t, X)):
                piece('%s, side %s' % (who, side), 'drawer', p['wall'], 'yz', wx, 'y', [(0.0, whole, z, z + h)], holes)
                piece('%s, runner %s' % (who, side), 'drawer', p['runner'], 'yz', rx, 'y', [(0.0, whole, z, z + p['runner_h']), (l + k['mouth'], whole, z + p['runner_h'], z + p['runner_h'] + k['step'])])
    return dict(pieces=out, width=width, depth=depth, foot=float(foot), height=z2 + 2 * T, box_l=l, box_w=bw, whole=whole, side_h=side_h, lows=lows, tail=tail, bolts=at)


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


def _place(free, w, h):
    """the tightest free rectangle for w x h -> (what is left over on its tighter side, index) or None"""
    return min(((min(fw - w, fh - h), max(fw - w, fh - h), n) for n, (_, _, fw, fh) in enumerate(free) if w <= fw + 1e-9 and h <= fh + 1e-9), default=None)


def _take(free, n, w, h):
    """put w x h into the lower left of free rectangle n; what stays free, as largest rectangles that may overlap"""
    x, y = free[n][:2]
    out = []
    for fx, fy, fw, fh in free:
        if x >= fx + fw - 1e-9 or x + w <= fx + 1e-9 or y >= fy + fh - 1e-9 or y + h <= fy + 1e-9:
            out.append((fx, fy, fw, fh))
            continue
        out += [r for r in ((fx, fy, x - fx, fh), (x + w, fy, fx + fw - x - w, fh), (fx, fy, fw, y - fy), (fx, y + h, fw, fy + fh - y - h)) if r[2] > 1e-6 and r[3] > 1e-6]
    keep = [a for m, a in enumerate(out) if not any(m != o and b[0] <= a[0] + 1e-9 and b[1] <= a[1] + 1e-9 and b[0] + b[2] >= a[0] + a[2] - 1e-9 and b[1] + b[3] >= a[1] + a[3] - 1e-9 and (a != b or o < m)
                                                    for o, b in enumerate(out))]
    return (x, y), keep


def blanks(pieces, k):
    """-> (sheets, why_not). Each piece keeps its grain: on a sheet whose outer grain runs along the bed it lies as it is, on one whose grain runs across it lies turned a quarter. A piece that goes on either
    fills whichever has room. The best of a few orders of laying, not proven to be the least."""
    edge, gap, bed = k['edge_mm'], k['gap_mm'], k['bed_mm']
    room = (bed[0] - 2 * edge, bed[1] - 2 * edge)
    cuts, bad = W.cut_list(pieces), []
    turned = lambda c: dict(loops=[[(b, a) for a, b in reversed(q)] for q in c['loops']], size_mm=c['size_mm'][::-1])
    ways, items = {}, {}
    for n, c in enumerate(cuts):
        q = {g: x for g, x in (('along', dict(loops=c['loops'], size_mm=c['size_mm'])), ('across', turned(c))) if x['size_mm'][0] <= room[0] + 1e-9 and x['size_mm'][1] <= room[1] + 1e-9}
        if not q:
            bad.append('%s, %.0f x %.0f mm, does not go on the laser (%.0f x %.0f free)' % (c['name'], max(c['size_mm']), min(c['size_mm']), *room))
            continue
        ways[n] = q
        items.setdefault(c['sheet'], []).extend((n, name) for name in c['names'])
    size = lambda n: cuts[n]['size_mm']
    orders = (lambda i: (len(ways[i[0]]), -size(i[0])[0] * size(i[0])[1]), lambda i: (len(ways[i[0]]), -max(size(i[0]))), lambda i: -size(i[0])[0] * size(i[0])[1], lambda i: -max(size(i[0])),
              lambda i: (len(ways[i[0]]), -min(size(i[0])), -max(size(i[0]))))
    sheets = []
    for sheet in sorted(items):
        tries = []
        for order in orders:
            for first in ('along', 'across'):
                bins = []
                for n, name in sorted(items[sheet], key=order):
                    at = min(((_place(b['free'], ways[n][b['grain']]['size_mm'][0] + gap, ways[n][b['grain']]['size_mm'][1] + gap) or (math.inf, 0, 0)) + (m,) for m, b in enumerate(bins) if b['grain'] in ways[n]), default=(math.inf,))
                    if at[0] == math.inf:
                        g = first if first in ways[n] else next(iter(ways[n]))
                        bins.append(dict(grain=g, items=[], free=[(edge, edge, room[0] + gap, room[1] + gap)]))
                        at = _place(bins[-1]['free'], ways[n][g]['size_mm'][0] + gap, ways[n][g]['size_mm'][1] + gap) + (len(bins) - 1,)
                    b = bins[at[3]]
                    q = ways[n][b['grain']]
                    (x, y), b['free'] = _take(b['free'], at[2], q['size_mm'][0] + gap, q['size_mm'][1] + gap)
                    b['items'].append(dict(name=name, x=x, y=y, loops=q['loops'], size_mm=q['size_mm']))
                last = min(sum(i['size_mm'][0] * i['size_mm'][1] for i in b['items']) for b in bins)
                tries.append((len(bins), last, len(tries), bins))
        t = k['stock'][sheet][0]
        for b in min(tries)[3]:
            sheets.append(dict(sheet=sheet, t=t, grain=b['grain'], items=b['items'], used=sum(W.area(q) for i in b['items'] for q in i['loops']) / (bed[0] * bed[1])))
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
        answer['not_checked'].append('the bench top resting on it: what the cabinet bears from above')
        hold = held_down(d, order, k)
        answer['held_down'] = hold
        why += ['%s bears %.1f MPa when all drawers are out, %.1f allowed' % (w, a, b) for w, (a, b) in hold['checks'].items() if a > b]
        if k['land'] < k['bolt'][2] + 2.0:
            why.append('the heads of its bolts do not go under the lowest drawer')
        answer['not_checked'].append('that the frame itself does not tip: bolted to it the cabinet pulls up with %.0f N on each rear bolt when every drawer is out' % hold['each_n'])
    m2 = {}
    for p in d['pieces']:
        m2[p['t']] = m2.get(p['t'], 0.0) + p['area_mm2'] * 1e-6
    bed = k['bed_mm'][0] * k['bed_mm'][1] * 1e-6
    answer.update(fits=not why, why_not=why, outer_mm=(d['width'], d['depth'] + foot, d['height'] + k['proud']), foot_mm=foot, tail_mm=tail, blanks=W.cut_list(d['pieces']), sheets=sheets, sheet_m2=m2,
                  sheets_used={t: dict(count=sum(x['t'] == t for x in sheets), m2=bed * sum(x['t'] == t for x in sheets)) for t in sorted({x['t'] for x in sheets})}, empty_kg=s['kg'],
                  margins=dict(one_out=s['one'], all_out=s['all']), design=d)
    return answer


def together(answers, k):
    """the sheets when several cabinets are cut as one lot, e.g. the two of a bench: their pieces share sheets, so it is never more than one by one. -> dict {thickness: dict(count, m2)}"""
    pieces = [dict(p, name='cabinet %d: %s' % (n + 1, p['name'])) for n, a in enumerate(answers) for p in a['design']['pieces']]
    sheets, bad = blanks(pieces, k)
    if bad:
        raise ValueError('plywood_cabinet: %s' % '; '.join(bad))
    bed = k['bed_mm'][0] * k['bed_mm'][1] * 1e-6
    lot = {t: sum(x['t'] == t for x in sheets) for t in sorted({x['t'] for x in sheets})}
    each = {}
    for a in answers:
        for t, v in a['sheets_used'].items():
            each[t] = each.get(t, 0) + v['count']
    return {t: dict(count=min(n, each[t]), m2=bed * min(n, each[t])) for t, n in lot.items()}


@read_only
def cabinet_build(manager=None, order_json='', builder='plywood-cabinet'):
    """the analysis shelving-cabinet-build: one order to one builder of shelving.custom.builders, called by name from other modules. A list of orders gives the answers of all and the sheets when they are
    cut as one lot. The answer without the pieces' solids; thicknesses as words, so that it
    can be sent as JSON. Drawers keep the order given, from the bottom up."""
    from shelving.custom import builders as B
    if builder not in B.BUILDERS:
        return dict(ok=False, error='builder is one of %s; waiting: %s' % (', '.join(B.names()), ', '.join(sorted(B.WAITING))))
    try:
        order = json.loads(order_json) if isinstance(order_json, str) else order_json
        if isinstance(order, list):                              # several cabinets: each answer by itself, and the sheets of all cut as one lot
            many = [B.BUILDERS[builder](o) for o in order]
            fits = bool(many) and all(m['fits'] for m in many)
            lot = together(many, dict(KNOBS, bed_mm=laser('fabulaser-mini-laser'))) if fits else {}
            return dict(ok=True, builder=builder, fits=fits, cabinets=[cabinet_build(order_json=o, builder=builder) for o in order], sheets_used={'%g' % t: v for t, v in lot.items()})
        a = B.BUILDERS[builder](order)
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
    words = lambda d: {'%g' % t: v for t, v in d.items()}
    return dict({n: words(v) if n in ('sheet_m2', 'sheets_used') else v for n, v in a.items() if n != 'design'}, ok=True, builder=builder)
