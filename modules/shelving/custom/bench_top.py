"""
@module shelving.custom.bench_top

THE TOP OF THE ASSEMBLY BENCH, and a corner of its frame to test (bench_frame.corner reckons it), in plywood cut on our laser.

  build(order)   -> dict(fits, why_not, layers, thick_mm, pieces, sheets, sheets_used, kg, checks, not_checked)
      order dict(wide_mm, deep_mm, bay_mm (the widest clear way between the frame's side bars), span_mm (between its front and rear bars), press_n, patch_mm (across the spot it presses on), top_kg (what lies there for
      years, spread), sag_mm, load_factor, grid_mm (holes for M6 threaded inserts all over it, that far apart, to bolt arms and jigs to one top; 0 = none))
      Sheets of 6 mm glued flat. The laser cuts at most 590 x 390, so every layer is laid from tiles; from layer to layer their joints lie elsewhere, and the grain turns a quarter. So at any place at most one
      layer is cut through: the top is reckoned WITHOUT ONE LAYER everywhere, and its stress may be no more than the glue hands over between one joint and the next.
      It is taken as a plate resting on its four bars, free to turn there, the press on a round spot in its middle (Roark, plates, simply supported rectangle, load over a small circle).
      optional opening dict(x_mm, y_mm (its corner), wide_mm, deep_mm, over_mm (how far the top stands out past the bar that bears it, at the worst edge), across_n (what must pass beside it from one end of the bench to
      the other: a push, a jam)): a hole for a cradle that swings into an empty bay. The tiles are laid as without it and cut out: no new joint comes to its corners
      optional arms [{arm, bolts_mm, shoulder_mm, nearest_mm}]: arms bolted right through it, see tilts(): their tilting is added, and what their bolts do to the wood
  corner_test(...)                     the pieces of one such corner to cut, glue and load

mm, N, MPa, kg; pure; strengths as plywood_cabinet and bench_frame hold them. Untested, like everything here.
"""
import functools
import json
import math

from polariNoCode.analysis_calls import read_only

from shelving.custom import bench_frame as F
from shelving.custom import plywood_cabinet as PC
from shelving.custom import plywood_unit as W

G = 9.80665
SHORT = PC.SHORT_LASTS / PC.SAFETY
#: Roark's Formulas for Stress and Strain, flat rectangular plates simply supported, uniform load over a small circle at the middle: longer over shorter side -> (beta, alpha); Poisson's ratio 0.3
ROARK = ((1.0, 0.435, 0.1267), (1.2, 0.650, 0.1478), (1.4, 0.789, 0.1621), (1.6, 0.875, 0.1715), (1.8, 0.927, 0.1770), (2.0, 0.958, 0.1805), (1e9, 1.0, 0.1851))
MOST_LAYERS, HOLE, TILE_LEAST = 8, 8.0, 60.0


def _roark(ratio):
    for (r0, b0, a0), (r1, b1, a1) in zip(ROARK, ROARK[1:]):
        if ratio <= r1:
            f = (ratio - r0) / (r1 - r0)
            return b0 + f * (b1 - b0), a0 + f * (a1 - a0)


#: birch plywood pressed on its face, N/mm2 (Handbook of Finnish Plywood, 2002, page 30, remark 'Bearing on face'). Whether factors are in it already is not said there: ours are taken off once more
PRESS_FLAT = 9.0
#: washers under the top, mm across; a hole takes M6
WASHER = 18.0


