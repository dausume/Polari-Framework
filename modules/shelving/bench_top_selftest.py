"""Selftest of shelving.custom.bench_top.  From modules/: PYTHONPATH=.:.. python3 -m shelving.bench_top_selftest"""
import itertools
import json
import math
import sys

from shelving.custom import bench_frame as F
from shelving.custom import bench_top as T
from shelving.custom import plywood_unit as W

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def refused(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


o = lambda **c: dict(dict(wide_mm=976.0, deep_mm=665.0, bay_mm=460.0, span_mm=569.0, press_n=1000.0, patch_mm=100.0, top_kg=80.0, sag_mm=1.0, load_factor=2.0, grid_mm=100.0), **c)
a = T.build(o())
c = a['checks']
print('  %d layers, %.0f mm, %.1f kg, %d tiles on %d sheets, %d holes; %.1f of %.1f MPa, gives %.2f mm; thinner: %s' % (a['layers'], a['thick_mm'], a['kg'], len(a['pieces']), a['sheets_used'][6.0]['count'], a['holes'], c['mpa'], c['allow'], c['sag_mm'], a['thinner']))
check('THE TOP FITS our laser and bears a person of 1000 N taken twice, giving no more than 1 mm', a['fits'] and c['mpa'] <= c['allow'] and c['sag_mm'] <= 1.0)
cover = [sum((q[1] - q[0]) * (q[3] - q[2]) for q in [p['cells'][i] for i in range(len(p['cells']))]) for p in a['pieces']]
layers = {}
for p in a['pieces']:
    layers.setdefault(p['at'], []).append(p)
full = 976.0 * 665.0 - a['holes'] * T.HOLE ** 2
check('EVERY LAYER IS WHOLE: its tiles cover the top once, holes left out', all(abs(sum(p['area_mm2'] for p in q) - full) < 1.0 for q in layers.values()) and not any(W.clashes(W.boxes(p), W.boxes(q)) for ps in layers.values() for p, q in itertools.combinations(ps, 2)))
seams = []
for at, ps in layers.items():
    box = [(min(x for l in p['loops'] for x, _ in l), min(y for l in p['loops'] for _, y in l)) for p in ps]
    seams.append(({round(x, 3) for x, _ in box if x > 1}, {round(y, 3) for _, y in box if y > 1}))
near = min([abs(u - v) for s, t in itertools.combinations(seams, 2) for ax in (0, 1) for u in s[ax] for v in t[ax]])
check('NO TWO LAYERS ARE CUT AT ONE PLACE: the nearest joints lie %.0f mm apart' % near, near >= a['stagger_mm'] - 0.01 and near > 6.0, seams)
b_, al_ = T._roark(569.0 / 460.0)
h = (a['layers'] - 1) * 6.0
check('by hand, a plate resting on its edges: %.2f mm under 1000 N' % (al_ * 1000 * 460 ** 2 / (8750 * h ** 3)), abs(c['sag_mm'] - al_ * 1000 * 460 ** 2 / (8750 * h ** 3) - 1.8 * 5 * 80 * T.G / (976 * 665) * 460 ** 4 / (384 * 8750 * h ** 3 / 12)) < 1e-9)
check('more load, more layers; what no top holds is refused; so is an order with a word missing', T.build(o(press_n=3000.0))['layers'] > a['layers'] and not T.build(o(press_n=60000.0))['fits'] and refused(lambda: T.build({k: v for k, v in o().items() if k != 'patch_mm'})))
odd = {w: T.build(o(wide_mm=float(w), grid_mm=0.0, top_kg=80.0 * w / 976.0)) for w in range(500, 3000, 65)}
odd.update({w: T.build(o(wide_mm=float(w), grid_mm=0.0, top_kg=80.0 * w / 976.0)) for w in (780, 1170, 1180, 1560, 1770, 1950, 2340, 2360, 2730, 2950)})
thick = {w: x.get('layers') for w, x in odd.items()}


def whole(x, w):
    by = {}
    for p in x['pieces']:
        by.setdefault(p['at'], []).append(p)
    return all(abs(sum(p['area_mm2'] for p in q) - w * 665.0) < 1.0 for q in by.values()) and all(min(max(u for u, _ in l) - min(u for u, _ in l), max(v for _, v in l) - min(v for _, v in l)) > 0 for q in by.values() for p in q for l in p['loops'])


check('NO WIDTH IS LEFT OUT: %d widths from 500 to 2950, also those of just so many tiles, all do with %s layers, every layer whole' % (len(odd), ' or '.join(str(v) for v in sorted(set(thick.values()), key=str))), all(x['fits'] for x in odd.values()) and set(thick.values()) == {4} and all(whole(x, w) for w, x in odd.items()), {w: v for w, v in thick.items() if v != 4})
check('the extra joint is taken only where it is needed: the usual top keeps its %d tiles' % len(a['pieces']), len(a['pieces']) == 20)
gap = dict(x_mm=0.0, y_mm=90.0, wide_mm=320.0, deep_mm=485.0, over_mm=42.0, across_n=580.0)
hl = lambda **c: T.build(o(wide_mm=1350.0, opening=dict(gap, x_mm=500.0, **c)))
z = hl()
lay = {}
for p in z['pieces']:
    lay.setdefault(p['at'], []).append(p)
want = 1350.0 * 665.0 - 320.0 * 485.0 - z['holes'] * T.HOLE ** 2
check('AN OPENING FOR A CRADLE: %d layers, strips of 90 before and behind it bear %.1f MPa and give %.2f mm, its edge %.1f; every layer whole but for it, no piece in two' % (z['layers'], z['opening']['strip_mpa'], z['opening']['strip_gives_mm'], z['opening']['edge_mpa']),
      z['fits'] and all(abs(sum(p['area_mm2'] for p in q) - want) < 1.0 for q in lay.values()) and all(len([1 for l in p['loops'] if W.area(l) > 0]) == 1 for p in z['pieces']), (z.get('why_not'), [sum(p['area_mm2'] for p in q) - want for q in lay.values()]))
check('a wide edge left without a bar under it, a strip too thin, an opening right to the front: refused by name', any('edge' in w for w in T.build(o(press_n=4000.0, wide_mm=1350.0, opening=dict(gap, over_mm=200.0)))['why_not']) and refused(lambda: hl(y_mm=0.0))
      and any('strips' in w for w in hl(y_mm=10.0, deep_mm=645.0, across_n=60000.0)['why_not']))
# ---- corners
j = F.corner(48.0, 8, 172000.0)
check('A CORNER BY HAND: seven faces of 48 x 48 share 172 N m: %.2f MPa in the glue, %.2f allowed' % (j['mpa'], j['allow']), abs(j['mpa'] - 172000.0 * 48 / math.sqrt(2) / (7 * 48 ** 4 / 6.0)) < 1e-9 and abs(j['wood_mpa'] - 172000.0 / (4 * 6 * 48 ** 2 / 6.0)) < 1e-9 and j['ok'] and not F.corner(48.0, 8, 200000.0)['ok'])
t = T.corner_test()
bx = [(p['name'], b) for p in t['pieces'] for b in W.boxes(p)]
vol = sum(p['area_mm2'] * p['t'] for p in t['pieces'])
check('THE CORNER TO TEST: %d strips, none in another, together a whole L; it must hold %.0f kg hung 500 mm out, its %s should give at about %.0f' % (len(t['pieces']), t['load_kg'], t['first'], t['breaks_kg']), not any(W.clashes([p], [q]) for (_, p), (_, q) in itertools.combinations(bx, 2))
      and abs(vol - 48 * 48 * (524 + 476)) < 1e-6 and 0 < t['load_kg'] < t['breaks_kg'])
arm = lambda **c: dict(dict(arm='openarm-own-b7', bolts_mm=200.0, shoulder_mm=100.0, nearest_mm=330.0), **c)
q = T.tilts(arm())
by = 19.2 * T.G * 324.0 + 2.0 * T.G * 648.0 + 193.7 * 648.0 * (1 + 100.0 / 330.0)
check('AN ARM TILTS WHAT IT IS BOLTED TO, by hand: hanging out and jammed %.0f N m, so %.0f N on each of the two bolts of one side, 200 mm apart' % (q['moment_nmm'] / 1000, q['bolt_n']), abs(q['moment_nmm'] - by) < 1e-6 and abs(q['bolt_n'] - by / 400.0) < 1e-9)
rows = {(n, s): T.build(o(arms=[arm(arm=n, bolts_mm=s)])) for n in ('so-arm-102', 'openarm-v2', 'openarm-own-a', 'openarm-own-b7') for s in (100.0, 200.0, 300.0)}
for (n, s), x in rows.items():
    print('  %-15s bolts %.0f apart: %s' % (n, s, '%d layers, %.0f N a bolt, washer %.1f of %.1f MPa' % (x['layers'], x['arms'][0]['bolt_n'], x['arms'][0]['dent_mpa'], x['arms'][0]['dent_allow']) if x['fits'] else x['why_not'][0]))
check('THE FARTHER APART ITS BOLTS THE THINNER THE TOP; the stronger arm needs no less than the weaker', all((rows[n, 300.0].get('layers', 99)) <= rows[n, 200.0].get('layers', 99) <= rows[n, 100.0].get('layers', 99) for n in ('so-arm-102', 'openarm-v2', 'openarm-own-a', 'openarm-own-b7'))
      and all(rows['so-arm-102', s].get('layers', 99) <= rows['openarm-own-b7', s].get('layers', 99) for s in (100.0, 200.0, 300.0)))
check('a washer that would sink in is said by name; an arm we do not hold, or a contact beyond its reach, is refused', any('washer' in w for w in T.build(o(arms=[arm(bolts_mm=30.0)]))['why_not']) and refused(lambda: T.build(o(arms=[arm(arm='x')]))) and refused(lambda: T.build(o(arms=[arm(nearest_mm=900.0)]))))
p = T.top_build(order_json=json.dumps(o()))
check('by name, as JSON', p['ok'] and p['fits'] and p['tiles'] == len(a['pieces']) and json.dumps(p) and not T.top_build(order_json='{}')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
