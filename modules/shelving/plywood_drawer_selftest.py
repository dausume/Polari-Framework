"""Selftest of shelving.custom.plywood_drawer.  From modules/: PYTHONPATH=.:.. python3 -m shelving.plywood_drawer_selftest"""
import sys

from shelving.custom import plywood_drawer as D
from shelving.custom import printed_unit as P

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


u, s = P.unit(**P.FIRST), P.sizes(P.unit(**P.FIRST))
T = 3.0
n, f = D.net(u, T), D.folded(u, T)
shoelace = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(n['outline'], n['outline'][1:] + n['outline'][:1]))) / 2.0
print('  flat %.0f x %.0f mm, %.0f cm2 of sheet, inside %.1f x %.1f x %.1f mm' % (*n['size_mm'], n['area_mm2'] / 100, *n['inside_mm']))
check('ONE PIECE: the outline encloses exactly its five panels and none lies on another', abs(shoelace - n['area_mm2']) < 1e-6 and all(
    a[1] <= b[0] + 1e-9 or b[1] <= a[0] + 1e-9 or a[3] <= b[2] + 1e-9 or b[3] <= a[2] + 1e-9 for i, a in enumerate(n['panels'].values()) for b in list(n['panels'].values())[i + 1:]), shoelace)


def fold(name, x, y):
    """a point of the flat outer face, turned up 90 degrees about its fold"""
    w, l = s['box_w'], s['box_l']
    return {'floor': (x, y, 0.0), 'front': (x, 0.0, -y), 'rear wall': (x, l, y - l), 'side left': (0.0, y, -x), 'side right': (w, y, x - w)}[name]


def span(name):
    a, b, c, d = n['panels'][name]
    pts = [fold(name, x, y) for x in (a, b) for y in (c, d)]
    return [(min(p[k] for p in pts), max(p[k] for p in pts)) for k in range(3)]


right = all(abs(min(q[2 * k], q[2 * k + 1], key=lambda v: abs(v - lo)) - lo) < 1e-9 and abs(min(q[2 * k], q[2 * k + 1], key=lambda v: abs(v - hi)) - hi) < 1e-9 for name, q in f.items() for k, (lo, hi) in enumerate(span(name)))
outer = [max(q[2 * k + 1] for q in f.values()) - min(q[2 * k] for q in f.values()) for k in range(3)]
check('FOLDED UP IT IS THE PRINTED DRAWER OUTSIDE, %.1f x %.1f x %.1f mm, so the rails stay' % tuple(outer), right and all(abs(a - b) < 1e-9 for a, b in zip(outer, (s['box_w'], s['drawer_l'], s['box_h']))), outer)
m, wood, strip = P.masses(u)['drawer'], n['area_mm2'] * T * 1e-9, D.runners(u)['volume_mm3'] * P.PLA_KG_M3 * 1e-9
check('PLASTIC: %.0f g of PLA a drawer becomes %.0f g for its two runners; the sheet weighs %.0f g for each 1000 kg/m3' % (1000 * m, 1000 * strip, 1e6 * wood), strip < 0.3 * m)
d = D.demands(u, T)
check('WHAT IT MUST BEAR, full of steel and right out: floor %.1f MPa, sides %.2f MPa, fold %.2f N on each mm, a runner %.0f N; the floor needs a modulus of %.0f MPa across its outer grain to sag no more than %.1f mm'
      % (d['floor_bending_mpa'], d['side_bending_mpa'], d['fold_n_per_mm'], d['runner_glue_n'], d['floor_e_needed_mpa'], P.sag_limit(u)), d['floor_sag_mm'] is None
      and abs(D.demands(u, T, d['floor_e_needed_mpa'])['floor_sag_mm'] - P.sag_limit(u)) < 1e-9 and D.demands(u, 4.0)['floor_bending_mpa'] < d['floor_bending_mpa'], d)
from shelving.custom import plywood_unit as W  # noqa: E402
un = W.design(dict(W.FIRST))
w2, size = un['u'], D.net(un['u'], W.FIRST['drawer_t'])['size_mm']
g2 = D.folded(w2, W.FIRST['drawer_t'])
box = [max(q[2 * k + 1] for q in g2.values()) - min(q[2 * k] for q in g2.values()) for k in range(3)]
check('IT GOES INTO THE PLYWOOD SHELF in place of the finger-jointed one: same outside; its blank, %.0f x %.0f mm, with a 6 mm cutter all round goes on the Milo V2.0 (348 x 210), not on the V1.5 (340 x 160)' % size,
      all(abs(a - b) < 1e-9 for a, b in zip(box, un['box'])) and size[0] + 12 <= 348 and size[1] + 12 <= 210 and min(size) + 12 > 160, (size, box))
v = D.v_cuts(u, T)
on = lambda p: any(min(a[0], b[0]) - 1e-9 <= p[0] <= max(a[0], b[0]) + 1e-9 and min(a[1], b[1]) - 1e-9 <= p[1] <= max(a[1], b[1]) + 1e-9 for a, b in zip(n['outline'], n['outline'][1:] + n['outline'][:1]))
check('the V bit runs along 4 folds and 4 mitres, the mitres on the outline; all of them are in the drawing', len(v) == 8 and all(on(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)) == name.startswith('mitre') for name, a, b in v)
      and D.dxf(u, T).split('\n').count('LINE') == 8 and D.strip(T, 50, 65).split('\n').count('LINE') == 1, v)
try:
    D.net(u, 0.0)
    no = False
except ValueError:
    no = True
check('no sheet, no drawer', no)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
