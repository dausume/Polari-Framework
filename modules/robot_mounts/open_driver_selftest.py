"""Selftest of open_driver: our own screwdriver, one core for hand and robot. Pure, seconds. From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.open_driver_selftest"""
import math
import sys

from robot_mounts.custom import open_driver as O

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


#: weights and lengths of what is not designed yet: guesses of this test
EXTRAS = [('clutch', 0.08, 14.0), ('spindle, bearing, bit holder', 0.10, 40.0), ('encoder, shaft, bearings', 0.07, None), ('trigger and driver board', 0.10, None), ('wire', 0.05, None)]
GRIP = dict(kg=0.12, down_mm=50.0)
M = O.MOTORS['4 x 0.7']
g = O.gears(O.STAGES, M, 2.0)
r = [x['ratio'] for x in g['gears']]
check('two like switched stages give three speeds: 6, 24 (twice), 96 to 1', all(abs(a - b) < 1e-9 for a, b in zip(r, (6, 24, 24, 96))), r)
check('every gear holds its teeth with at least 2 to spare at the running torque', all(x['ok'] for x in g['gears']), g)
check('torque is motor x ratio x efficiency, and never more than without loss', all(abs(x['hold_nm'] - M['hold_nm'] * x['ratio'] * x['efficiency']) < 1e-12 and 0.9 < x['efficiency'] < 1 for x in g['gears']))
t = {n: O.screw(g, n, L, 0.15, 0.5, O.seat_rpm(n, 4, 45.0)) for n, L in (('M3', 10.0), ('M4', 16.0), ('M5', 20.0))}
check('FOUR MOTORS TIGHTEN M3, M4 AND M5, from a standstill at the worst angle', all(x['ok'] for x in t.values()), t)
check('CHANGING GEAR IS WORTH IT: ' + ', '.join('%s %.1f s, in one gear %.1f' % (n, x['seconds'], x['one_gear_s']) for n, x in t.items()), all(x['seconds'] < x['one_gear_s'] * 0.6 for x in t.values()))
m5 = {k: O.screw(O.gears(O.STAGES if 'x' in k else O.STAGES_ONE, v, 2.0), 'M5', 20.0, 0.15, 0.5, 2000.0)['ok'] for k, v in O.MOTORS.items()}
q = {k: O.seat_rpm(k, 4, 45.0) for k in ('M3', 'M4', 'M5')}
check('the motor must be slow when the head comes down: ' + ', '.join('%s %.0f a minute' % i for i in q.items()), all(abs(0.5 * 1e-4 * (v * math.pi / 30) ** 2 - 0.5 * nm * math.pi / 4) < 1e-9 for v, nm in zip(q.values(), (1.2, 3.0, 6.0))), q)
R = O.RING
check('the sliding ring lets go of the case before it meets the carrier', R['stroke_mm'] == R['case_mm'] + R['free_mm'] + R['carrier_mm'] and R['free_mm'] > 0, R)
fits, need = O.solenoids_fit(R['stage_mm'], 16.0, 3.0, R['stroke_mm'])
check('four solenoids of 16 mm do not go on one side: %.0f mm asked between the pins, %.1f there' % (need, R['stage_mm']), not fits and need == 41.0 and O.solenoids_fit(41.0, 16.0, 3.0, 6.0)[0])
check('one motor, and three, are not sure of M5: said', m5 == {'0.7': False, '0.8': False, '3 x 0.7': False, '4 x 0.7': True, '6 x 0.7': True, 'block 2': True, 'block 4': True}, m5)
h = O.handheld(M, g, EXTRAS, 2.0, 2.7e-6, 2.0, 2 * O.RING['stage_mm'] + 9.0 - g['long_mm'], GRIP)
check('THE DATAPOINT: %.1f kg, %.0f mm long, %.0f across; pointing down the wrist holds %.1f N m' % (h['kg'], h['long_mm'], h['d_mm'], h['turned_nm']), abs(h['kg'] - sum(k for _, k in h['parts'])) < 0.005 and 3 < h['kg'] < 4.5 and 0 < h['balance_mm'] < h['long_mm'])
check('the grip stands under the balance point, so the tool does not tip forward or back', h['balance_mm'] + h['tip_mm'] == h['long_mm'])
# the block as drawn, two motors first: 3 A for the seconds a screw is being tightened; 12 mm kept behind it for the rotor sensor
b = {}
for c in (2, 4):
    B = dict(O.MOTORS['block %d' % c])
    B['long_mm'] += 12.0
    gb = O.gears(O.STAGES, B, 2.0)
    b[c] = dict(h=O.handheld(B, gb, EXTRAS, 2.0, 2.7e-6, 2.0, 2 * R['stage_mm'] + 9.0 - gb['long_mm'], GRIP), nm=gb['gears'][-1]['hold_nm'], margin=min(O.burst_margin(x, B) for x in gb['gears']), eff=gb['gears'][-1]['efficiency'],
                t={k: O.screw(gb, k, L, 0.15, 0.5, O.seat_rpm(k, c, 45.0)) for k, L in (('M3', 10.0), ('M4', 16.0), ('M5', 20.0))})
check('TWO MOTORS ARE ENOUGH FOR M5: ' + '; '.join('%d motors %.1f N m, %.1f kg, %.0f mm, %s s' % (c, v['nm'], v['h']['kg'], v['h']['long_mm'], ' / '.join('%.1f' % x['seconds'] for x in v['t'].values())) for c, v in b.items()),
      all(x['ok'] for v in b.values() for x in v['t'].values()) and b[2]['h']['kg'] < 0.7 * b[4]['h']['kg'])
check('the teeth at the PEAK of the short-time torque: least margin %.1f with two, %.1f with four, which is less than the 2 asked: four motors must be held below 3 A in the lowest gear' % (b[2]['margin'], b[4]['margin']), b[2]['margin'] > 3 and 1.5 < b[4]['margin'] < 2)
alike = {c: c * O.BURST['one_nm'] * 96 * b[c]['eff'] for c in b}
check('one phase at a time: two rotors set alike on one driver are NOT sure of M5 (%.1f N m), four are (%.1f)' % (alike[2], alike[4]), alike[2] < 6.0 < alike[4])
e = O.every_s(b[2]['t']['M5']['seconds'], 2)
check('HEAT: two motors drive an M5 every %.0f s for ever, at 3 A all the time; six: not known' % e, 39 < e < 42 and O.every_s(9.0, 6) is None)
n = O.solenoid(10.0, 6.0, 16.0)
check('a solenoid for 10 N over 6 mm, 16 across: %.0f ampere-turns; half the gap, half of it' % n, abs(4e-7 * math.pi * n ** 2 * math.pi * 0.008 ** 2 / (2 * 0.006 ** 2) - 10) < 1e-9 and abs(O.solenoid(10.0, 3.0, 16.0) * 2 - n) < 1e-9)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
