"""Selftest of shelving.custom.scale_transfer.  From modules/: PYTHONPATH=.:.. python3 -m shelving.scale_transfer_selftest"""
import sys

from shelving.custom import scale_transfer as T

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


b = T.beam(50.0, 800.0, 300.0, 25.0, 25000.0, 2200.0)
check('THE DOCUMENT\'S SHELF comes out as it says: %.2f MPa, %.2f mm, %.1f kg of its own; 4 MPa over that is %.2f times' % (b['stress_mpa'], b['sag_mm'], b['own_kg'], 4 / b['stress_mpa']),
      round(b['stress_mpa'], 2) == 1.98 and round(b['sag_mm'], 2) == 0.42 and round(b['own_kg'], 1) == 13.2 and round(4 / b['stress_mpa'], 2) == 2.02)
s = {x['name']: x for x in T.SOURCES}
prism, plate = s['source-le-chi-2019-prism'], s['source-le-chi-2019-plate']
check('SMALLER IS NOT SIMPLY STRONGER: the same mix, half as thick and much wider, bore %.0f %% of the small bar' % (100 * plate['most'] / prism['most']), plate['thick'] < prism['thick'] and plate['most'] < 0.55 * prism['most'])
ours = dict(thick=6.0, wide=69.0, span=82.4, grain=2.0, reinforcement='', notched=False)
t = {n: T.transfer(x, ours) for n, x in s.items()}
check('no published strength carries over to our drawer floor, each says why, and each still teaches something', all(not x['strength_usable'] and x['differs'] and x['carries'] for x in t.values()), t)
same = T.transfer(plate, dict(thick=20.0, wide=180.0, span=300.0, grain=1.25, reinforcement='', notched=False))
check('for a plate like the one tested it does, and only then', same['strength_usable'] and not same['differs'] and not T.transfer(plate, dict(thick=20.0, wide=180.0, span=300.0, grain=1.25, reinforcement='steel', notched=False))['strength_usable'])
check('a test read only in its abstract never lends a figure', all(x['first_crack'] is None and x['most'] is None for x in T.SOURCES if x['read'] != 'whole') and any('abstract' in w for w in t['source-salento-2025-beams']['differs']))
check('three grains: 2 mm sand asks for 6 mm, 1.25 for 3.75', T.least_thickness(2.0) == 6.0 and T.least_thickness(1.25) == 3.75 and refused(lambda: T.least_thickness(0)))
f = T.size_fit([(h, 5.0 * (1 + 3.0 / h)) for h in (6.0, 6.0, 12.0, 24.0)])
check('OUR OWN BARS: a made-up set is found again, 5 MPa and a layer of 3 mm; nothing is said outside the thicknesses tested; two are too few', abs(f['thick_mpa'] - 5) < 1e-9 and abs(f['layer_mm'] - 3) < 1e-9 and f['smaller_is_stronger'] and abs(f['at'](10.0) - 6.5) < 1e-9
      and refused(lambda: f['at'](3.0)) and refused(lambda: T.size_fit([(6.0, 5.0), (12.0, 4.0)])))
check('and if ours, too, grow weaker when thinner, it says so', not T.size_fit([(6.0, 4.0), (12.0, 5.0), (24.0, 5.5)])['smaller_is_stronger'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
