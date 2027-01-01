"""Selftest of shelving.custom.arm_mounts.  From modules/: PYTHONPATH=.:.. python3 -m shelving.arm_mounts_selftest"""
import json
import math
import sys

from shelving.custom import arm_mounts as M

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


ALL = {'y-': ['standing', 'hanging', 'wall', 'post'], 'y+': ['standing', 'hanging', 'wall', 'post'], 'x-': ['standing', 'wall'], 'x+': ['standing', 'wall']}
o = lambda **c: dict(dict(work_mm=[900.0, 600.0], levels_mm=[0.0, 60.0, 175.0], air_mm=None, arm='openarm-own-b7', shoulders_mm=[414.0, 464.0], allow=ALL, mounts_most=2, on_rail_most=1, jigs=[], side_mm=24.0, plate=None, off_mm=60.0, offset_mm=564.0, carriage_mm=150.0,
                          gap_mm=150.0, span_mm=460.0, nearest_mm=330.0, hold_mm=552.0, across_mm=617.0, shift_mm=0.6, load_factor=2.0, bench_mm=900.0, door_mm=[600.0, 400.0]), **c)
say = lambda q: '%s: %.0f %% (two arms %.0f %%), lifts %.1f kg, weighs %.1f kg, %d sheets%s' % (' + '.join('%s %s %.0f%s' % (m['place'], m['kind'], m['shoulder_mm'], ' x%d' % m['arms'] if m['arms'] > 1 else '') for m in q['mounts']), 100 * q['cover_least'], 100 * q['two_arms_least'], q['lifts_kg'], q['kg'], q['sheets'], ', a wall at %s' % ' '.join(q['walls']) if q['walls'] else '')
econ = {400: (369, 371, 322, 0), 450: (355, 371, 353, 0), 500: (326, 359, 369, 196), 550: (275, 333, 372, 297)}
got = {h: [(M.hand_down('openarm-own-a', h - z) or (0, 0))[1] for z in (0, 60, 175, 351)] for h in econ}
check('REACH: worked out here from the links alone it is econ\'s table to the millimetre, all 16 figures', all(abs(a - b) <= 1.0 for h in econ for a, b in zip(got[h], econ[h])), got)
a = M.build(o())
print('  %d combinations tried, %d clash, %d are good, %d are beaten by none:' % (a['tried'], a['clash'], a['good'], len(a['front'])))
for q in a['front'][:12]:
    print('    ' + say(q))
check('MIXED AS ALLOWED: combinations of two mounts, of different kinds too', any(len({m['kind'] for m in q['mounts']}) == 2 for q in a['front']) and max(len(q['mounts']) for q in a['front']) == 2)
boxes = [b for q in a['front'] for m in q['mounts'] for b in m['boxes']]
free = lambda b: b[0][1] <= 1e-6 or b[0][0] >= 900 - 1e-6 or b[1][1] <= 1e-6 or b[1][0] >= 600 - 1e-6 or b[2][1] <= 1e-6
check('NOTHING BUT THE ARM over the work: every rail and post of every answer (%d) stands beside it or below the top' % len(boxes), all(free(b) for b in boxes), [b for b in boxes if not free(b)][:3])
PL = dict(ALL, top=['plate', 'turning plate'])
tall = lambda **c: o(**dict(dict(allow=PL, air_mm=664.0, offset_mm=150.0, plate=dict(arms_apart_mm=300.0, lift_kg=10.0), on_rail_most=2, shoulders_mm=[414.0]), **c))
t = M.build(tall())
tops = [(q, m) for q in t['front'] for m in q['mounts'] if m['place'] == 'top']
print('  with a plate on an XY gantry at the top, 664 over the bench:')
for q in t['front'][:8]:
    print('    ' + say(q))
check('THE TOP OF THE WORK SPACE: a plate on an XY gantry, all of it above the space or beside it, an arm under it gets at everything', tops and all(q['cover_least'] == 1.0 for q, _ in tops) and all(b[2][0] >= 664 - 1e-6 or free(b) for _, m in tops for b in m['boxes'])
      and all(m['shoulder_mm'] == 514.0 for _, m in tops) and all(q['lifts_kg'] == 10.0 for q, _ in tops))