def tilts(m):
    """what an arm asks of the bolts that hold it: m dict(arm (a name in bench_frame.ARMS), bolts_mm (four bolts in a square, so far apart), shoulder_mm (how high its shoulder stands over the top), nearest_mm (the
    nearest thing it could press on, from the shoulder)). It hangs out sideways with what it holds, and jams: the torque of its shoulder pushes back at the nearest point, straight above, so that the shoulder's own
    height comes on top; or it speeds up, taken twice at full reach. -> dict(moment_nmm, side_n: pull on the two bolts of one side, bolt_n)"""
    a = F.ARMS[m['arm']]
    if min(m['bolts_mm'], m['nearest_mm']) <= 0 or m['shoulder_mm'] < 0 or m['nearest_mm'] > a['reach_mm']:
        raise ValueError('bench_top: an arm states bolts_mm, shoulder_mm and nearest_mm, no farther than its reach of %g mm' % a['reach_mm'])
    hangs = (a['moving_kg'] / 2.0 + a['held_kg']) * G * a['reach_mm']
    jam = a['jam_n'] * a['reach_mm'] * (1.0 + m['shoulder_mm'] / m['nearest_mm'])
    jolt = 2.0 * a['jolt_n'] * (a['reach_mm'] + m['shoulder_mm'])
    moment = hangs + max(jam, jolt)
    return dict(moment_nmm=moment, side_n=moment / m['bolts_mm'], bolt_n=moment / m['bolts_mm'] / 2.0)


def tilt_bears(m, h, f):
    """MPa in a top `h` thick (its cut layer left out) beside those bolts. One side pulls up, the other presses down, `s` apart: far off they cancel, so the edges of the plate do not count (Roark, circular plate
    under a small load, one minus the other): 3 F / 2 pi h2 (1.3 ln(s / r) + 1). Two bolts s apart act as one spot of radius sqrt(r s)"""
    s = m['bolts_mm']
    r = min(s, math.sqrt(max(WASHER / 2.0, 0.325 * h) * s))
    return 3.0 * f * tilts(m)['side_n'] / (2.0 * math.pi * h ** 2) * (1.3 * math.log(s / r) + 1.0)


def _ways(whole, m, extra):
    """the ways to divide one layer into tiles no longer than m: evenly spaced joints, moved as a whole, the first and the last tile as long as is left, none narrower than TILE_LEAST"""
    k = max(1, math.ceil(whole / m - 1e-9)) - 1
    if not k:
        return [[]]
    k += extra
    out = []
    for step in range(5):                                           # from full tiles down to all alike
        p = m - (m - whole / (k + 1)) * step / 4.0
        lo, hi = max(TILE_LEAST, whole - (k - 1) * p - m), min(m, whole - (k - 1) * p - TILE_LEAST)      # where the first joint may lie
        out += [[lo + (hi - lo) * c / 40.0 + i * p for i in range(k)] for c in range(41)] if hi >= lo - 1e-9 else []
    return out


@functools.lru_cache(maxsize=4096)
def _seams(whole, most, extra=0):
    """where the joints of one layer go: most[layer] is its longest tile this way. Layer by layer each takes the place farthest from all joints before it; the best of several beginnings. Where the whole is just about so
    many full tiles there is no room to move the joints and they come to lie over one another: then one `extra` joint a layer gives that room, at the price of a tile. -> ([[x, ...]], the least distance between joints of
    any two layers)"""
    ways = [_ways(whole, m, extra) for m in most]
    if not all(ways):
        return [w[0] if w else [] for w in ways], 0.0
    best = (-1.0, None)
    for first in range(0, len(ways[0]), 4):
        out, least = [ways[0][first]], whole
        for w in ways[1:]:
            gap = lambda q: min((abs(x - y) for x in q for p in out for y in p), default=whole)
            q = max(w, key=gap)
            least = min(least, gap(q))
            out.append(q)
            if least <= best[0]:
                break
        if least > best[0]:
            best = (least, out)
    return best[1], best[0]


def _tiles(o, n, room, extra=(0, 0)):
    """layers of tiles, two ways by turns: the bed's long side across the bench, or along its depth -> ([[(x0, x1, y0, y1)]], least distance between joints)"""
    turn = [(room[0], room[1]) if j % 2 == 0 else (room[1], room[0]) for j in range(n)]
    xs, a = _seams(o['wide_mm'], tuple(t[0] for t in turn), extra[0])
    ys, b = _seams(o['deep_mm'], tuple(t[1] for t in turn), extra[1])
    out = []
    for p, q in zip(xs, ys):
        cx, cy = [0.0] + p + [o['wide_mm']], [0.0] + q + [o['deep_mm']]
        out.append([(u, v, r, w) for u, v in zip(cx, cx[1:]) for r, w in zip(cy, cy[1:])])
    return out, min(a, b)


