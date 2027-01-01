"""Selftest of shelving.custom.rope_drum.  From modules/: PYTHONPATH=.:.. python3 -m shelving.rope_drum_selftest"""
import math
import sys

from shelving.custom import heavy_lift as H
from shelving.custom import rope_drum as R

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


# unit: econ 2026-12-31, plan A's joint 1, one of two motors left, simulated; rope: one supplier's sheet for 3 mm 7x19 galvanised, 1770: 5.77 kN; bend_least ASSUMED
O = dict(torque_nm=20.0, speed_rad_s=2.0, travel_mm=500.0, radii_mm=[20.0, 25.0, 32.0, 40.0], falls=[1, 2, 3, 4, 5, 6], rope_mm=3.0, rope_breaks_n=5770.0, rope_basis='GS7190400100 (ducting-express.co.uk), found by a search 2026-12-31', bend_least=18.0, dead=3,
         loss=0.10, block_kg=1.0, out_mm=60.0, wall_mm=8.0, metal='aluminium', factor=1.5)
a = R.build(O)
for r in a['front']:
    print('  radius %.0f, %d falls: %.0f kg at %.0f mm/s; %.1f turns, %.0f long, %.2f kg' % (r['r_mm'], r['falls'], r['lifts_kg'], r['hook_mm_s'], r['turns'], r['long_mm'], r['kg']))
q = R.size(O, 32.0, 4)
by = 625.0 * 4 / 1.3 / 1.25 / H.G - 1.0
check('BY HAND: 20 N m on 32 mm pull 625 N, four falls with 10 %% a sheave lift %.0f kg besides the block; %.1f turns' % (by, q['turns']), abs(q['lifts_kg'] - by) < 1e-9 and abs(q['turns'] - (2000 / (2 * math.pi * 32) + 3)) < 1e-9 and q['ok'])
check('A DRUM OF 20, as first thought, will not do: screws, rope', {('screws' in ' '.join(r['why']), 'bends' in ' '.join(r['why'])) for r in a['refused'] if r['r_mm'] == 20.0} == {(True, True)})
check('no answer beats another, and every one keeps the rope within 60 mm of the flange', all(r['long_mm'] <= 60 for r in a['front']) and not any(p is not r and p['lifts_kg'] >= r['lifts_kg'] and p['hook_mm_s'] >= r['hook_mm_s'] for p in a['front'] for r in a['front']))
hoist = dict(name='A', pull_n=625.0, falls_most=4, loss=0.10, loss_basis='FM 55-501', rope_breaks_n=5770.0, block_kg=1.0, hook_mm=[50.0, 550.0], hand_kg=1.0,
             fences=[dict(what='spring brake on the motor', side='motor', rope_n=0.3 * 282 / 0.032), dict(what='pad brake on the drum', side='load', rope_n=28.06 / 0.032)])
most = max(kg for kg in range(1, 400) if H._hoist(hoist, float(kg))[0])
check('heavy_lift finds the same for the whole hoist, both brakes on it: %d kg' % most, most == int(by))
check('a weak rope lowers it, a rope too thick for the drum is refused', R.size(dict(O, rope_breaks_n=1500.0), 32.0, 4)['lifts_kg'] < q['lifts_kg'] and not R.size(dict(O, rope_mm=5.0), 32.0, 4)['ok'])
check('what is not stated is asked for', refused(lambda: R.build({})) and refused(lambda: R.build(dict(O, dead=1))) and refused(lambda: R.build(dict(O, rope_basis=''))))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
