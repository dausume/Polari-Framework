"""Selftest of shelving.custom.printed_unit_build: the plan by which a robot builds the printed unit. The ways themselves are checked on solids by
custom/freecad/printed_unit_steps.py in the CAD container.  From modules/: PYTHONPATH=.:.. python3 -m shelving.printed_unit_build_selftest"""
import collections
import sys

from shelving.custom import printed_unit as P
from shelving.custom import printed_unit_build as B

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
plan = B.in_order(B.steps(u, w))
n = collections.Counter(q['kind'] for q in plan)
parts = sum(c for c, _ in P.parts(u).values())
check('THE WHOLE UNIT IN %d STEPS: %d nuts, %d parts, %d screws, tipped up once at the end; every part of the unit is placed' % (len(plan), n['nut'], n['place'], n['drive']),
      n['nut'] == n['drive'] == 24 and n['push'] == 2 and n['place'] == parts == 15 and n['tip'] == 1 and plan[-1]['kind'] == 'tip', n)
nuts = {tuple(round(v, 3) for v in q['at'][:2]): q for q in plan if q['kind'] == 'nut'}
drives = [q for q in plan if q['kind'] == 'drive']
check('every screw meets a nut on its own line, and none is driven beyond 0.75 of what it bears (%g of 0.20 N m)' % w['tighten_nm'], all(tuple(round(v, 3) for v in q['at'][:2]) in nuts for q in drives)
      and all(q['torque_nm'] <= 0.75 * 0.20 + 1e-9 for q in drives))
up = [B.to_build(q['way'])[2] for q in plan if q['kind'] == 'place' and q['part'].split()[0] in ('side', 'middle', 'drawer')]
level = [B.to_build(q['way'])[2] for q in drives]
check('NOTHING IS TURNED OVER: on its face, uprights and drawers go straight down, all screws are driven level, from the two ends', set(up) == {-1} and set(abs(v) for v in level) == {0}
      and {B.to_build(q['way'])[1] for q in drives} == {1, -1}, (up, level))
back = [q for q in plan if q['part'].startswith('drawer')] + [q for q in plan if not q['part'].startswith('drawer')]
check('a plan whose steps come before what they need is refused', 'comes before' in bad(lambda: B.in_order(back)))
a = B.arms(u, w)
check('WHO CAN LIFT IT, as the makers state: not the SO-101 (%s), nor the SO-ARM-102 the middle; PAROL6 and OpenArm all of it' % ', '.join(a['handler-so-101']['cannot_lift']), 'middle' in a['handler-so-101']['cannot_lift']
      and a['handler-so-arm-102']['cannot_lift'] == ['middle'] and a['handler-parol6-ssg48']['cannot_lift'] == a['handler-openarm']['cannot_lift'] == [] and a['handler-koch-v1-1']['cannot_lift'] is None, a)
tw = {q['part']: B.twist_kg_mm(u, q) for q in plan if q['kind'] == 'place'}
most = max(tw, key=tw.get)
check('NO PART TURNS IN THE JAW: the worst, %s, has %.1f kg mm of the 9.9 that econ\'s finger tips bear (0.45 kg, 22 mm; computed, friction 0.5 assumed)' % (most, tw[most]), tw[most] < 9.9 and tw['middle 1'] < 0.1, tw)
old = P.unit(**P.FRAMED)
check('the framed shelf makes a plan too: %d steps' % len(B.in_order(B.steps(old, P.FRAMED_SCREW))), len(B.steps(old, P.FRAMED_SCREW)) == 36 + 36 + 4 + 6 + 6 + 3 + 3 + 3 + 1)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
