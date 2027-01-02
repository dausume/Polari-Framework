"""Selftest of gripper_fingers: variants of fingers over two real parts lists. Pure, seconds. From modules/:  PYTHONPATH=.:.. python3 -m robot_grippers.gripper_fingers_selftest"""
import math
import sys

from robot_grippers.custom import gripper_fingers as F
from robot_grippers.custom import kit_parts as K
from robot_grippers.custom.example_parts import ARM, SHELF

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


# econ's hand: 16 N a finger, tips open 66 (designed, not made); counted as NOT holding with the power off until its weight test. Frictions, vacuum, magnet and safety 2 are ASSUMED
HAND, SAFE = dict(force_n=16.0, opens_mm=66.0, keeps=False), 2.0


VAR = (F.grow('pads', friction=(0.3,), wide_mm=(14.0, 25.0), high_mm=(12.0, 25.0), thick_mm=(5.0,)) + F.grow('pads', friction=(0.6,), wide_mm=(25.0,), high_mm=(20.0,), thick_mm=(8.0,)) + F.grow('vee', friction=(0.2,), d_min=(4.0, 12.0), d_max=(12.0, 40.0), wide_mm=(12.0,), thick_mm=(6.0,))
       + F.grow('tips', friction=(0.25,), wide_mm=(4.0,), thick_mm=(2.0,), most_n=(10.0,)) + F.grow('hook', ledge_mm=(4.0,), thick_mm=(2.0,), wide_mm=(20.0,), most_n=(30.0,)) + F.grow('inside', friction=(0.2,), d_min=(7.0, 15.0), d_max=(12.0, 30.0))
       + F.grow('suction', cup_mm=(20.0, 30.0), cups=(1, 2), kpa=(50.0,), friction=(0.5,)) + F.grow('magnet', pull_n=(20.0,), face_mm=(20.0,), friction=(0.2,)))
VAR = [v for v in VAR if v.get('d_min', 0.0) < v.get('d_max', 1.0)]
names = [v['name'] for v in VAR]
VAR = [dict(v, name=v['name'] + (' soft' if v.get('friction') == 0.6 else '')) for v in VAR]
check('%d variants from a few lists, each with a name of its own' % len(VAR), len({v['name'] for v in VAR}) == len(VAR) and len(VAR) > 15, names)
T = {k: F.table(p, VAR, HAND, SAFE) for k, p in (('arm', ARM), ('shelf', SHELF))}
check('round parts go to the V, centred', all(T['arm'][n]['holds'][0]['placing'] == 'centred' for n in ('steel shaft 16x91', 'journal 18x48', 'pin 6x16', 'M5x25')))
wide = [n for k in T for n, r in T[k].items() if not any(h['kind'] in F.ONE_HAND for h in r['holds'])]
check('LYING FLAT, %d of %d parts have no grip for fingers: too wide for 66 mm' % (len(wide), len(ARM + SHELF)), 'forearm_plate' in wide and 'base_plate' in wide and 'drawer' in wide and 'pin 6x16' not in wide, wide)
none = [n for k in T for n, r in T[k].items() if not r['holds']]
print('     of these nothing at all holds:', none)
RACK = {k: [dict(p, lies='edge') if p['shape'] == 'box' and min(p['size_mm']) <= 30.0 else p for p in v] for k, v in (('arm', ARM), ('shelf', SHELF))}
TR = {k: F.table(p, VAR, HAND, SAFE) for k, p in RACK.items()}
left = [n for k in TR for n, r in TR[k].items() if not r['holds']]
check('THE SAME PARTS STANDING IN A RACK: fingers take all but %s' % left, len(left) < len(none) and left == ['drawer'], left)
wider = F.table(ARM + SHELF, VAR, dict(HAND, opens_mm=125.0), SAFE)
print('     a hand that opens 125 leaves, lying flat:', [n for n, r in wider.items() if not r['holds']])
S = {k: F.sets(p, VAR, HAND, SAFE, 4) for k, p in (('arm flat', ARM), ('shelf flat', SHELF), ('arm rack', RACK['arm']), ('both rack', RACK['arm'] + RACK['shelf']))}
for k, s in S.items():
    print('     %-10s %s variants: %s (%d such sets); nothing holds %s' % (k, s['size'], ' + '.join(s['sets'][0]) if s['sets'] else '-', len(s['sets']), s['none']))
TABLES = {'arm flat': T['arm'], 'shelf flat': T['shelf'], 'arm rack': TR['arm']}
check('the smallest sets really hold every part that can be held', all(any(h['finger'] in S[k]['sets'][0] for h in r['holds']) for k, t in TABLES.items() for r in t.values() if r['holds']))
check('a rack makes the sets smaller: %s variants for the arm flat, %s standing' % (S['arm flat']['size'], S['arm rack']['size']), S['arm rack']['size'] < S['arm flat']['size'])
# a parts list as maker_kits keeps them; these four are made up
ring = [[round(5 * math.cos(i * math.pi / 8), 2), round(5 * math.sin(i * math.pi / 8), 2)] for i in range(16)]
part = lambda name, size, **k: dict(dict(name=name, size_mm=size, g=5.0, count=1, mass_basis='volume x density: steel', sections={'A': 1, 'B': 2}), **k)
kit = K.parts([part('knob', [10.0, 10.0, 8.0]), part('bolt', [20.0, 6.0, 6.0], screw=dict(head_mm=5.5)), part('tube', [30.0, 4.0, 4.0]), part('clip', [30.0, 20.0, 9.0], sections={'B': 1}), part('clip', [50.0, 20.0, 9.0], sections={'B': 1})],
              [dict(name='knob', size_mm=[10.0, 10.0, 8.0], outline_mm=ring), dict(name='clip', size_mm=[30.0, 20.0, 9.0], outline_mm=[[0, 0], [30, 0], [30, 20], [0, 20]], grips=[dict(opens_mm=20.0, touch_mm=1.0), dict(opens_mm=30.0, touch_mm=2.0)])], ('tube',), (), None)
B = {p['name']: p for p in kit['B']}
check('a kit list by sub-assembly: circle, screw and named rod are round, two parts of one name told apart', len(kit['A']) == 3 and len(B) == 5 and [B[n]['d_mm'] for n in ('knob', 'bolt', 'tube')] == [B['knob']['d_mm'], 5.5, 4.0] and abs(B['knob']['d_mm'] - 10.0) < 0.1 and B['clip (50 x 20 x 9)'].get('grips') is None, kit)
t = F.table(kit['B'], VAR, HAND, SAFE)
check('A REAL OUTLINE COUNTS, NOT THE BOX: the clip whose sides give the jaws 2 mm is held by no finger, only by a magnet, a plain box by pads', [h['kind'] for h in t['clip (30 x 20 x 9)']['holds']] == ['magnet'] and t['clip (50 x 20 x 9)']['holds'][0]['kind'] == 'pads', t)
check('a screw is taken across its head, not its length', next(h for h in t['bolt']['holds'] if h['kind'] == 'tips')['across_mm'] == 5.5, t['bolt'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
