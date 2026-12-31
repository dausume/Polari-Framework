"""Selftest of shelving.custom.printed_unit_kit.  From modules/: PYTHONPATH=.:.. python3 -m shelving.printed_unit_kit_selftest"""
import importlib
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
PP = importlib.import_module('printing_suite.custom.plate_plan')


def sound(sheets, want, bed):
    apart = all(a['x'] + a['size'][0] + GAP <= b['x'] + 1e-6 or b['x'] + b['size'][0] + GAP <= a['x'] + 1e-6 or a['y'] + a['size'][1] + GAP <= b['y'] + 1e-6 or b['y'] + b['size'][1] + GAP <= a['y'] + 1e-6
                for s in sheets for i, a in enumerate(s) for b in s[i + 1:])
    return sorted(o['name'] for s in sheets for o in s) == sorted(t['name'] for t in want) and apart and all(o['x'] + o['size'][0] <= bed[0] + 1e-6 and o['y'] + o['size'][1] <= bed[1] + 1e-6 and o['size'][2] <= bed[2] for s in sheets for o in s)


flat = [dict(t, ways=t['ways'][:1]) for t in K.things(u, w, 1)]
table, tried = {}, {}
for printer, bed in (('Voron 0.2', VORON), ('CORE One', CORE)):
    table[printer] = [PP.plan(flat, bed, GAP, 60, 1, 'fill the plate'), PP.plan(K.things(u, w, 1), bed, GAP, 60, 1, 'fill the plate'), PP.plan(K.things(u, w, 3), bed, GAP, 20, 1, 'fill the plate')]
    a, b, c3 = (len(p) for p in table[printer])
    tried[printer] = PP.plan(K.things(u, w, 1, ('back',)), bed, GAP, 60, 1, 'fill the plate')
    print('  %-10s one kit, all as drawn: %d plates; tops and rear soles allowed on edge: %d (no plan below %d); three kits together: %d, %.1f a kit; one kit, backs on edge too, once tried: %d' % (printer, a, b, PP.least(K.things(u, w, 1), bed, GAP), c3, c3 / 3.0, len(tried[printer])))
check('PACKED BY ITSELF onto few prints, %g mm between things for a robot\'s finger tips; standing tops and rear soles on edge saves plates, printing for several kits at once saves more' % GAP,
      all(sound(p, t, b) for (n, b) in (('Voron 0.2', VORON), ('CORE One', CORE)) for p, t in zip(table[n], (flat, K.things(u, w, 1), K.things(u, w, 3))))
      and all(len(t[1]) < len(t[0]) and len(t[2]) <= 3 * len(t[1]) and len(t[1]) >= PP.least(K.things(u, w, 1), b, GAP) for t, b in ((table['Voron 0.2'], VORON), (table['CORE One'], CORE))), {k: [len(p) for p in v] for k, v in table.items()})
turned = {o['name'].split(': ')[1].rsplit(' ', 1)[0] for s in tried['Voron 0.2'] for o in s if o['way'] != 'as drawn'}
said = {s: PP.plan(K.things(u, w, 1), VORON, GAP, 20, 1, s) for s in PP.STRATEGIES}
four = PP.plan(K.things(u, w, 1), VORON, GAP, 20, 1, 'fill the plate', most=4)
count = {s: len(p) for s, p in said.items()}
check('HOW TO SHARE PLATES IS CHOSEN BY NAME, one kit on the Voron 0.2: %s; with at most 4 things a plate %d' % (', '.join('%s %d' % x for x in count.items()), len(four)),
      all(sound(p, K.things(u, w, 1), VORON) for p in list(said.values()) + [four]) and count['one part a plate'] == 63 > count['same parts together'] >= count['fill the plate']
      and all(len({o['name'].split(': ')[1].rsplit(' ', 1)[0] for o in p}) == 1 for p in said['same parts together']) and max(len(p) for p in four) <= 4
      and 'no strategy' in bad(lambda: PP.plan(K.things(u, w, 1), VORON, GAP, 1, 1, 'best')) and 'needs the kind' in bad(lambda: PP.plan([dict(name='a', ways=[dict(way='x', size_mm=(5, 5, 5))])], VORON, GAP, 1, 1, 'same parts together')), count)
