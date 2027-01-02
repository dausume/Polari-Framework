"""open_driver_tilt: balance, tilting by our own motor, pin, post"""
import sys

from robot_mounts.custom import open_driver_tilt as T

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


b = T.balance()
check('the tool balances at the motor block\'s front cap: %.1f before its face; %.1f kg, %.0f long' % (b['at_cap_mm'], b['kg'], b['long_mm']), abs(b['at_cap_mm']) < 10 and abs(b['front_mm'] + b['back_mm'] - b['long_mm']) < 1e-9, b)
h = T.tilt(0.306, 10.0)
check('one of our motors tilts it with the flat head on, %.1f times to spare, in %.1f s' % (h['spare'], h['quarter_s']), h['spare'] > 1.5 and h['quarter_s'] < 1, h)
check('without the 96 : 1 before it the motor could not', T.tilt(0.306, 10.0, ratio=24.0)['spare'] < 1)
p = T.pin(50.0, b['front_mm'] + 50.0)
check('50 N across the bit: %.0f N on the pin, %.0f MPa' % (p['side_n'], p['mpa']), p['mpa'] < 50, p)
q = T.post(500.0, 50.0, 10.0, b['front_mm'])
check('a post of 500 gives %.2f along and %.2f across at an M6, and hands %.0f N m to the gantry' % (q['along_mm'], q['across_mm'], q['top_nm']), q['along_mm'] < 0.1 and q['across_mm'] < 0.1 and 25 < q['top_nm'] < 30, q)
check('twice as long it gives eight times along', abs(T.post(1000.0, 50.0, 10.0, 114.0)['along_mm'] / q['along_mm'] - 8.0) < 1e-9)
e = T.envelope()
check('the motor block stands free in the fork when the tool points down', e['fork'][4] > b['back_mm'] + 10 and e['fork'][2] > 37.5, e)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
