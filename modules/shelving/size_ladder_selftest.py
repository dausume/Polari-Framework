"""Selftest of shelving.custom.size_ladder (some 25 s).  From modules/: PYTHONPATH=.:.. python3 -m shelving.size_ladder_selftest"""
import json
import math
import sys

from shelving.custom import case_studies as C
from shelving.custom import floors as FL
from shelving.custom import size_ladder as L
from shelving.custom import sway as Y
from shelving.custom.structural_size_points import SIZE_POINTS

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


rows = L.rows()
check('THE STORED POINTS ARE THE COMPUTED ONES: %d, every name once; if this fails, write custom.structural_size_points anew' % len(rows), rows == SIZE_POINTS and len({r['name'] for r in rows}) == len(rows),
      [(a['name'], [k for k in a if a[k] != b.get(k)]) for a, b in zip(rows, SIZE_POINTS) if a != b][:4])
case = {r['name']: C.capacity(json.loads(r['predicted_json']), json.loads(r['size_mm_json']), r['material_ref'], '') for r in C.case_rows() if json.loads(r['predicted_json'])}
base = {f: L.point(f, 82.4, 69.0, 2, L.STOCKS[f][0]) for f in L.FAMILIES}
near = [(f, n, min(v for k, v in base[f]['times'].items() if 'printed floor' not in k), case[n]['times'][case[n]['first']]) for f, n in (('aluminium sheet', 'case-shelf-aluminium-bent'), ('steel sheet', 'case-shelf-steel-bent'), ('T-slot aluminium', 'case-shelf-t-slot-metal'), ('steel angle', 'case-shelf-angle-metal'))]
check('IT STARTS FROM THE SMALL SHELVES: at 82 x 69 on 2 levels the same limits as the case studies, which leave the stiffness of a printed floor open', all(abs(a / b - 1) < 0.02 for _, _, a, b in near), near)
E, NU = 70000.0, 0.3
stiff = E / 12.0 / (1 - NU ** 2)
tab = [(r, FL.plate(1e-3, 100.0 * r, 100.0, 1.0, E, E, NU)) for r in (1.0, 1.5, 2.0)]
check('A FLOOR HELD ALL ROUND, against the tables (Timoshenko, plates simply supported, nu 0.3): sag 0.00406, 0.00772, 0.01013 of q b4 / D, moment 0.0479, 0.0812, 0.1017 of q b2 for sides 1, 1.5 and 2 to 1',
      all(abs(p['sag'] * stiff / 1e5 - a) < 2e-5 and abs(p['mpa_b'] / 6.0 / 10.0 - m) < 2e-4 for (_, p), a, m in zip(tab, (0.00406, 0.00772, 0.01013), (0.0479, 0.0812, 0.1017))), tab)
long_ = FL.plate(1e-3, 1e4, 100.0, 1.0, E, E, 0.0)['sag'] / (5e-3 * 1e8 / (384.0 * E / 12.0))
check('a very long one is the strip the small shelves were reckoned with, laid the SHORT way: %.3f of it' % long_, 0.95 < long_ < 1.01)
rb = FL.ribs(1e-3, 100.0, 1.0, 2.0, 10.0, 50.0, E)
c_ = (50 * 0.5 + 20 * 6.0) / 70.0
i_ = 50 / 12.0 + 50 * (c_ - 0.5) ** 2 + 2 * 1000 / 12.0 + 20 * (6.0 - c_) ** 2
check('RIBS BY HAND: 10 x 2 every 50 under a floor of 1: %.0f mm4, stress %.2f MPa' % (i_, rb['mpa']), abs(rb['mpa'] - 0.05 * 1e4 / 8.0 * (11.0 - c_) / i_) < 1e-9)
wide_ = {(f, v): L.step(f, v, 69.0, 2) for f, v in (('plywood', 500.0), ('plywood', 600.0), ('aluminium sheet', 600.0))}
check('WIDE SHELVES HOLD, for their floors span the short way: plywood to 500 with ribs, bent aluminium to 600 without; plywood at 600 fails by the glue of its runners', wide_['plywood', 500.0]['fitted']['rib'] and wide_['aluminium sheet', 600.0]['fitted']['rib'] is None
      and wide_['plywood', 600.0]['fitted'] is None and 'glue of a runner' in wide_['plywood', 600.0]['why'], {k: v['why'] for k, v in wide_.items()})
