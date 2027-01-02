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


# econ's hand: 25 N a finger, opens 126 (drawn, not built); counted as NOT holding with the power off until its weight test. Frictions, vacuum, magnet and safety 2 are ASSUMED
HAND, SAFE = dict(force_n=25.0, opens_mm=126.0, keeps=False), 2.0


VAR = (F.grow('pads', friction=(0.3,), wide_mm=(14.0,), high_mm=(12.0,), thick_mm=(5.0,), at_mm=(20.0, 60.0, 100.0), spread_mm=(40.0,)) + F.grow('pads', friction=(0.6,), wide_mm=(25.0,), high_mm=(20.0,), thick_mm=(8.0,), at_mm=(20.0, 60.0, 100.0), spread_mm=(40.0,)) + F.grow('vee', friction=(0.2,), d_min=(4.0, 12.0), d_max=(12.0, 40.0), wide_mm=(12.0,), thick_mm=(6.0,))
       + F.grow('tips', friction=(0.25,), wide_mm=(4.0,), thick_mm=(2.0,), most_n=(10.0,), at_mm=(10.0,), spread_mm=(20.0,)) + F.grow('hook', ledge_mm=(4.0,), thick_mm=(2.0,), wide_mm=(20.0,), most_n=(30.0,)) + F.grow('inside', friction=(0.2,), d_min=(7.0, 15.0), d_max=(12.0, 30.0))
       + F.grow('suction', cup_mm=(20.0, 30.0), cups=(1, 2), kpa=(50.0,), friction=(0.5,)) + F.grow('magnet', pull_n=(20.0,), face_mm=(20.0,), friction=(0.2,)))
VAR = [v for v in VAR if v.get('d_min', 0.0) < v.get('d_max', 1.0)]
names = [v['name'] for v in VAR]
VAR = [dict(v, name=v['name'] + (' soft' if v.get('friction') == 0.6 else '')) for v in VAR]
check('%d variants from a few lists, each with a name of its own' % len(VAR), len({v['name'] for v in VAR}) == len(VAR) and len(VAR) > 15, names)
T = {k: F.table(p, VAR, HAND, SAFE) for k, p in (('arm', ARM), ('shelf', SHELF))}
check('round parts go to the V, centred', all(T['arm'][n]['holds'][0]['placing'] == 'centred' for n in ('steel shaft 16x91', 'journal 18x48', 'pin 6x16', 'M5x25')))
none = [n for k in T for n, r in T[k].items() if not r['holds']]
by = {n: {h['finger'] for h in r['holds']} for k in T for n, r in T[k].items()}
check('A RANGE FOR EACH PAIR: the crank (38 wide) is held by pads for 20 or 60, the shoulder ring (120) only by those for 100', any('20 40' in x for x in by['joint_6_crank']) and by['shoulder_ring'] and all('100 40' in x for x in by['shoulder_ring']), (by['joint_6_crank'], by['shoulder_ring']))
check('LYING FLAT, nothing holds %s: wider than 126' % none, all(sorted(next(p for p in ARM + SHELF if p['name'] == n)['size_mm'])[1] > 126.0 for n in none), none)
narrow = F.table(ARM + SHELF, VAR, dict(HAND, opens_mm=66.0), SAFE)
gone = [n for n, r in narrow.items() if not r['holds'] and n not in none]
check('a hand that opened only 66 would lose %d more: %s' % (len(gone), ', '.join(gone)), len(gone) >= 4, gone)
RACK = {k: [dict(p, lies='edge') if p['shape'] == 'box' and min(p['size_mm']) <= 30.0 else p for p in v] for k, v in (('arm', ARM), ('shelf', SHELF))}
TR = {k: F.table(p, VAR, HAND, SAFE) for k, p in RACK.items()}
check('standing in a rack everything is held', not [n for k in TR for n, r in TR[k].items() if not r['holds']])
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
