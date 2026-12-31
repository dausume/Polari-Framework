"""Selftest of shelving.custom.arm_post.  From modules/: PYTHONPATH=.:.. python3 -m shelving.arm_post_selftest"""
import json
import sys

from shelving.custom import arm_post as A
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


o = lambda **c: dict(dict(arm='openarm-own-b7', shoulder_mm=400.0, nearest_mm=330.0, hold_mm=552.0, across_mm=617.0, shift_mm=0.6, load_factor=2.0), **c)
wood = lambda a: next((r for r in [a['best']] + a['others'] if r['kind'] == 'plywood'), None) if a['fits'] else None
for arm in ('openarm-own-a', 'openarm-own-b7', 'openarm-v2'):
    for up in (400.0, 697.0):
        r = wood(A.build(o(arm=arm, shoulder_mm=up)))
        print('  %-15s shoulder %.0f over the top: %s' % (arm, up, '%s, %.0f mm square, %.1f kg, %d strips; hand moves %.2f mm; %.0f N more on its leg' % (r['bar'], r['size_mm'], r['kg'], r['strips'], r['shift_mm'], r['leg_n']) if r else 'none'))
r = A.judge(o(), 'plywood-14')
s = F.bar('plywood-14')
by = (13.0 / 2 + 2.0) * F.G * 534.0 + 235.0 * 534.0 * (1 + 400.0 / 330.0)
check('BY HAND: an arm held out and stuck bends the post with %.0f N m, %.1f of %.1f MPa' % (by / 1000, r['mpa'], r['allow']), abs(r['moment_nmm'] - by) < 1e-6 and abs(r['mpa'] - 2 * by / s['z']) < 1e-9)


def bent(m, up, hold, ei, n=20000):
    """the same beam worked out step by step: curvature m x / hold between the holds, m above; no sinking at both holds -> (sideways, turned) at the top"""
    d = (up + hold) / n
    slope = y = 0.0
    at = None
    for i in range(n):
        x = (i + 0.5) * d
        k = m * min(x / hold, 1.0) / ei
        y += slope * d + k * d * d / 2
        slope += k * d
        if at is None and x + d / 2 >= hold - 1e-9:
            at = y / hold
    return y - at * (up + hold), slope - at


m = (13.0 / 2 + 2.0) * F.G * 534.0
u, v = bent(m, 400.0, 552.0, s['e'] * s['i'])
check('THE HAND MOVES %.2f mm, the same as a beam worked out in 20000 steps' % r['shift_mm'], abs(r['shift_mm'] - (u ** 2 + (v * 534.0) ** 2) ** 0.5) < 2e-3, (r['shift_mm'], u, v))
a = A.build(o())
check('it takes the lightest of each kind that does, and says why the others will not', a['fits'] and all(q['why'] for q in a['ruled_out']) and all(q['kg'] >= a['best']['kg'] for q in a['others']))
size = lambda **c: wood(A.build(o(**c)))['size_mm']
check('higher, stronger or more exact asks for a thicker post', size(shoulder_mm=697.0) >= size() >= size(arm='openarm-own-a') and size(shift_mm=0.2) > size())
check('what none can do is refused with the reason; so is a wrong order', not A.build(o(shift_mm=0.001))['fits'] and 'hand moves' in A.build(o(shift_mm=0.001))['why_not'] and refused(lambda: A.build(o(arm='x'))) and refused(lambda: A.build({'arm': 'openarm-own-a'})))
mid = lambda **c: dict(bar='plywood-8', span_mm=569.0, lift_mm=280.0, leg_mm=784.0, top_mm=24.0, **c)
for arm in ('openarm-own-a', 'openarm-own-b7'):
    for up in (300.0, 400.0):
        w = A.build(o(arm=arm, shoulder_mm=up, middle=mid()))
        r_ = wood(w)
        print('  IN THE MIDDLE %-15s shoulder %.0f: %s' % (arm, up, '%s, %.0f mm square, %.1f kg; hand moves %.2f mm; side bar %.1f, legs %.1f of %.1f MPa' % (r_['bar'], r_['size_mm'], r_['kg'], r_['shift_mm'], r_['beside']['bar_mpa'], r_['beside']['leg_mpa'], r_['beside']['allow']) if r_ else w['why_not']))
q = A.judge(o(middle=mid()), 'plywood-16')
w8, kg_ = F.bar('plywood-8'), 19.7 + 2.0 + (952.0 + 96.0) * F.bar('plywood-16')['kg_m'] / 1000
low = 2 * by / 552.0
check('HALF WAY FRONT TO BACK, by hand: %.0f N on the middle of the side bar bend it with %.1f MPa, the two legs with %.1f' % (low, q['beside']['bar_mpa'], q['beside']['leg_mpa']),
      abs(q['beside']['bar_mpa'] - (low + 2 * kg_ * F.G) * 569.0 / 4 / w8['z']) < 1e-9 and abs(q['beside']['leg_mpa'] - low / 2 * 280 * 504 / 784 / w8['z']) < 1e-9)
check('there the hand moves more, and a thin side bar is named', q['shift_mm'] > A.judge(o(), 'plywood-16')['shift_mm'] and any('side bar' in w for w in A.judge(o(middle=dict(mid(), bar='plywood-6')), 'plywood-16')['why']) and refused(lambda: A.build(o(middle={'bar': 'plywood-8'}))))
frame = dict(bays_mm=[460.0, 460.0], deep_mm=665.0, high_mm=880.0, lift_mm=280.0, cabinet_kg=[28.0, 28.0], top_kg=80.0, press_n=1000.0, push_n=200.0, sway_mm=3.0, sag_mm=2.0, load_factor=2.0, place_mm=0.5, hz_least=None,
             machines=[F.arm('openarm-own-b7', True, 330.0)])
x, y = F.judge(frame, 'plywood-8', False, F.STOCK), F.judge(dict(frame, leg_n=r['leg_n']), 'plywood-8', False, F.STOCK)
check('THE FRAME CARRIES IT: %.0f N more on the leg beside the post, %.1f instead of %.1f of %.1f MPa' % (r['leg_n'], y['leg_mpa'], x['leg_mpa'], y['brief_mpa']), not y['why'] and abs(y['leg_mpa'] - x['leg_mpa'] - 2 * r['leg_n'] / 48.0 ** 2) < 1e-9, y['why'])
j = A.post_build(order_json=json.dumps(o()))
check('by name, as JSON', j['ok'] and j['fits'] and json.dumps(j) and not A.post_build(order_json='{}')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
