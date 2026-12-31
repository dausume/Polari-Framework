"""
@module shelving.custom.bench_top

THE TOP OF THE ASSEMBLY BENCH, and a corner of its frame to test (bench_frame.corner reckons it), in plywood cut on our laser.

  build(order)   -> dict(fits, why_not, layers, thick_mm, pieces, sheets, sheets_used, kg, checks, not_checked)
      order dict(wide_mm, deep_mm, bay_mm (the widest clear way between the frame's side bars), span_mm (between its front and rear bars), press_n, patch_mm (across the spot it presses on), top_kg (what lies there for
      years, spread), sag_mm, load_factor, grid_mm (holes for M6 threaded inserts all over it, that far apart, to bolt arms and jigs to one top; 0 = none))
      Sheets of 6 mm glued flat. The laser cuts at most 590 x 390, so every layer is laid from tiles; from layer to layer their joints lie elsewhere, and the grain turns a quarter. So at any place at most one
      layer is cut through: the top is reckoned WITHOUT ONE LAYER everywhere, and its stress may be no more than the glue hands over between one joint and the next.
      It is taken as a plate resting on its four bars, free to turn there, the press on a round spot in its middle (Roark, plates, simply supported rectangle, load over a small circle).
  corner_test(...)                     the pieces of one such corner to cut, glue and load

mm, N, MPa, kg; pure; strengths as plywood_cabinet and bench_frame hold them. Untested, like everything here.
"""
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
MOST_LAYERS, HOLE = 8, 8.0


def _roark(ratio):
    for (r0, b0, a0), (r1, b1, a1) in zip(ROARK, ROARK[1:]):
        if ratio <= r1:
            f = (ratio - r0) / (r1 - r0)
            return b0 + f * (b1 - b0), a0 + f * (a1 - a0)


def _seams(whole, most):
    """where the joints of one layer go: most[layer] is its longest tile this way. Layer by layer each takes the place farthest from all joints before it; the best of several beginnings. -> ([[x, ...]], the
    least distance between joints of any two layers)"""
    ways = []
    for m in most:
        k = max(1, math.ceil(whole / m - 1e-9)) - 1               # joints this layer needs, and by how much its pattern may be moved
        slack = (k + 1) * m - whole
        ways.append([[m - slack * c / 40.0 + i * m for i in range(k)] for c in range(41)] if k else [[]])
    best = (-1.0, None)
    for first in range(0, len(ways[0]), 4):
        out, least = [ways[0][first]], whole
        for w in ways[1:]:
            gap = lambda q: min((abs(x - y) for x in q for p in out for y in p), default=whole)
            q = max(w, key=gap)
            least = min(least, gap(q))
            out.append(q)
        if least > best[0]:
            best = (least, out)
    return best[1], best[0]


def _tiles(o, n, room):
    """layers of tiles, two ways by turns: the bed's long side across the bench, or along its depth -> ([[(x0, x1, y0, y1)]], least distance between joints)"""
    turn = [(room[0], room[1]) if j % 2 == 0 else (room[1], room[0]) for j in range(n)]
    xs, a = _seams(o['wide_mm'], [t[0] for t in turn])
    ys, b = _seams(o['deep_mm'], [t[1] for t in turn])
    out = []
    for p, q in zip(xs, ys):
        cx, cy = [0.0] + p + [o['wide_mm']], [0.0] + q + [o['deep_mm']]
        out.append([(u, v, r, w) for u, v in zip(cx, cx[1:]) for r, w in zip(cy, cy[1:])])
    return out, min(a, b)


