"""Selftest of shelving.custom.pad_brake.  From modules/: PYTHONPATH=.:.. python3 -m shelving.pad_brake_selftest"""
import math
import sys

from shelving.custom import brakes as B
from shelving.custom import pad_brake as P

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


# the clamp that holds 1403 N of rope on a 20 mm drum at a friction of 0.15 (brakes_selftest)
O = dict(clamp_n=1701.0, disc_mm=140.0, disc_thick_mm=4.0, r_mm=55.0, pad_mm=[40.0, 25.0, 6.0], air_mm=0.2, wear_mm=0.3, lever_mm=60.0, swing_deg=60.0, arm_mm=10.0, bridge_mm=12.0, wide_mm=60.0, mu_screw=0.15, mu_basis='assumed: greased brass on steel',
         metal='aluminium', factor=1.5)
o = lambda **c: dict(O, **c)
r = P.size(o())
print('  spring %.0f N on a lever of %.0f, %.2f N m on the screw; pads move %.2f mm, %.2f asked; arms %.0f, bridge %.0f, screw %.0f MPa; %.2f kg' % (r['lever_pull_n'], O['lever_mm'], r['turn_nm'], r['travel_mm'], r['travel_asked_mm'], r['arm_mpa'], r['bridge_mpa'], r['screw_mpa'], r['caliper_kg']))
check('IT CLOSES, HOLDS AND FITS, with worn pads too', r['ok'], r['why'])
tan, mu = 8.0 / (math.pi * 7.0), 0.15 / math.cos(math.radians(15))
check('THE SCREW BY HAND: 1701 N ask %.2f N m' % r['turn_nm'], abs(r['turn_nm'] - 1701 * 3.5e-3 * (tan + mu) / (1 - tan * mu)) < 1e-9)
check('the patent\'s balls would press with %.0f MPa, more than hardened races bear (%.0f): so a screw' % (P.ball_mpa(1701, 3, 8.0, 16.0), P.BALL_LIMIT), P.ball_mpa(1701, 3, 8.0, 16.0) > P.BALL_LIMIT)
check('and it asks less of the spring than the patent\'s own ratio: %.0f N instead of %.0f' % (r['lever_pull_n'], 1701 * B.LEAD_MM / 60), r['lever_pull_n'] < 1701 * B.LEAD_MM / 60)
check('the arms by hand: %.0f MPa' % r['arm_mpa'], abs(r['arm_mpa'] - 1.5 * 1701 * 17 / (60 * 100 / 6)) < 1e-9)
bad = [('arms', dict(arm_mm=5.0)), ('bridge', dict(bridge_mm=5.0)), ('lever', dict(swing_deg=30.0)), ('locks', dict(mu_screw=0.4)), ('edge', dict(r_mm=65.0)), ('wider', dict(wide_mm=40.0)), ('cutter', dict(pad_mm=[40.0, 25.0, 1.0]))]
check('each fault by its name: ' + ', '.join(n for n, _ in bad), all(any(n in w for w in P.size(o(**c))['why']) for n, c in bad), [(n, P.size(o(**c))['why']) for n, c in bad])
check('what is not stated is asked for', refused(lambda: P.size({})) and refused(lambda: P.size(o(mu_basis=''))))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