fixed, turning = (M.mount(tall(plate=dict(arms_apart_mm=600.0, lift_kg=10.0)), 'top', k, 514.0, 2) for k in M.PLATES)
n2 = [bin(m['_two'][0]).count('1') / m['_n'] for m in (fixed, turning)]
check('A PLATE THAT TURNS brings two arms to %.0f %% of the top at once, a fixed one to %.0f' % (100 * n2[1], 100 * n2[0]), n2[1] > n2[0] > 0)
check('it lifts what its hoist does, and a stronger hoist asks for more wood; a plate without a height for the work space is refused, so is one at a side', M.mount(tall(plate=dict(arms_apart_mm=300.0, lift_kg=100.0)), 'top', 'plate', 514.0, 1)['kg'] > M.mount(tall(), 'top', 'plate', 514.0, 1)['kg']
      and refused(lambda: M.build(tall(air_mm=None))) and refused(lambda: M.build(o(allow={'y+': ['plate']}))) and refused(lambda: M.build(tall(allow={'top': ['hanging']}))))
jigs = [dict(name='base', on='bottom', box_mm=[[350, 550], [200, 400], [0, 60]], works_mm=[[400, 250, 60], [500, 350, 60]]), dict(name='side', on='x-', box_mm=[[0, 80], [200, 400], [50, 250]], works_mm=[[60, 340, 175]])]
g = M.build(o(jigs=jigs))
print('  with a jig on the bottom and one on the left side: %d good, missed %s' % (g['good'], g['jigs_missed']))
for q in g['front'][:5]:
    print('    ' + say(q))
reach = lambda m, p: any(abs(p[2] - z) < 1e-9 for z in (60, 175)) and math.hypot(p[0] - min(max(p[0], M._shoulders(o(), m['kind'], m['place'])[0]), M._shoulders(o(), m['kind'], m['place'])[2]), p[1] - min(max(p[1], M._shoulders(o(), m['kind'], m['place'])[1]), M._shoulders(o(), m['kind'], m['place'])[3])) <= M.hand_down('openarm-own-a', m['shoulder_mm'] - p[2])[1]
check('JIGS ON THE BOTTOM AND A SIDE: every answer reaches every working point of both; what cannot is left out and counted', g['fits'] and all(any(reach(m, p) for m in q['mounts']) for q in g['front'] for x in jigs for p in x['works_mm']) and g['jigs_missed'] and g['good'] < a['good'])
check('an arm on the side where a jig\'s panel stands is refused by name', any('panel' in w for m in g['refused'] if m['place'] == 'x-' for w in m['why']) and not any(m['place'] == 'x-' for q in g['front'] for m in q['mounts']))
check('a jig that touches nothing, or stands out of the space, is refused; one in front shuts the person out', refused(lambda: M.build(o(jigs=[dict(jigs[0], on='x+')]))) and refused(lambda: M.build(o(jigs=[dict(jigs[0], box_mm=[[350, 1550], [200, 400], [0, 60]])])))
      and not M.build(o(jigs=[dict(name='front', on='y-', box_mm=[[400, 500], [0, 80], [50, 250]], works_mm=[[450, 60, 175]])]))['fits'])
front = [m for q in a['front'] for m in q['mounts'] if m['place'] == 'y-']
check('A PERSON GETS IN: in front only rails that lie below the top, never a post, a wall or a high rail', front and all(m['kind'] == 'standing' and all(b[2][1] <= 1e-6 for b in m['boxes']) for m in front) and {m['kind'] for m in a['refused'] if m['place'] == 'y-'} >= {'post', 'wall', 'hanging'})
only = M.build(o(allow={'y+': ['wall'], 'x-': ['wall']}, mounts_most=2))
check('THE CONFIGURATION LIMITS IT: with two walls and nothing else there are only wall mounts, and each says how hard its bolts are pulled', only['fits'] and {(m['place'], m['kind']) for q in only['front'] for m in q['mounts']} == {('y+', 'wall'), ('x-', 'wall')} and all(m['told']['wall_pull_n'] > 0 for q in only['front'] for m in q['mounts']))
three = M.build(o(mounts_most=3))
check('more mounts allowed never reach less: %.0f %% with one, %.0f with two, %.0f with three; by two arms at once %.0f, %.0f, %.0f' % tuple(100 * max(q[k] for q in x['front']) for k in ('cover_least', 'two_arms_least') for x in (M.build(o(mounts_most=1)), a, three)),
      max(q['cover_least'] for q in three['front']) >= max(q['cover_least'] for q in a['front']) and max(q['two_arms_least'] for q in three['front']) >= max(q['two_arms_least'] for q in a['front']))
