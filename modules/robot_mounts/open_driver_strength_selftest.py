"""Selftest of open_driver_strength: grip screws, side handle, spindle and bit of the M8 screwdriver. Pure, seconds. From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.open_driver_strength_selftest"""
import sys

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_hand as H
from robot_mounts.custom import open_driver_strength as T

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


#: ASSUMED: aluminium thread 100 MPa in shear (as econ took it), aluminium tube bears 150, screws 8.8 (640) at 0.7, spindle of hardened and tempered steel 600, bit steel 2000, friction 0.15
B2, top = O.MOTORS['block 2'], O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)['gears'][-1]
PEAK = B2['most_nm'] * top['ratio'] * top['efficiency']
g = H.grip_screws(PEAK, 2, 15.0)
r = T.rim_screws(g['pull_n'], 'M3', 6.0, 640.0, 0.7, 100.0, 0.2)
check('GRIP SCREWS, if the grip alone held %.0f N m (%.0f N a screw): stay closed %.1f times, thread in the cap %.1f' % (PEAK, g['pull_n'], r['opens'], r['thread']), r['margin'] > 1.3, r)
check('   4 mm of thread instead of 6 would strip', T.rim_screws(g['pull_n'], 'M3', 4.0, 640.0, 0.7, 100.0, 0.2)['thread'] < 1.0)
h = T.handle(PEAK, 300.0, 34.0, 25.0, 20.0, 150.0, 70000.0, 34.0, 2, 'M5', 640.0, 0.7, 0.15)
check('SIDE HANDLE, aluminium tube 25 x 2.5, 300 mm out: %.0f N, %.0f MPa, gives %.1f mm; its clamp holds %.0f N m' % (h['side_n'], h['mpa'], h['give_mm'], h['clamp_nm']), h['margin'] > 2.5, h)
check('   a steel rod of 10 mm would bend for good', T.handle(PEAK, 300.0, 34.0, 10.0, 0.0, 250.0, 210000.0, 34.0, 2, 'M5', 640.0, 0.7, 0.15)['tube'] < 1.0)
s = T.spindle(PEAK, h['side_n'], 60.0, 14.0, 7.4, 600.0)
check('SPINDLE 14 mm with the hexagon through it: %.0f MPa, %.1f times' % (s['mpa'], s['margin']), s['margin'] > 2.5, s)
b = {k: T.hexagon(PEAK, f, 25.0, 6.35, 2000.0) for k, f in (('handle', h['side_n']), ('grip', PEAK * 1000.0 / 87.5), ('post', 0.0))}
check('THE BIT AND THE GRIP\'S SCREWS ARE THE WEAKEST: the bit %.0f MPa of shear at the peak, %.2f times with the side handle, the screws %.2f without it' % (b['handle']['twist_mpa'], b['handle']['margin'], r['margin']), 1.2 < b['handle']['margin'] < 1.5 and b['handle']['margin'] < min(h['margin'], s['margin']) and r['margin'] < min(h['margin'], s['margin']), (b, r))
check('   by the grip alone the sideways push takes more of it (%.2f), in the jig none (%.2f)' % (b['grip']['margin'], b['post']['margin']), b['grip']['margin'] < b['handle']['margin'] < b['post']['margin'])
lim = 25.0 * B2['most_nm'] / B2['hold_nm']
c = T.hexagon(lim, lim * 1000.0 / 300.0, 25.0, 6.35, 2000.0)
check('   held to what M8 asks (25 N m sure, %.0f at the peak) the bit has %.2f' % (lim, c['margin']), c['margin'] > 1.6)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