def _around(tile, hole):
    """what is left of a tile beside a hole: [(rectangle, cut or None)], pieces that hang together only"""
    x0, x1, y0, y1 = tile
    a0, a1, b0, b1 = max(x0, hole[0]), min(x1, hole[1]), max(y0, hole[2]), min(y1, hole[3])
    if a1 - a0 <= 1e-9 or b1 - b0 <= 1e-9:
        return [(tile, None)]
    whole_x, whole_y = a0 - x0 <= 1e-9 and x1 - a1 <= 1e-9, b0 - y0 <= 1e-9 and y1 - b1 <= 1e-9
    if whole_x:                                                    # it goes right through: what lies before and behind is apart
        return [((x0, x1, p, q), None) for p, q in ((y0, b0), (b1, y1)) if q - p > 1e-9]
    if whole_y:
        return [((p, q, y0, y1), None) for p, q in ((x0, a0), (a1, x1)) if q - p > 1e-9]
    return [(tile, (a0, a1, b0, b1))]


def build(order):
    need = {'wide_mm', 'deep_mm', 'bay_mm', 'span_mm', 'press_n', 'patch_mm', 'top_kg', 'sag_mm', 'load_factor', 'grid_mm'}
    arms = order.get('arms', [])
    if any(set(m) != {'arm', 'bolts_mm', 'shoulder_mm', 'nearest_mm'} or m['arm'] not in F.ARMS for m in arms):
        raise ValueError('bench_top: an arm states arm (%s), bolts_mm, shoulder_mm, nearest_mm' % ', '.join(F.ARMS))
    if set(order) - {'arms', 'opening'} != need or min(order[k] for k in need - {'grid_mm', 'press_n', 'top_kg'}) <= 0 or min(order['grid_mm'], order['press_n'], order['top_kg']) < 0 or order['load_factor'] < 1:
        raise ValueError('bench_top: an order states %s' % ', '.join(sorted(need)))
    o, k = order, PC.KNOBS
    gap = o.get('opening')
    if gap is not None and (set(gap) != {'x_mm', 'y_mm', 'wide_mm', 'deep_mm', 'over_mm', 'across_n'} or min(gap['x_mm'], gap['y_mm'], gap['over_mm'], gap['across_n']) < 0 or min(gap['wide_mm'], gap['deep_mm']) <= 0
                            or gap['x_mm'] + gap['wide_mm'] > o['wide_mm'] + 1e-9 or gap['y_mm'] + gap['deep_mm'] >= o['deep_mm'] or gap['y_mm'] <= 0):
        raise ValueError('bench_top: an opening states x_mm, y_mm, wide_mm, deep_mm, over_mm, across_n, and leaves a strip of the top before and behind it')
    hole = (gap['x_mm'], gap['x_mm'] + gap['wide_mm'], gap['y_mm'], gap['y_mm'] + gap['deep_mm']) if gap else None
    t, plies = k['stock']['thick']
    room = (k['bed_mm'][0] - 2 * k['edge_mm'], k['bed_mm'][1] - 2 * k['edge_mm'])
    short_, long_ = sorted((o['bay_mm'], o['span_mm']))
    beta, alpha = _roark(long_ / short_)
    e = (9844.0 + 7656.0) / 2.0                                    # its layers turn by turns: the mean of both ways in the plane of the sheet (table 3-2)
    last = ''
    for n, extra in ((n, x) for n in range(3, MOST_LAYERS + 1) for x in ((0, 0), (1, 0), (0, 1), (1, 1))):      # an extra joint before an extra layer
        tiles, stagger = _tiles(o, n, room, extra)
        h = (n - 1) * t
        r = max(o['patch_mm'] / 2.0, 0.325 * h)
        f = o['load_factor']
        press = 3.0 * f * o['press_n'] / (2.0 * math.pi * h ** 2) * (1.3 * math.log(2.0 * short_ / (math.pi * r)) + beta)
        tilt = max((tilt_bears(m, h, f) for m in arms), default=0.0)       # added to the press as if both met at one place: on the safe side
        q = o['top_kg'] * G / (o['wide_mm'] * o['deep_mm'])
        lies = f * 6.0 * q * short_ ** 2 / 8.0 / h ** 2               # as a strip over the shorter way: on the safe side
        sag = alpha * o['press_n'] * short_ ** 2 / (e * h ** 3) + (1 + PC.SAGS_ON) * 5.0 * q * short_ ** 4 / (384.0 * e * h ** 3 / 12.0)
        lap = PC.PLIES[plies]['between'] * SHORT * stagger / t
        allow = min(lap, 22.8 * SHORT, 32.8 * SHORT)                   # pressed and pulled across the grain, the weaker way
        why = [w for w, x in (('bears %.1f MPa, %.1f allowed' % (press + lies + tilt, allow), press + lies + tilt > allow), ('bears %.1f MPa for years, %.1f allowed' % (lies, allow * PC.LASTS / PC.SHORT_LASTS), lies > allow * PC.LASTS / PC.SHORT_LASTS),
                              ('gives %.2f mm, %.2f allowed' % (sag, o['sag_mm']), sag > o['sag_mm'])) if x]
        beside = None
        if gap:
            strips = [gap['y_mm'], o['deep_mm'] - gap['y_mm'] - gap['deep_mm']]
            # its edge stands out past a bar: a person leans on it there; and the two strips pass a push on across it, bent in their own plane like a frame, one of them reckoned without the other's help if it is thin
            edge = f * o['press_n'] * gap['over_mm'] / ((o['patch_mm'] + 2.0 * gap['over_mm']) * h ** 2 / 6.0)
            share = [s ** 3 / sum(v ** 3 for v in strips) for s in strips]
            pushed = max(f * gap['across_n'] * q_ * gap['wide_mm'] / 2.0 / (h * s ** 2 / 6.0) for q_, s in zip(share, strips))
            gives = gap['across_n'] * gap['wide_mm'] ** 3 / (12.0 * e * h * sum(v ** 3 for v in strips) / 12.0)
            beside = dict(edge_mpa=edge, strip_mpa=pushed, strip_gives_mm=gives, strips_mm=strips)
            why += ['the edge of the opening bears %.1f MPa, %.1f allowed' % (edge, allow)] if edge > allow else []
            why += ['the strips beside the opening bear %.1f MPa, %.1f allowed' % (pushed, allow)] if pushed > allow else []
        held = []
        for m in arms:
            p = f * tilts(m)['bolt_n']
            dent, shear = p / (math.pi / 4.0 * (WASHER ** 2 - HOLE ** 2)), p / (math.pi * WASHER * h)
            held.append(dict(not_yet=F.ARMS[m['arm']].get('not_yet', ''), arm=m['arm'], bolt_n=p, dent_mpa=dent, dent_allow=PRESS_FLAT * SHORT, shear_mpa=shear, shear_allow=9.5 * SHORT))
            why += ['a washer of %s presses %.1f MPa into the wood, %.1f allowed: larger washers, or bolts farther apart' % (m['arm'], dent, PRESS_FLAT * SHORT)] if dent > PRESS_FLAT * SHORT else []
            why += ['a bolt of %s pulls through: %.1f MPa, %.1f allowed' % (m['arm'], shear, 9.5 * SHORT)] if shear > 9.5 * SHORT else []
        if why:
            last = '%d layers: %s' % (n, '; '.join(why))
            continue
        holes = []
        if o['grid_mm']:
            c = [[(s - (m - 1) * o['grid_mm']) / 2.0 + i * o['grid_mm'] for i in range(m)] for s, m in ((v, int((v - 30.0) // o['grid_mm']) + 1) for v in (o['wide_mm'], o['deep_mm']))]
            holes = [(x - HOLE / 2.0, x + HOLE / 2.0, y - HOLE / 2.0, y + HOLE / 2.0) for x in c[0] for y in c[1]]
            if hole:                                              # none in the opening nor within 12 of its edge
                holes = [v for v in holes if v[1] < hole[0] - 12 or v[0] > hole[1] + 12 or v[3] < hole[2] - 12 or v[2] > hole[3] + 12]
        pieces = []
        for j, layer in enumerate(tiles):
            for i, (q_, cut) in enumerate([p_ for t_ in layer for p_ in (_around(t_, hole) if hole else [(t_, None)])]):
                mine = [v for v in holes if v[1] > q_[0] and v[0] < q_[1] and v[3] > q_[2] and v[2] < q_[3]]
                pieces.append(W._piece('top, layer %d, tile %d' % (j + 1, i + 1), 'top', 'thick', t, 'xy', j * t, 'x' if j % 2 == 0 else 'y', [q_], mine + ([cut] if cut else [])))
        sheets, bad = PC.blanks(pieces, k)
        bed = k['bed_mm'][0] * k['bed_mm'][1] * 1e-6
        return dict(fits=not bad, why_not=bad, layers=n, thick_mm=n * t, stagger_mm=stagger, pieces=pieces, sheets=sheets, sheets_used={t: dict(count=len(sheets), m2=len(sheets) * bed)}, holes=len(holes),
                    kg=sum(p['area_mm2'] for p in pieces) * t * PC.DENSITY * 1e-9, arms=held, opening=beside, checks=dict(mpa=press + lies + tilt, tilt_mpa=tilt, allow=allow, sag_mm=sag, sag_allow=o['sag_mm']), thinner=last,
                    not_checked=['a blow, a dropped machine', 'a press right at an edge that stands out over the frame', 'how evenly so many layers are pressed: larger than our sheet press, so by weights or clamps', 'what a threaded insert holds: arms are taken as bolted right through', 'an arm near an edge or at a joint between two holes\' rows; whether its foot plate is stiff', 'how far the top tilts under an arm, which moves its hand'])
    return dict(fits=False, why_not=['no top up to %d layers will do; %s' % (MOST_LAYERS, last)])


def corner_test(name='plywood-8', arm=500.0):
    """one corner to try: a leg and a bar with arms of `arm` from the corner's middle, glued. Clamp the leg upright, hang weight on the bar's end. -> dict(pieces, load_kg: what it must hold, breaks_kg: about where
    the characteristic strength ends; first: which of glue and wood ends first)"""
    s = F.bar(name)
    a, n, t = s['size'], s['layers'], s['size'] / s['layers']
    pieces = []
    for j in range(n):
        if j % 2 == 0:
            pieces.append(W._piece('corner leg, layer %d' % (j + 1), 'test', 'thick', t, 'xy', j * t, 'x', [(-arm, a / 2.0, -a / 2.0, a / 2.0)]))
        else:
            pieces.append(W._piece('corner bar, layer %d' % (j + 1), 'test', 'thick', t, 'xy', j * t, 'y', [(-a / 2.0, a / 2.0, -arm, a / 2.0)]))
            pieces.append(W._piece('corner leg, short layer %d' % (j + 1), 'test', 'thick', t, 'xy', j * t, 'x', [(-arm, -a / 2.0, -a / 2.0, a / 2.0)]))
        if j % 2 == 0:
            pieces.append(W._piece('corner bar, short layer %d' % (j + 1), 'test', 'thick', t, 'xy', j * t, 'y', [(-a / 2.0, a / 2.0, -arm, -a / 2.0)]))
    one = F.corner(a, n, 1.0)
    glue, wood = one['allow'] / one['mpa'], one['wood_allow'] / one['wood_mpa']
    return dict(pieces=pieces, load_kg=min(glue, wood) / arm / G, breaks_kg=min(glue, wood) / SHORT / arm / G, first='glue' if glue < wood else 'wood')


@read_only
def top_build(manager=None, order_json=''):
    """the analysis shelving-bench-top: an order as build() takes it, as JSON; the pieces are left to the drawing"""
    try:
        a = build(json.loads(order_json) if isinstance(order_json, str) else order_json)
        return dict({k: v for k, v in a.items() if k not in ('pieces', 'sheets')}, ok=True, tiles=len(a.get('pieces', [])), sheets_used={'%g' % t: v for t, v in a.get('sheets_used', {}).items()})
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