def build(order):
    need = {'wide_mm', 'deep_mm', 'bay_mm', 'span_mm', 'press_n', 'patch_mm', 'top_kg', 'sag_mm', 'load_factor', 'grid_mm'}
    if set(order) != need or min(order[k] for k in need - {'grid_mm', 'press_n', 'top_kg'}) <= 0 or min(order['grid_mm'], order['press_n'], order['top_kg']) < 0 or order['load_factor'] < 1:
        raise ValueError('bench_top: an order states %s' % ', '.join(sorted(need)))
    o, k = order, PC.KNOBS
    t, plies = k['stock']['thick']
    room = (k['bed_mm'][0] - 2 * k['edge_mm'], k['bed_mm'][1] - 2 * k['edge_mm'])
    short_, long_ = sorted((o['bay_mm'], o['span_mm']))
    beta, alpha = _roark(long_ / short_)
    e = (9844.0 + 7656.0) / 2.0                                    # its layers turn by turns: the mean of both ways in the plane of the sheet (table 3-2)
    last = ''
    for n in range(3, MOST_LAYERS + 1):
        tiles, stagger = _tiles(o, n, room)
        h = (n - 1) * t
        r = max(o['patch_mm'] / 2.0, 0.325 * h)
        f = o['load_factor']
        press = 3.0 * f * o['press_n'] / (2.0 * math.pi * h ** 2) * (1.3 * math.log(2.0 * short_ / (math.pi * r)) + beta)
        q = o['top_kg'] * G / (o['wide_mm'] * o['deep_mm'])
        lies = f * 6.0 * q * short_ ** 2 / 8.0 / h ** 2               # as a strip over the shorter way: on the safe side
        sag = alpha * o['press_n'] * short_ ** 2 / (e * h ** 3) + (1 + PC.SAGS_ON) * 5.0 * q * short_ ** 4 / (384.0 * e * h ** 3 / 12.0)
        lap = PC.PLIES[plies]['between'] * SHORT * stagger / t
        allow = min(lap, 22.8 * SHORT, 32.8 * SHORT)                   # pressed and pulled across the grain, the weaker way
        why = [w for w, x in (('bears %.1f MPa, %.1f allowed' % (press + lies, allow), press + lies > allow), ('bears %.1f MPa for years, %.1f allowed' % (lies, allow * PC.LASTS / PC.SHORT_LASTS), lies > allow * PC.LASTS / PC.SHORT_LASTS),
                              ('gives %.2f mm, %.2f allowed' % (sag, o['sag_mm']), sag > o['sag_mm'])) if x]
        if why:
            last = '%d layers: %s' % (n, '; '.join(why))
            continue
        holes = []
        if o['grid_mm']:
            c = [[(s - (m - 1) * o['grid_mm']) / 2.0 + i * o['grid_mm'] for i in range(m)] for s, m in ((v, int((v - 30.0) // o['grid_mm']) + 1) for v in (o['wide_mm'], o['deep_mm']))]
            holes = [(x - HOLE / 2.0, x + HOLE / 2.0, y - HOLE / 2.0, y + HOLE / 2.0) for x in c[0] for y in c[1]]
        pieces = []
        for j, layer in enumerate(tiles):
            for i, q_ in enumerate(layer):
                mine = [v for v in holes if v[1] > q_[0] and v[0] < q_[1] and v[3] > q_[2] and v[2] < q_[3]]
                pieces.append(W._piece('top, layer %d, tile %d' % (j + 1, i + 1), 'top', 'thick', t, 'xy', j * t, 'x' if j % 2 == 0 else 'y', [q_], mine))
        sheets, bad = PC.blanks(pieces, k)
        bed = k['bed_mm'][0] * k['bed_mm'][1] * 1e-6
        return dict(fits=not bad, why_not=bad, layers=n, thick_mm=n * t, stagger_mm=stagger, pieces=pieces, sheets=sheets, sheets_used={t: dict(count=len(sheets), m2=len(sheets) * bed)}, holes=len(holes),
                    kg=sum(p['area_mm2'] for p in pieces) * t * PC.DENSITY * 1e-9, checks=dict(mpa=press + lies, allow=allow, sag_mm=sag, sag_allow=o['sag_mm']), thinner=last,
                    not_checked=['a blow, a dropped machine', 'a press right at an edge that stands out over the frame', 'how evenly so many layers are pressed: larger than our sheet press, so by weights or clamps', 'what a threaded insert holds, and the tilting of an arm bolted to it'])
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
