"""Selftest of open_driver_hand: the hand-held form of our own screwdriver, a paper layout. Pure, seconds. From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.open_driver_hand_selftest"""
import sys

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_control as C
from robot_mounts.custom import open_driver_hand as H

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


#: guesses of this test: lengths of clutch and spindle, weights of what is not designed
ax = H.axis(9.0, 14.0, 40.0, 3.0, 0.3)
CASE, COVER, GRIP = dict(d_out=58.0, d_in=50.0, flange_mm=5.0), dict(wall_mm=1.0), dict(kg=0.34, down_mm=50.0)


def parts(motors):
    return [('clutch', 0.08, ax['clutch_end'] - 7.0), ('spindle, bearings, bit holder', 0.10, ax['clutch_end'] + 20.0), ('slides, fork', 0.04, 25.0), ('rotor sensor', 0.02, -H.BLOCKS[motors]['long_mm'] - 6.0)]


s = ax['stages']
check('the rings never meet: first forward ends at %.1f, second back begins at %.1f' % (s[0]['ring_forward'][1], s[1]['ring_back'][0]), s[0]['ring_forward'][1] <= s[1]['ring_back'][0])
check('a slot is as long as stroke, pin and play; %.1f mm of wall between the two' % ax['web_mm'], abs(s[0]['slot'][1] - s[0]['slot'][0] - 9.6) < 1e-9 and ax['web_mm'] > 5)
check("the motor's shaft ends %.0f mm before the second stage (econ shortened it from 16 to 7)" % -ax['shaft_over_mm'], ax['shaft_over_mm'] == -2.0)
v = H.slides(ax, 1.0)
check('two slide covers of %.1f mm do not go on one side: %.1f mm short' % (v['long_mm'], -v['gap_mm']), not v['one_side'] and abs(v['gap_mm'] + 4.1) < 1e-9)
check('a slide 10 wide passes between two screw heads, %.1f mm free' % H.head_clear_mm(10.0, 5.5), H.head_clear_mm(10.0, 5.5) > 2)
check('the case stays within what the cap leaves free, its flange is the size of the cap', CASE['d_out'] <= H.CAP['case_max_d'] and H.CAP['circle_mm'] - 5.5 >= CASE['d_out'])
i = H.interlock(3.0, 4.0, 3.0, 4.0, 8.0, 5.0)
check('TRIGGER AND SLIDES HOLD EACH OTHER: the motor begins with the tongue %.1f mm in, the ring then holds at least %.1f mm' % (i['in_mm'], i['hold_mm']), i['ok'] and i['hold_mm'] == 2.0)
check('a motor that begins too early, or a notch as wide as the stroke, is refused', not H.interlock(3.0, 4.0, 3.0, 4.0, 8.0, 1.0)['ok'] and not H.interlock(3.0, 6.0, 3.0, 4.0, 8.0, 5.0)['ok'])
t = H.stop_s(2, 5400.0, 2 * C.BRAKE_NM)
check('a switch on the slide would be too late: the rotors stop in %.2f s' % t, 0.3 < t < 0.4)
a = {}
for m in (2, 4):
    g = O.gears(O.STAGES, O.MOTORS['block %d' % m], 2.0)
    a[m] = H.tool(m, ax, g['kg'], CASE, COVER, parts(m), GRIP, None)
    f = H.tool(m, ax, g['kg'], CASE, COVER, parts(m), GRIP, 24.0)
    check('%d motors: %.1f kg, %.0f mm, %.0f across, wrist %.1f N m pointing down' % (m, a[m]['kg'], a[m]['long_mm'], a[m]['d_mm'], a[m]['down_nm']), abs(a[m]['kg'] - sum(p[1] for p in a[m]['parts'])) < 1e-9 and a[m]['level_nm'] == 0)
    check('   grip under the gear case instead: %.1f N m pointing down, but it tips back with %.1f N m held level' % (f['down_nm'], f['level_nm']), f['down_nm'] < a[m]['down_nm'] and f['level_nm'] > 0.5)
# M8: a third ring, a side handle
a8 = H.axis(9.0, 14.0, 40.0, 3.0, 0.3, O.LONG_M8_MM)
check('three rings follow each other, %.1f mm longer' % (a8['tip'] - ax['tip']), all(p['ring_forward'][1] <= q['ring_back'][0] for p, q in zip(a8['stages'], a8['stages'][1:])) and a8['tip'] - ax['tip'] == 28.5 and a8['gears_end'] >= 76.0)
v8 = H.slides(a8, 1.0, 2)
check('the third slide goes on the side of the first, %.0f mm between them' % v8['gap_mm'], v8['one_side'])
g8 = O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)
t8 = H.tool(2, a8, g8['kg'], CASE, COVER, parts(2) + [('side handle', 0.25, 50.0), ('third slide', 0.02, 60.0), ('dog ring', H.dog_ring_kg(CASE['d_out']), a8['gears_end'] - 3.0)], GRIP, None)
peak = O.MOTORS['block 2']['most_nm'] * 384 * g8['gears'][-1]['efficiency']
check('FOR M8: %.1f kg, %.0f mm; the hand holds %.0f N at the grip alone, %.0f at a side handle 300 mm out, at 25 N m; %.0f at the peak' % (t8['kg'], t8['long_mm'], 25 * t8['hand_n'], 25 / 0.3, peak / 0.3), 2.5 < t8['kg'] < 3.2 and 25 * t8['hand_n'] > 250)
print('     the grip screws would carry %.0f N each if the grip took the peak alone: threads NOT checked; the side handle clamps on the gear case' % H.grip_screws(peak, 2, 15.0)['pull_n'])
n = H.grip_screws(16.0, 2, 15.0)
check("the grip's screws carry %.0f N each at four motors' torque and stand %.1f mm from econ's" % (n['pull_n'], min(n['to_screw_mm'], n['to_rod_mm'])), n['pull_n'] < 1000 and min(n['to_screw_mm'], n['to_rod_mm']) > 6)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
