"""Selftest of shelving.custom.motor_brake.  From modules/: PYTHONPATH=.:.. python3 -m shelving.motor_brake_selftest"""
import json
import math
import sys

from shelving.custom import heavy_lift as H
from shelving.custom import motor_brake as B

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


# room and shaft as econ proposed them 2026-12-31 for the joint1 unit of plan A; torque: twice what the unit asks at rest
o = lambda **c: dict(dict(torque_nm=0.3, mu_low=0.10, mu_basis='ASSUMED: faces as if greased, no measurement', gap_mm=0.3, wear_mm=0.2, across_mm=100.0, deep_mm=20.0, shaft_mm=8.0, supply_v=24.0, plate_mm=117.0, mu_high=0.3, ratio=282.0), **c)
a = B.build(o())
b, k = a['best'], B.KNOBS
print('  %.1f mm deep, %.0f across, %.2f kg; springs %.0f N; coil %.0f turns of %.2f mm, %.2f A at %.0f V, %.1f W hot; %d of %d tried fit' % (b['deep_mm'], b['across_mm'], b['kg'], b['springs_n'], b['turns'], b['wire_mm'], b['amp_hot'], 24, b['watt_hot'], a['good'], a['tried']))
check('A BRAKE FITS behind the motor, in 20 mm', a['fits'] and b['deep_mm'] <= 20.0 and abs(b['deep_mm'] - (b['back_mm'] + b['coil_mm'] + .5 + b['armature_mm'] + .3 + 3 + 3)) < 1e-9)
check('IT HOLDS BY ITS SPRINGS ALONE: %.2f N m with greasy faces, %.2f if the friction is 0.3' % (B.holds(b, 0.1), B.holds(b, 0.3)), abs(B.holds(b, 0.1) - 0.3) < 1e-12 and abs(B.holds(b, 0.3) - 0.9) < 1e-12)
r0, r1 = 4.0 + 3.0 + 0.5, 4.0 + 3.0 + 0.5 + b['pole_mm']
r2 = 50.0 - b['rim_mm']
a1, a2 = math.pi * (r1 ** 2 - r0 ** 2) * 1e-6, math.pi * (50.0 ** 2 - r2 ** 2) * 1e-6
flux = b['ampere_turns'] * B.MU0 / 0.5e-3 / (1 / a1 + 1 / a2)
check('ITS COIL DRAWS IT OPEN, reckoned the other way round, from ampere-turns to newtons: %.0f N against springs of %.0f' % (flux ** 2 / (2 * B.MU0) * (1 / a1 + 1 / a2), b['springs_drawn_n']), abs(flux ** 2 / (2 * B.MU0) * (1 / a1 + 1 / a2) / b['springs_drawn_n'] - 1.5) < 1e-9)
ohm = 1.72e-8 * 1.3 * b['turns'] * 2 * math.pi * sum(b['coil_ring_mm']) / 2 * 1e-3 / (math.pi / 4 * (b['wire_mm'] * 1e-3) ** 2)
check('the wire wound that way has %.0f ohm, so 24 V drive %.2f A through it' % (ohm, 24 / ohm), abs(24 / ohm - b['amp_hot']) < 1e-6)
check('less room, a wider gap or slipperier faces ask for more, until none fits and it says why', not B.build(o(deep_mm=16.0))['fits'] and 'deep' in B.build(o(deep_mm=16.0))['why_not'] and not B.build(o(across_mm=80.0))['fits']
      and B.build(o(gap_mm=0.5))['best']['watt_hot'] > b['watt_hot'] and not B.build(o(mu_low=0.05))['fits'] and B.build(o(mu_low=0.2))['best']['watt_hot'] < b['watt_hot'])
rope = 0.3 * 282.0 / 0.020
unit = dict(name='A', pull_n=1000.0, falls_most=4, **H.FM_55_501, rope_breaks_n=1e9, block_kg=1.0, hook_mm=[50.0, 500.0], hand_kg=1.0, fences=[dict(what='spring brake', side='motor', rope_n=rope)])
most = max(kg for kg in range(1, 1001) if H._hoist(dict(unit, fences=unit['fences'] + [dict(what='screw', side='load', rope_n=1e9)]), float(kg))[0])
check('AT THE ROPE it holds %.0f N through the unit\'s gears (282 to 1, drum of 20 mm): enough for all the unit lifts, %d kg; alone it is still no hoist' % (rope, most), H.held(unit, 100.0) != '' and most == 250, most)
inner, outer = b['bolt_circle_mm'] / 2 - 2.25, b['bolt_circle_mm'] / 2 + 2.25
check('FOUR M4 ON %.1f mm, clear of the pot and the disc, %.1f mm of ear left outside; on 95 mm they would stand in both' % (b['bolt_circle_mm'], b['ears_across_mm'] / 2 - outer), inner > 50.0 and b['ears_across_mm'] <= 117.0 and 95 / 2 - 2.25 < 50.0 and not B.build(o(plate_mm=105.0))['fits'])
hung = 100 * 9.80665 * 0.020
tooth = B.teeth(b['holds_most_output_nm'], 23.9, 0.04, hung)
check('SHUT ON THE MOVE it can hold %.0f N m at the output, but the teeth bear only %.1f: 100 kg hanging, %.1f, and a little for stopping them' % (b['holds_most_output_nm'], tooth, hung), abs(b['holds_most_output_nm'] - 253.8) < 0.1 and abs(tooth - hung - 0.4) < 0.05)
check('where the friction is from must be said', refused(lambda: B.build(o(mu_basis=''))) and refused(lambda: B.build({})))
j = B.brake_build(order_json=json.dumps(o()))
check('by name, as JSON', j['ok'] and j['fits'] and json.dumps(j) and not B.brake_build(order_json='{}')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
