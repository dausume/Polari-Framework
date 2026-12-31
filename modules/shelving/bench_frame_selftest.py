"""Selftest of shelving.custom.bench_frame.  From modules/: PYTHONPATH=.:.. python3 -m shelving.bench_frame_selftest"""
import math
import sys

from shelving.custom import bar_unit as B
from shelving.custom import bench_frame as F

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


#: two cabinets as econ's five-printer bench has them; press, push, sway and sag are MADE UP for this selftest, not design loads
o = lambda **c: dict(dict(bays_mm=[460.0, 460.0], deep_mm=665.0, high_mm=880.0, lift_mm=280.0, cabinet_kg=[28.0, 28.0], top_kg=40.0, press_n=500.0, push_n=200.0, sway_mm=3.0, sag_mm=2.0, load_factor=2.0), **c)
s = F.bar('20x20-4')
check('the bar is the one of the T-slot shelf', abs(s['i'] - B.section('t-slot')['ixx_mm4']) < 1e-6 and s['size'] == 20.0)
a = F.build(o(), F.STOCK)
b = a['best']
print('  best: %s%s, %.1f kg of bar, %d parts; sways %.1f mm, sags %.1f mm, a leg bears %.0f N' % (b['bar'], ', braced with wire' if b['braced'] else '', b['kg'], b['parts'], b['sway_mm'], b['sag_mm'], b['leg_n']))
for r in a['ruled_out']:
    print('  not %s%s: %s' % (r['bar'], ' braced' if r['braced'] else '', '; '.join(r['why'])))
thin = {(r['bar'], r['braced']): r for r in a['ruled_out'] + [a['best']] + a['others']}
x, y = F.judge(o(), '20x20-4', False, F.STOCK), F.judge(o(), '20x20-4', True, F.STOCK)
leg = 880.0 - 40.0
check('SWAY BY HAND: six legs, each 3 E I / h3, pushed with 200 N give %.0f mm; crossed wires cut that to %.1f' % (x['sway_mm'], y['sway_mm']), abs(x['sway_mm'] - 200.0 / (6 * 3 * 68900.0 * s['i'] / leg ** 3)) < 1e-9 and y['sway_mm'] < x['sway_mm'] / 10)
check('IT CHOOSES bar and bracing for the loads, says why the others will not do, and offers fewer parts for more weight', a['fits'] and all(r['why'] for r in a['ruled_out']) and all(r['parts'] < b['parts'] and r['kg'] >= b['kg'] for r in a['others']))
light = F.build(o(press_n=50.0, push_n=20.0, cabinet_kg=[5.0, 5.0], top_kg=5.0), F.STOCK)['best']
check('a light bench gets less: %.1f kg against %.1f' % (light['kg'], b['kg']), light['kg'] < b['kg'])
n = sum(c * l for _, c, l in b['cut'])
check('its cut list is all of it: %.1f m of bar' % (n / 1000), abs(n * F.bar(b['bar'])['area'] * 2700e-9 - b['kg']) < 1e-9 and sum(c for w, c, _ in b['cut'] if w == 'leg') == 6)
no = F.build(o(press_n=60000.0), F.STOCK)
check('what no bar holds is refused with the reason; so are a load missing and a lift above the top', not no['fits'] and no['why_not'] and refused(lambda: F.build(o(cabinet_kg=[28.0]), F.STOCK)) and refused(lambda: F.build(o(lift_mm=900.0), F.STOCK)), no)
import json  # noqa: E402
j = F.frame_build(order_json=json.dumps(o()))
check('by name and as JSON it gives the same, and words for a wrong order', j['ok'] and json.loads(json.dumps(j))['best']['bar'] == b['bar'] and not F.frame_build(order_json='{}')['ok'] and not F.frame_build(order_json='x')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