one = M.mount(o(), 'y+', 'wall', 414.0, 1)
n = sum(1 for i in range(36) for j in range(24) if all(math.hypot((i + .5) * 25 - 450, 660 - (j + .5) * 25) <= M.hand_down('openarm-own-a', 414 - z)[1] for z in (0.0,)))
check('COUNTED BY HAND: from the wall at the rear %d of 864 points of the top' % n, bin(one['_bits'][0]).count('1') == n and one['_n'] == 864)
m1, m2 = M.mount(o(), 'y+', 'standing', 414.0, 1), M.mount(o(), 'y+', 'standing', 414.0, 2)
check('TWO ARMS ON ONE RAIL load it twice; more than find room are refused', abs(m2['told']['rail_n'] - 2 * m1['told']['rail_n']) < 1e-6 and m2['kg'] > m1['kg'] and any('room' in w for w in M.mount(o(), 'x-', 'standing', 414.0, 5)['why']), (m1['told'], m2['told']))
bad = M.build(o(allow={'y+': ['wall', 'post']}, shoulders_mm=[414.0]))
check('two mounts at one place are not put into each other', bad['clash'] == 1 and all(len(q['mounts']) == 1 for q in bad['front']))
pa_ = M.build(o(arm='openarm-own-a', mounts_most=1))
beaten = lambda p, q: p['cover_least'] >= q['cover_least'] and p['two_arms_least'] >= q['two_arms_least'] and p['lifts_kg'] >= q['lifts_kg'] and p['kg'] <= q['kg'] and p['arms'] <= q['arms'] and set(p['walls']) <= set(q['walls'])
check('AN ARM THAT CANNOT BE BUILT YET says so in every answer; plan A does not', 'NOT TO BE BUILT' in a['arm_not_yet'] and pa_['arm_not_yet'] == '')
check('no answer beats another', not any(beaten(p, q) for p in a['front'] for q in a['front'] if p is not q))
check('a wrong order is refused: a post at the top, an unknown place, too many combinations, an arm whose links we do not hold', all(refused(lambda c=c: M.build(o(**c))) for c in (dict(allow={'top': ['post']}), dict(allow={'roof': ['wall']}), dict(allow={}), dict(arm='so-arm-102'), dict(mounts_most=9, shoulders_mm=[414.0 + i for i in range(20)]))))
pa = M.build(o(arm='openarm-own-a'))
print('  PLAN A, which works in one plane:')
for q in pa['front'][:6]:
    print('    ' + say(q))
r1, wall = M.mount(o(arm='openarm-own-a'), 'y+', 'standing', 414.0, 1), M.mount(o(arm='openarm-own-a'), 'y+', 'wall', 414.0, 1)
lo, hi = M.one_side('openarm-own-a', 414.0)
n1 = sum(1 for i in range(36) for k in range(24) if 75 <= (i + .5) * 25 <= 825 and lo <= 660 - (k + .5) * 25 <= hi)
check('PLAN A NEEDS A RAIL OR A TURNING PLATE: on the rear rail it gets at %d of 864 points, as counted by hand; fixed on a wall it is refused, with the reason' % n1, bin(r1['_bits'][0]).count('1') == n1 and any('one line' in w for w in wall['why'])
      and all(m['kind'] in M.RAILED for q in pa['front'] for m in q['mounts']))


def elbow(arm, drop, x_):
    """the arm drawn: is there a stand of upper arm and forearm, elbow 0 to 140 degrees one way, wrist within 45, that brings the hand to x_? tried every quarter degree"""
    return any(abs(220 * math.sin(math.radians(b / 4 + g / 4)) + 216 * math.sin(math.radians(g / 4)) - x_) < 1.5 and abs(220 * math.cos(math.radians(b / 4 + g / 4)) + 216 * math.cos(math.radians(g / 4)) + 212 - drop) < 1.5
               for b in range(0, 561) for g in range(-180, 181))


check('ITS ELBOW CLOSES ONE WAY: at 414 it works from %.0f to %.0f on one side and not at all on the other, tried stand by stand' % (lo, hi), lo > 0 and elbow('a', 414.0, hi - 2) and elbow('a', 414.0, lo + 2) and not elbow('a', 414.0, lo - 6) and not elbow('a', 414.0, -200.0))
one = [bin(M.mount(tall(arm='openarm-own-a'), 'top', k, 514.0, 1)['_bits'][0]).count('1') / 864 for k in M.PLATES]
pair = [bin(M.mount(tall(arm='openarm-own-a'), 'top', k, 514.0, 2)['_two'][0]).count('1') / 864 for k in M.PLATES]
check('under a plate it gets at %.0f %%, under one that turns at %.0f; two of them facing each other, together at %.0f and %.0f' % tuple(100 * v for v in one + pair), one[0] < one[1] and pair[0] <= pair[1] and pair[1] > 0)
j = M.mounts_build(order_json=json.dumps(o()))
check('by name, as JSON', j['ok'] and len(j['front']) == len(a['front']) and json.dumps(j) and not M.mounts_build(order_json='{}')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
