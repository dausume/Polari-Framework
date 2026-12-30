"""Selftest of shelving.custom.printed_unit_kit.  From modules/: PYTHONPATH=.:.. python3 -m shelving.printed_unit_kit_selftest"""
import sys

from shelving.custom import printed_unit as P
from shelving.custom import printed_unit_build as B
from shelving.custom import printed_unit_kit as K

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


u, w = P.unit(**P.FIRST), P.FIRST_SCREW
c = K.contents(u, w)
plan = B.steps(u, w)
check('THE KIT HOLDS WHAT THE PLAN TAKES, no more and no less: %s' % ', '.join('%d %s' % (q['count'], q['part']) for q in c), K.missing(plan, u, w) == {} and sum(q['count'] for q in c) == 63
      and K.missing([q for q in plan if q['kind'] != 'nut'], u, w) == {'nut': (0, 24)} and K.missing(B.steps(P.unit(**P.FRAMED), P.FRAMED_SCREW), P.unit(**P.FRAMED), P.FRAMED_SCREW) == {})
GAP, CORE, VORON = 10.0, (246, 216, 270), (116, 116, 115)          # a finger tip 6 thick and 2 of air a side; the printers less their margins (printed_unit_tools_selftest)
things = [('%s %d' % (q['part'], k + 1), q['print_mm']) for q in c for k in range(q['count'])]
pl, vo = K.plates(things, CORE, GAP), K.plates(things, VORON, GAP)


def sound(sheets, bed):
    names = [t[0] for s in sheets for t in s]
    apart = all(a[1] + a[3] + GAP <= b[1] + 1e-6 or b[1] + b[3] + GAP <= a[1] + 1e-6 or a[2] + a[4] + GAP <= b[2] + 1e-6 or b[2] + b[4] + GAP <= a[2] + 1e-6
                for s in sheets for i, a in enumerate(s) for b in s[i + 1:])
    return sorted(names) == sorted(n for n, _ in things) and apart and all(t[1] + t[3] <= bed[0] + 1e-6 and t[2] + t[4] <= bed[1] + 1e-6 for s in sheets for t in s)


check('ALL OF IT IN %d PLATES on the Prusa CORE One, %d on the Voron 0.2, %g mm left between any two things for a robot\'s finger tips; a plain packing rule, fewer may be possible' % (len(pl), len(vo), GAP),
      sound(pl, CORE) and sound(vo, VORON) and len(pl) < len(vo), (len(pl), len(vo)))
check('a thing too large for the printer is refused', 'does not fit' in bad(lambda: K.plates([('x', (300, 10, 10))], CORE, GAP)))
b = K.bins(u, w, 10.0)
for q in b:
    print('  %-15s inside %.0f x %.0f x %.0f mm  %s' % (q['name'], *q['inside_mm'], ', '.join('%d %s' % (k, p) for p, k in q['holds'])))
held = {}
for q in b:
    for p, k in q['holds']:
        held[p] = held.get(p, 0) + k
large = [q['name'] for q in b if not (max(q['inside_mm'][:2]) + 6 <= CORE[0] and min(q['inside_mm'][:2]) + 6 <= CORE[1])]
check('EVERYTHING HAS ITS PLACE IN %d BINS; too long for one print on the CORE One: %s' % (len(b), ', '.join(large) or 'none'), held == {q['part']: q['count'] for q in c}, held)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
