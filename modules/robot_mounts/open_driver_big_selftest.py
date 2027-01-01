"""Selftest of open_driver_big: 2 to 8 motors straight down on big bolts. Pure, seconds. From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.open_driver_big_selftest"""
import sys

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_big as B
from robot_mounts.custom import open_driver_split as S

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


V = S.variants(dict(d_out=58.0, d_in=50.0, flange_mm=5.0), [('clutch', 0.08, 7.0), ('spindle, bearings, bit holder', 0.10, 34.0), ('slides', 0.06, -30.0)], dict(kg=0.34, down_mm=50.0), (0.25, 150.0), 0.5)
W = (V['two motors, to M8']['robot_kg'], V['four, boxes beside, to M8']['robot_kg'])
#: guesses of this test: a bolt is screwed in three times its thickness; posts 300 apart, pushed 150 over the jig, 150 MPa
ask = lambda size, n, grade=0: B.bolt(size, grade, n, 3.0 * float(size[1:]), 0.15, 0.5, 45.0, 300.0, 150.0, 150.0, *W)
check('first gears 6, 3, 2, 1.5 to 1: motors times ratio is always 12', all(abs(n * B.first_ratio(n) - 12) < 1e-9 for n in B.MOTORS))
check('all boxes stand 73 mm from the axis and do not touch', all(abs(0.5 * ((p + w) / 2.0 + i) - 73.0) < 1e-9 for p, i, w in B.ROUND.values()) and 73.0 * 2 ** 0.5 > 75.0 + 20.0)
sure = {h: [B.tool(n, h, *W)['sure_nm'] for n in B.MOTORS] for h in range(4)}
check('THE HEAD GIVES THE TORQUE: %s N m sure with 0, 1, 2, 3 heavy stages, alike for 2 to 8 motors' % ', '.join('%.0f' % min(v) for v in sure.values()), all(max(v) / min(v) < 1.05 for v in sure.values()), sure)
T = {s: {n: ask(s, n) for n in B.MOTORS} for s in B.TIGHTEN_NM}
for s, r in T.items():
    a = r[8]
    print('     %-3s %5.0f N m, %d heavy stages, square %s, posts %.0f mm: ' % (s, a['nm'], a['heads'], a['square_mm'], a['post_mm']) + ', '.join('%d motors %.0f s %.1f kg' % (n, x['seconds'], x['kg']) for n, x in r.items()))
check('every bolt to M30 of class 8.8 can be tightened, by two motors too', all(x['ok'] for r in T.values() for x in r.values()))
check('MOTORS GIVE SPEED: eight are 3 to 4 times as fast as two', all(2.5 < r[2]['seconds'] / r[8]['seconds'] < 4.1 for r in T.values()), {s: r[2]['seconds'] / r[8]['seconds'] for s, r in T.items()})
check('M30 of class 10.9 (1900 N m) still goes, barely', ask('M30', 8, 1)['ok'] and sure[3][0] / 1900.0 < 1.1, sure[3])
h = B.head(3)
print('     heavy stages, gears alone: ' + '; '.join('%.0f N m, %.0f across, %.0f long, %.1f kg' % (x['peak_nm'], x['d_mm'], x['long_mm'], x['kg']) for x in h))
check('a heavy stage for four times the torque weighs four times as much', abs(h[1]['kg'] / h[0]['kg'] - 4) < 1e-9)
check("econ's first heavy stage bears out the cube root: size, length, weight within 8 percent", all(abs(B.FIRST_HEAVY[k] / h[0][k] - 1) < 0.08 for k in B.FIRST_HEAVY), (h[0], B.FIRST_HEAVY))
need = B.SQUARE_SPARE * B.FIRST_HEAVY['peak_nm']
check("its full peak asks a 12.5 mm square, as econ finds", B.SQUARE_NM[10.0] < need < B.SQUARE_NM[12.5])
check('a 1/4 inch square does not do for M10 and up', all(x['square_mm'] >= 10.0 for r in T.values() for x in r.values()))
E = {n: {m: B.last_half_turn(nm, m) for m in (2, 4, 8, 16)} for n, nm in B.EXAMPLES.items()}
for n, r in E.items():
    print('     %5.0f N m  %-60s %d heavy stages; last half turn with 2, 4, 8, 16 motors: %s s' % (B.EXAMPLES[n], n[:60], r[2][0], ', '.join('%.0f' % v[1] for v in r.values())))
check('NO EXAMPLE NEEDS 16 MOTORS: two do each of them with the right head, sixteen only eight times as fast', all(abs(r[2][1] / r[16][1] - 8) < 1e-9 and len({v[0] for v in r.values()}) == 1 for r in E.values()))
check('the helicopter nut needs a fourth heavy stage of some %.0f kg of gears' % B.head(4)[3]['kg'], max(v[2][0] for v in E.values()) == 4 and 40 < B.head(4)[3]['kg'] < 50)
try:
    B.tool(3, 0, *W)
    bad = False
except ValueError:
    bad = True
check('three motors: refused', bad)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