al = L.ladder('aluminium sheet')
w, d, h = (L.turns(al[k]) for k in ('wider', 'deeper', 'higher'))
check('WHERE THE LIMIT CHANGES: bent aluminium grown wider stays with the ledge its drawers hang on, deeper stays with the ledge up to 400 mm and goes to the foot at 500, higher goes to the foot', [c[1] for c in w['changes']] == ['the ledge a drawer hangs on']
      and [c[:2] for c in d['changes']] == [(69.0, 'the ledge a drawer hangs on'), (500.0, 'bending of the foot')] and h['changes'][-1][1] == 'bending of the foot', (w, d, h))
check('every shelf that is said to hold stands 2.5 times over and allows its planned load; one that does not says by what', all(q['stands'] >= 2.5 - 1e-9 and (q['least'] is None or q['least'] >= 1.0) if q['ok'] else q['why']
      for v in al.values() for r in v for q in (r['stretched'], r['fitted']) if q))
check('what nobody has measured is told with what is asked of it, never taken as good', all(r['unknown_text'] or r['family'] == 'steel wire' for r in rows))
col = lambda beams, corner=None: dict(e=200000.0, h=[1000.0 * j / 6 for j in range(7)], lines=[dict(x=100.0 * k, i=100.0, n=[0.0] * 6 + [1.0]) for k in range(2)], beams=beams, corner=corner)
beam = lambda j: dict(level=j, i=1e9, joints=1)
euler = math.pi ** 2 * 200000.0 * 100.0 / 1e6
held, foot_free = Y.buckles(col([beam(0), beam(6)])) / euler, Y.buckles(col([beam(6)])) / euler
check('LEANING OVER, BY HAND: a post held stiff at both ends that may shift bears Euler\'s load, %.4f of it, one that turns freely below a quarter, %.4f' % (held, foot_free), abs(held - 1) < 1e-3 and abs(foot_free - 0.25) < 1e-3)
loose = Y.buckles(col([beam(0), beam(6)], corner=1e-6))
need_ = Y.corner_needed(dict(col([beam(0), beam(6)]), lines=[dict(x=100.0 * k, i=100.0, n=[0.0] * 6 + [euler / 20.0]) for k in range(2)]))
check('corners that turn freely hold nothing: %.1e; for ten times a twentieth of Euler\'s load each needs %.0f N m a radian, and with that it bears ten' % (loose / euler, need_),
      loose / euler < 1e-3 and abs(Y.buckles(dict(col([beam(0), beam(6)], corner=need_), lines=[dict(x=100.0 * k, i=100.0, n=[0.0] * 6 + [euler / 20.0]) for k in range(2)])) - 10.0) < 0.05)
lean_ = {(f, v): next(x for k, x in L.point(f, 82.4, 69.0, v, L.STOCKS[f][0])['times'].items() if k.startswith('leaning')) for f in ('steel wire', 'steel angle', 'T-slot aluminium') for v in (2, 4, 8)}
check('TALL FRAMES WITHOUT A BACK: wire of 3 mm falls short of the tenfold margin from 4 levels, angles at 8; bars do not, if their corners hold', lean_['steel wire', 8] < 0.2 and lean_['steel wire', 4] < 1 < lean_['steel wire', 2]
      and lean_['steel angle', 8] < 1 < lean_['steel angle', 4] and lean_['T-slot aluminium', 8] > 100, lean_)
pf = {w: next(x for k, x in L.point('T-slot aluminium', w, 69.0, 2, 20.0)['times'].items() if k.startswith('sag of the printed floor')) for w in (300.0, 400.0)}
no_ = L.step('T-slot aluminium', 500.0, 69.0, 2)
check('PRINTED DRAWERS: PLA as stiff as sold sags too far from 400 mm on without ribs (%.2f, at 300 %.2f), from 500 also with them, for its thin walls give way' % (pf[400.0], pf[300.0]), pf[400.0] < 1 < pf[300.0] and no_['fitted'] is None, pf)
check('a push at the top tips it: half its width over its height times its weight', abs(Y.topples(2.0, 200.0, 500.0) - 2.0 * 9.80665 * 0.2) < 1e-9)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
