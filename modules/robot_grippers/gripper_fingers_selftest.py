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
col = lambda name, size, across: part(name, size, round=dict(across_mm=across, long_mm=size[0], whole_mm=size[0], all_round=True), smooth_up=dict(across_mm=30.0, off_middle_mm=5.0), material='carbon-steel')
c = {p['name']: p for p in K.parts([col('rod', [100.0, 8.0, 8.0], 8.0), col('grill', [154.8, 37.6, 5.6], 6.0)], [], (), (), None)['A']}
long = [[-18.9, -75.0], [-18.0, -77.0], [-15.0, -77.4], [15.0, -77.4], [18.0, -77.0], [18.9, -75.0], [18.9, 75.0], [18.0, 77.0], [15.0, 77.4], [-15.0, 77.4], [-18.0, 77.0], [-18.9, 75.0]]
q = K.parts([part('grill', [154.8, 37.8, 5.6])], [dict(name='grill', size_mm=[154.8, 37.8, 5.6], outline_mm=long)], (), (), None)['A'][0]
check('a long plate with rounded corners is not taken for a disc', q['shape'] == 'box', q)
check('measured columns: a rod is round, a flat part with a small cylinder on it is not; smooth circle and steel are read', (c['rod']['shape'], c['grill']['shape'], c['grill']['smooth_mm'], c['grill']['steel']) == ('round', 'box', 30.0, True), c)
# beams: grooves measured on CAD, Voron 0.2 and Milo V2.0
beam = lambda n, a, b, c, g, op, lip, deep, free=0.0: dict(name=n, size_mm=(a, b, c), g=g, shape='box', steel=False, groove_mm=dict(open=op, lip=lip, deep=deep), free_below_mm=free)
B15, V60, C55 = beam('1515', 200.0, 15.0, 15.0, 60.9, 3.0, 1.1, 5.0), beam('2060', 550.0, 60.0, 20.0, 633.3, 6.14, 1.8, 6.1), beam('C 550', 550.0, 80.0, 40.0, 1186.7, 6.79, 1.8, 6.1)
bk = dict(friction=0.3, wide_mm=25.0, high_mm=12.0, most_n=30.0)
rib = lambda at, h, d: F.finger('rib', at_mm=at, spread_mm=20.0, rib_high_mm=h, rib_deep_mm=d, **bk)
sq = lambda at, inner: F.finger('square', at_mm=at, spread_mm=2.0, ledge_mm=4.0, thick_mm=2.0, inner_high_mm=inner, **bk)
h = lambda p, f: F.hold(p, f, HAND, SAFE)
check('A RIB TAKES A BEAM FLAT OFF THE TABLE, by its shape; the thick rib does not go into the narrow groove, the thin one rocks in the wide', h(B15, rib(15.0, 2.4, 3.0))['by'] == 'shape' and 'groove of 3' in h(B15, rib(20.0, 5.7, 4.0))['why'] and h(V60, rib(70.0, 2.4, 3.0))['placing'] == 'loose' and h(V60, rib(70.0, 5.7, 4.0))['placing'] == 'one way')
check('a lip needs room below and a closed jaw its own height and width', 'room' in h(V60, sq(60.0, 20.5))['why'] and h(dict(V60, free_below_mm=4.0), sq(60.0, 20.5))['ok'] and 'lip and roof' in h(dict(V60, free_below_mm=4.0), sq(60.0, 15.5))['why'] and 'made for' in h(dict(V60, free_below_mm=4.0), sq(80.0, 20.5))['why'])
pad = F.finger('pads', friction=0.3, wide_mm=25.0, high_mm=12.0, thick_mm=5.0, at_mm=70.0, spread_mm=20.0)
check('further off its middle than pads, and the heaviest beam, which hard pads do not hold', h(V60, rib(70.0, 5.7, 4.0))['reach_mm'] > 5 * h(V60, pad)['reach_mm'] and not h(C55, pad)['ok'] and h(C55, rib(70.0, 5.7, 4.0))['ok'])
check('a part without a known groove is never given to a rib', not h(dict(V60, groove_mm=None), rib(70.0, 5.7, 4.0))['ok'])
sm = lambda x: F.hold(dict(name='p', size_mm=(200.0, 150.0, 9.6), g=300.0, shape='box', steel=False, smooth_mm=x), F.finger('suction', cup_mm=20.0, cups=2, kpa=50.0, friction=0.5), HAND, SAFE)['ok']
check('two cups of 20 want a smooth circle of 44', sm(44.0) and not sm(43.0))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
