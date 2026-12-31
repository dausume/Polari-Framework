"""Selftest of shelving.custom.arm_brackets.  From modules/: PYTHONPATH=.:.. python3 -m shelving.arm_brackets_selftest"""
import math
import sys

from shelving.custom import arm_brackets as B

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


# the faces of plan A as econ settled them 2026-12-31 (computed, nothing built)
FACES = dict(joint1=dict(torque_nm=74.0, tilt_nm=82.0, screws=6, screw_mm=5.0, circle_mm=32.0), joint2=dict(torque_nm=74.0, tilt_nm=76.0, screws=6, screw_mm=5.0, circle_mm=32.0),
             joint4=dict(torque_nm=35.0, tilt_nm=45.0, screws=6, screw_mm=3.0, circle_mm=27.0), joint6=dict(torque_nm=18.5, tilt_nm=14.0, screws=6, screw_mm=3.0, circle_mm=27.0))
PINS = dict(joint1=(2, 8.0), joint2=(2, 8.0), joint4=(2, 8.0), joint6=(2, 4.0))
f = lambda n, **c: dict(dict(FACES[n], pins=PINS[n][0], pin_mm=PINS[n][1], metal='aluminium', thick_mm=None, factor=1.5), **c)
a = B.flange(f('joint1', thick_mm=8.0))
web = 2 * 16 * math.sin(math.radians(15)) - 4 - 2.75
check('BY HAND, joint 1: two pins of 8 mm bear %.0f N each and leave %.2f mm of metal to the screw holes: %.0f MPa in it at 8 mm thick, more than allowed' % (a['pin_n'], a['web_mm'], a['tear_mpa']),
      abs(a['pin_n'] - 1.5 * 74000 / 2 / 16) < 1e-9 and abs(a['web_mm'] - web) < 1e-12 and abs(a['tear_mpa'] - a['pin_n'] / (2 * web * 8)) < 1e-9 and not a['ok'])
best = {}
for n in FACES:
    o_ = {k: v for k, v in f(n).items() if k not in ('pins', 'pin_mm')}
    asked, rows = B.flange(f(n)), B.pins(o_)
    best[n] = rows[0]
    print('  %s: with %d pins of %.0f mm the plate must be %.0f thick; best %d pins of %.0f mm, %.0f thick, %.1f mm of metal left, pins of at least %.0f MPa' % (n, *PINS[n], asked['thick_mm'], best[n]['pins'], best[n]['pin_mm'], best[n]['thick_mm'], best[n]['web_mm'], best[n]['pin_yield_least']))
check('MORE AND THINNER PINS make thinner brackets, never thicker ones', all(best[n]['thick_mm'] <= B.flange(f(n))['thick_mm'] for n in FACES) and best['joint1']['thick_mm'] < B.flange(f('joint1'))['thick_mm'])
soft = B.pins({k: v for k, v in f('joint1').items() if k not in ('pins', 'pin_mm')}, pin_yield=140.0)
check('pins of soft steel (DC01, 140 MPa) would have to be thick or many', all(r['pin_yield_least'] <= 140.0 for r in soft) and (not soft or soft[0]['thick_mm'] >= best['joint1']['thick_mm']))
b = lambda **c: dict(dict(size_mm=130.0, thick_mm=None, hole_mm=80.0, rods_mm=107.0, rod_mm=6.6, bolts_mm=112.0, bolt_mm=6.6, tilt_nm=82.0, torque_nm=74.0, metal='aluminium', factor=1.5), **c)
p = B.base_plate(b())
check('THE PLATE OF JOINT 1, 130 x 130 with a hole of 80: %.0f mm of 5052 do, %.2f kg, %.0f MPa beside a rod, %.0f N on a bolt' % (p['thick_mm'], p['kg'], p['mpa'], p['bolt_pull_n']), p['ok'] and p['thick_mm'] == 10.0
      and abs(p['mpa'] - (1.5 * 82000 / 107 * 112 / 4) / ((25 - 6.6) * 100 / 6)) < 1e-9 and abs(p['bolt_pull_n'] - 1.5 * 82000 / 224) < 1e-9)
check('a plate as narrow as the maker\'s, 79, or a wider hole does not take the rods, and says so', 'edge' in B.base_plate(b(size_mm=79.0, bolts_mm=60.0))['why'][0] and any('middle hole' in w for w in B.base_plate(b(hole_mm=100.0))['why']))
check('what is not stated is asked for', refused(lambda: B.flange({})) and refused(lambda: B.flange(f('joint1', pins=1))) and refused(lambda: B.base_plate({})))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
