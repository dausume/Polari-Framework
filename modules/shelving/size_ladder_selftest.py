"""Selftest of shelving.custom.size_ladder (some 25 s).  From modules/: PYTHONPATH=.:.. python3 -m shelving.size_ladder_selftest"""
import json
import math
import sys

from shelving.custom import case_studies as C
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
near = [(f, n, base[f]['least'], case[n]['times'][case[n]['first']]) for f, n in (('aluminium sheet', 'case-shelf-aluminium-bent'), ('steel sheet', 'case-shelf-steel-bent'), ('T-slot aluminium', 'case-shelf-t-slot-metal'), ('steel angle', 'case-shelf-angle-metal'))]
check('IT STARTS FROM THE SMALL SHELVES: at 82 x 69 on 2 levels the same limits as the case studies', all(abs(a / b - 1) < 0.02 for _, _, a, b in near), near)
sag = [L.point('aluminium sheet', w, 69.0, 2, 1.0)['times']['sag of a drawer floor'] for w in (100.0, 200.0)]
check('BY HAND: a floor twice as wide sags sixteen times as far: %.3f against %.3f' % tuple(sag), abs(sag[0] / sag[1] - 16.0) < 0.05)
t2 = [L.point('aluminium sheet', 200.0, 69.0, 2, t)['times']['sag of a drawer floor'] for t in (1.0, 2.0)]
check('and twice as thick an eighth', abs(t2[1] / t2[0] - 8.0) < 0.05)
al = L.ladder('aluminium sheet')
w, d, h = (L.turns(al[k]) for k in ('wider', 'deeper', 'higher'))
check('WHERE THE LIMIT CHANGES: bent aluminium grown wider goes from the ledge to the sag of its floors, deeper stays with the ledge, higher goes to the foot', [c[1] for c in w['changes']] == ['the ledge a drawer hangs on', 'sag of a drawer floor']
      and len(d['changes']) == 1 and h['changes'][-1][1] == 'bending of the foot', (w, d, h))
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
check('a push at the top tips it: half its width over its height times its weight', abs(Y.topples(2.0, 200.0, 500.0) - 2.0 * 9.80665 * 0.2) < 1e-9)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
