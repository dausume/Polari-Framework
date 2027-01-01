"""Selftest of open_driver_dock: the two-motor tool upright over a jig. Pure, seconds. From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.open_driver_dock_selftest"""
import math
import sys

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_dock as K
from robot_mounts.custom import open_driver_split as S

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


#: guesses of this test: weights, the plate's error, friction
V = S.variants(dict(d_out=58.0, d_in=50.0, flange_mm=5.0), [('clutch', 0.08, 7.0), ('spindle, bearings, bit holder', 0.10, 34.0), ('slides', 0.06, -30.0)], dict(kg=0.34, down_mm=50.0), (0.25, 150.0), 0.5)['two motors, to M8']
B2, top = O.MOTORS['block 2'], O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)['gears'][-1]
PEAK, APART, POST, BUSH = B2['most_nm'] * top['ratio'] * top['efficiency'], 120.0, 16.0, 90.0
p = K.posts(PEAK, APART, POST, BUSH)
check('TORQUE INTO TWO POSTS: %.0f N m is %.0f N a post, %.0f MPa in 16 mm steel, %.2f mm of give' % (PEAK, p['side_n'], p['mpa'], p['give_mm']), p['mpa'] < 120 and p['give_mm'] < 0.3, p)
thin = K.posts(PEAK, APART, 10.0, BUSH)
check('posts of 10 mm would not do: %.0f MPa, %.1f mm' % (thin['mpa'], thin['give_mm']), thin['mpa'] > 250 and thin['give_mm'] > 0.5)
check('twice as far apart, half the force', abs(K.posts(PEAK, 240.0, POST, BUSH)['side_n'] * 2 - p['side_n']) < 1e-9)
c, off_mm, off_deg = K.catches(POST, 6.0, 2.0), 2.0, 2.0
y = K.play(off_mm, off_deg, APART, p, 0.1)
check('a tool %.0f mm and %.0f degrees off is %.1f mm off at a post; the points catch up to %.0f' % (off_mm, off_deg, y['at_post_mm'], c), y['at_post_mm'] < c, (y, c))
check('so it must hang with %.1f mm and %.1f degrees of freedom each way' % (y['side_mm'], y['turn_deg']), y['turn_deg'] > off_deg and y['side_mm'] > off_mm)
HANG_KG, M1 = 1.0, O.BURST['one_nm']
z = K.lift(V['robot_kg'] + HANG_KG, 80.0, 7.0, 2.0, 15.0, 0.20, 0.08, 6.0, 0.94, M1, 5400.0)
check('THE LIFT: one of our motors, 6 : 1, Tr8x2 for %.0f N has %.1f times what it needs, %.0f mm/s' % (z['load_n'], z['spare'], z['mm_s']), z['spare'] > 1.5, z)
check('   without power it may come down: the thread holds only from friction %.2f up: a brake is needed' % z['stays_from'], not z['stays'] and abs(z['stays_from'] - 0.088) < 0.002, z)
z15 = K.lift(V['robot_kg'] + HANG_KG, 80.0, 7.25, 1.5, 15.0, 0.20, 0.08, 6.0, 0.94, M1, 5400.0)
check('   Tr8x1.5 holds from %.3f, slower (%.0f mm/s)' % (z15['stays_from'], z15['mm_s']), z15['stays'] and z15['mm_s'] < z['mm_s'])
h = K.post_high(30.0, BUSH, 10.0, 5.0)
s = K.stack(h, 10.0, V['long_mm'], 25.0, 30.0)
check('HEIGHT for M8 x 30: posts %.0f mm, travel %.0f, and %.0f mm free from the work to the plate' % (h, s['travel_mm'], s['high_mm']), s['high_mm'] > s['travel_mm'] + V['long_mm'] and s['travel_mm'] > 30 + BUSH, s)
t = {k: K.cycle(s['travel_mm'], z15['mm_s'], v, 2.0, 3.0) for k, v in V['seconds'].items()}
check('a screw every ' + ', '.join('%s %.0f s' % (k, v['seconds']) for k, v in t.items()) + ' with the way down and up', all(0 < v['driving'] < 1 for v in t.values()) and t['M5']['seconds'] < t['M8']['seconds'])
e = O.every_s(V['seconds']['M8'], 2)
check('for M8 heat, not the lift, sets the pace: every %.0f s for ever at full current' % e, e > t['M8']['seconds'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