ways = {o['name'].split(': ')[1].rsplit(' ', 1)[0]: o['way'] for s in table['Voron 0.2'][1] for o in s}
check('NO PART THAT CARRIES THE LOAD IS TURNED: sides, middle, front soles, drawers and screws lie as the strength figures ask; the thin backs lie flat until one has been tried on edge', turned <= {'top', 'rear sole', 'back'} and ways['back'] == 'as drawn' and all(ways[p] == 'as drawn' for p in ('side', 'middle', 'front sole', 'drawer', 'screw', 'nut')), ways)
two = PP.plan([dict(name='a', ways=[dict(way='x', size_mm=(20, 20, 5))], with_='red'), dict(name='b', ways=[dict(way='x', size_mm=(20, 20, 5))], with_='white')], VORON, GAP, 3, 1, 'fill the plate')
check('two filaments do not share a plate; a thing too large is refused; without print hours none are made up', len(two) == 2 and 'does not fit' in bad(lambda: PP.plan([dict(name='x', ways=[dict(way='x', size_mm=(300, 10, 10))])], CORE, GAP, 1, 1, 'fill the plate'))
      and PP.worth(two, 1800, {})['print_h'] is None and PP.worth(two, 1800, {'a': 1.0, 'b': 2.0}) == dict(plates=2, changes_h=1.0, print_h=3.0, most_lost_h=2.0))
for title, unit_, screw_ in (('two by two', u, w), ('framed six-drawer', P.unit(**P.FRAMED), P.FRAMED_SCREW)):
    b, want = K.bins(unit_, screw_, 10.0, VORON, 2.4), {q['part']: q['count'] for q in K.contents(unit_, screw_)}
    held = {}
    for q in b:
        for p, k in q['holds']:
            held[p] = held.get(p, 0) + k
        if unit_ is u:
            print('  %-10s %-5s %.0f x %.0f x %.0f mm  %s' % (q['name'], q['kind'], *q['outer_mm'], ', '.join('%d %s' % (k, p) for p, k in q['holds'])))
    check('EVERYTHING HAS ITS PLACE, %s: %d bins, each one print on the CORE One and on the Voron 0.2 alike' % (title, len(b)), held == want and all(max(q['outer_mm'][:2]) <= 116 and q['outer_mm'][2] <= 115 for q in b), held)
drawn = K.solids(u, w, 10.0, VORON, 2.4, 0.3)
low = [(t, q['outer'][5]) for q in drawn if q['kind'] == 'comb' for n, t in q['things'] if n == 'rear sole']
check('A LOW PART STANDS IN A SHALLOW SLOT: the rear soles, 28.8 high, look 15 mm out of theirs, enough for finger tips; every part of the kit but screws and nuts has its drawn place',
      len(low) == 2 and all(abs(t[5] - top - K.FREE) < 1e-6 for t, top in low) and sorted(n for q in drawn for n, _ in q['things']) == sorted(q['part'] for q in c for _ in range(q['count']) if q['part'] not in ('screw', 'nut')), low)
own = {n: len(PP.plan([dict(name=q['name'], ways=[dict(way='as drawn', size_mm=(q['outer'][1], q['outer'][3], max([q['outer'][5]] + [p[3] for p in q['pegs']])))], with_='PLA') for q in drawn], b, GAP, 60, 1, 'fill the plate')) for n, b in (('Voron 0.2', VORON), ('CORE One', CORE))}
check('the bins themselves are %d plates on the Voron 0.2 and %d on the CORE One, once for a kit that comes back to be filled again' % (own['Voron 0.2'], own['CORE One']), 0 < own['CORE One'] < own['Voron 0.2'] <= len(drawn), own)
back = {q['name']: dict(sound=True) for q in drawn}
new, again = K.refill(u, w, drawn, {}), K.refill(u, w, drawn, back)
hurt = K.refill(u, w, drawn, dict(back, **{'tops': dict(sound=False), 'screws 1': dict(sound=True, left={'screw': 3})}))
check('A KIT IS USED AGAIN: a new one needs its %d bins once, one that came back sound needs none and only the shelf\'s own %d parts; a broken bin alone is printed again, screws left over are counted'
      % (len(new['once']), sum(again['per_shelf'].values())), len(new['once']) == 8 and new['per_shelf'] == again['per_shelf'] and again['once'] == [] and sum(again['per_shelf'].values()) == 63
      and hurt['once'] == ['tops'] and hurt['per_shelf']['screw'] == 21 and 'whether it is sound' in bad(lambda: K.refill(u, w, drawn, {'tops': {}})) and 'no such bin' in bad(lambda: K.refill(u, w, drawn, {'x': dict(sound=True)})), (new, again, hurt))
check('a printer too small for a bin is said', 'does not fit' in bad(lambda: K.bins(u, w, 10.0, (116, 80, 115), 2.4)))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
