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
o = lambda **c: dict(dict(bays_mm=[460.0, 460.0], deep_mm=665.0, high_mm=880.0, lift_mm=280.0, cabinet_kg=[28.0, 28.0], top_kg=40.0, press_n=500.0, push_n=200.0, sway_mm=3.0, sag_mm=2.0, load_factor=2.0, machines=[], place_mm=0.5, hz_least=None), **c)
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
check('IT CHOOSES bar and bracing for the loads, says why the others will not do, and offers both kinds of bar for the caller to price', a['fits'] and all(r['why'] for r in a['ruled_out']) and all(r['kg'] >= b['kg'] for r in a['others'])
      and {r['kind'] for r in [b] + a['others']} == {'plywood', 'slotted aluminium'}, [(r['bar'], r['why']) for r in a['ruled_out']])
for r in [b] + a['others']:
    print('  %s%s: %.1f kg, %.1f m, %s; sways %.1f mm, top bars bear %.1f MPa' % (r['bar'], ' braced' if r['braced'] else '', r['kg'], r['bar_m'], '%d strips on %d sheets' % (r['strips'], r['sheets_used']['6']['count']) if r['strips'] else 'bought bar', r['sway_mm'], r['top_mpa']))
w, m = F.bar('plywood-8'), F.bar('30-4')
check('A PLYWOOD BAR OF 48 x 48, BY HAND: without one outer layer 48 x 42, so %.2f kN m2 against %.2f for the 30 mm aluminium; its glue between joints %.0f mm apart lets it bear %.1f MPa, the wood alone would allow %.1f'
      % (w['e'] * w['i'] * 1e-9, m['e'] * m['i'] * 1e-9, w['stagger'], w['allow'], F.IN_PLANE['press'] * 0.6 / 1.3), abs(w['i'] - 48 * 42 ** 3 / 12) < 1e-6 and abs(w['stagger'] - 590 / 8) < 1e-9 and abs(w['lap_mpa'] - 1.78 * 0.6 / 1.3 * 590 / 8 / 6) < 1e-9
      and w['allow'] == min(w['lap_mpa'], F.IN_PLANE['press'] * 0.6 / 1.3), w)
c, sh = F.strips([('x', 2, 590.0), ('y', 3, 200.0)], w)
check('strips and sheets by hand: 2 bars of 590 and 3 of 200 make 16 + 12 strips, 7 on a sheet', (c, sh) == (28, 4), (c, sh))
hard = F.build(o(press_n=1000.0), F.STOCK)
p = next(r for r in [hard['best']] + hard['others'] if r['kind'] == 'plywood')
z = 42 * p['top_bar_high_mm'] ** 2 / 6.0
q_ = 40.0 * F.G / 920.0 / 2.0
check('MORE ONLY WHERE THE LOAD IS: pressed with 1000 N the plywood frame keeps its 48 mm bars and gets %.0f mm high ones under the top, %.1f kg on %d sheets; by hand %.1f MPa' % (p['top_bar_high_mm'], p['kg'], p['sheets_used']['6']['count'], 2 * (q_ * 460 ** 2 / 8 + 1000 * 460 / 4.0) / z),
      p['bar'] == 'plywood-8' and p['top_bar_high_mm'] == 80.0 and abs(p['top_mpa'] - 2 * (q_ * 460 ** 2 / 8 + 1000 * 460 / 4.0) / z) < 1e-9 and next(r for r in a['others'] if r['bar'] == 'plywood-8')['top_bar_high_mm'] == 48.0, p)
arm = lambda **c: dict(dict(name='arm', kg=20.0, moving_kg=10.0, reach_mm=600.0, held_kg=1.0, jolt_n=33.0, jam_n=0.0, shares_top=True), **c)      # MADE UP: no arm's weight is held by us
ask = F.machines_ask(o(machines=[arm(), arm()]))
check('MACHINES BY HAND: two arms that jolt with 33 N each push with 66 N at once; one weighs %.0f N on a bar with its arm stretched out' % ask['press_n'], abs(ask['push_n'] - 66.0) < 1e-9 and ask['kg'] == 40.0
      and abs(ask['press_n'] - F.G * (20 + (10 * 300 + 1 * 600) / 665.0)) < 1e-9)
one = F.judge(o(machines=[arm(), arm()]), 'plywood-8', False, F.STOCK)
k_ = 200.0 / F.judge(o(), 'plywood-8', False, F.STOCK)['sway_mm']
check('A MACHINE ASKS WHETHER IT STAYS PUT: the frame moves %.2f mm under them and rings %.1f times a second' % (one['machines_sway_mm'], one['hz']), abs(one['machines_sway_mm'] - 2 * 66.0 / k_) < 1e-9
      and abs(one['hz'] - (k_ * 1e3 / (40 + 40 + one['kg'] / 2)) ** 0.5 / 2 / math.pi) < 1e-9)
together, apart = (F.build(o(machines=[arm(shares_top=x), arm(shares_top=x)]), F.STOCK) for x in (True, False))
kg = lambda a_, kind: next((r['kg'] for r in [a_['best']] + a_['others'] if r['kind'] == kind and not r['braced']), None) if a_['fits'] else None
check('ARM AND WORK ON ONE TOP SWAY TOGETHER: then the plywood frame of %.0f kg will do; with the work standing apart it must be stiffer: %s' % (kg(together, 'plywood'), apart['best'] and '%s%s, %.0f kg' % (apart['best']['bar'], ' braced' if apart['best']['braced'] else '', apart['best']['kg'])),
      together['fits'] and not any('machines move' in w for r in together['ruled_out'] for w in r['why']) and any('machines move' in w for r in apart['ruled_out'] for w in r['why']) and (not apart['fits'] or apart['best']['kg'] > together['best']['kg']), apart['best'])
check('a frame that rings too slowly is refused by its reason; a machine moving more than it weighs is refused', any('rings' in w for r in F.build(o(hz_least=50.0), F.STOCK)['ruled_out'] for w in r['why']) and refused(lambda: F.build(o(machines=[arm(moving_kg=30.0)]), F.STOCK)))
real = F.build(o(press_n=1000.0, machines=[F.arm('openarm-v2', True, 534.0)] * 2), F.STOCK)
rp = next(r for r in [real['best']] + real['others'] if r['kind'] == 'plywood')
print('  two OpenArms and a person: %s%s, %.0f kg, top bars %.0f high, %d sheets; machines push %.0f N, move it %.1f mm, it rings %.1f times a second; a person sways it %.1f mm' % (
    rp['bar'], ' braced' if rp['braced'] else '', rp['kg'], rp['top_bar_high_mm'], rp['sheets_used']['6']['count'], rp['machines_push_n'], rp['machines_sway_mm'], rp['hz'], rp['sway_mm']))
check('REAL ARMS: two OpenArms push with 210 N at once, about as hard as a person; on one top with their work the plywood frame still does; every arm names its source, the OpenArm its speed too', abs(rp['machines_push_n'] - 2 * (89 ** 2 + 56 ** 2) ** 0.5) < 0.1 and '5 rad/s' in F.ARMS['openarm-v2']['source'] and all(x['source'] for x in F.ARMS.values()) and not rp['why'], rp['why'])
calm, shaken = F.judge(o(), 'plywood-8', False, F.STOCK), F.judge(o(machines=[arm(jolt_n=400.0, kg=0.0, moving_kg=0.0, held_kg=0.0)]), 'plywood-8', False, F.STOCK)
sec_ = F.bar('plywood-8')
check('THE LEGS ARE JUDGED BY WHOEVER PUSHES HARDER: 400 N of jolt, taken twice, against 200 of a person adds %.1f MPa to a leg; by hand' % (shaken['leg_mpa'] - calm['leg_mpa']), abs((shaken['leg_mpa'] - calm['leg_mpa']) - 2.0 * (800.0 - 200.0) / 6.0 * (880.0 - 96.0) / sec_['z']) < 1e-9)
own = {n: F.build(o(press_n=1000.0, machines=[F.arm('openarm-own-b7', True, 330.0)] * n), F.STOCK) for n in (1, 2, 3)}
wood = {n: next((r for r in ([x['best']] + x['others'] if x['fits'] else []) if r['kind'] == 'plywood'), None) for n, x in own.items()}
for n, w_ in wood.items():
    print('  %d OpenArm with our own 7 drives, pressing 330 mm out: %s' % (n, w_ and '%s%s, %.0f kg, %d sheets, top bars %.0f high, moves %.2f mm' % (w_['bar'], ' braced' if w_['braced'] else '', w_['kg'], w_['sheets_used']['6']['count'], w_['top_bar_high_mm'], w_['machines_sway_mm'])))
jam = F.judge(o(machines=[arm(jam_n=300.0, jolt_n=0.0, kg=0.0, moving_kg=0.0, held_kg=0.0)] * 2), 'plywood-8', False, F.STOCK)
check('OUR OWN DRIVES: heavier, gentler in motion, stronger when they press. A jammed arm presses together with a person, one arm at a time: by hand %.1f MPa more in a leg' % (jam['leg_mpa'] - calm['leg_mpa']),
      abs((jam['leg_mpa'] - calm['leg_mpa']) - 2.0 * 300.0 / 6.0 * (880.0 - 96.0) / sec_['z']) < 1e-9 and wood[1] is not None and F.ARMS['openarm-own-b7']['jolt_n'] < F.ARMS['openarm-v2']['jolt_n'] < F.ARMS['openarm-own-b7']['jam_n'], own[1])
near_ = F.arm('openarm-own-b7', True, 330.0)
check('PRESSING NEARER IN IS HARDER: 194 N at full reach are %.0f at 330 mm; a contact beyond the reach is refused' % near_['jam_n'], abs(near_['jam_n'] - 193.7 * 648.0 / 330.0) < 1e-9 and refused(lambda: F.arm('openarm-own-b7', True, 700.0)))
check('SHORT AND LASTING LOADS: a push or a jam may use %.1f MPa of the plywood bar, what stays for years %.1f (0.90 against 0.60); aluminium makes no difference' % (jam['brief_mpa'], jam['stays_mpa']), abs(jam['brief_mpa'] / jam['stays_mpa'] - 1.5) < 1e-9
      and F.judge(o(), '30-4', False, F.STOCK)['brief_mpa'] == F.judge(o(), '30-4', False, F.STOCK)['stays_mpa'])
stay = F.judge(o(top_kg=3000.0, press_n=0.0, push_n=0.0), 'plywood-8', False, F.STOCK)
check('a load that stays is held to the lasting figure', any('for years' in w for w in stay['why']), stay['why'])
fix = F.judge(o(anchor_n=800.0), 'plywood-8', False, F.STOCK)
h_ = fix['anchors']
check('HELD TO THE FLOOR: 800 N along one edge are %.0f N on each of three anchors, %d holes in all; rail and washer bear it (%s); without that word there are none' % (h_['each_n'], h_['count'], ', '.join('%.2f of %.1f' % v for v in h_['checks'].values())),
      h_['count'] == 6 and abs(h_['each_n'] - 800.0 / 3) < 1e-9 and h_['ok'] and not fix['why'] and F.judge(o(), 'plywood-8', False, F.STOCK)['anchors'] is None and F.judge(o(anchor_n=2e5), 'plywood-8', False, F.STOCK)['why'])
light = F.build(o(press_n=50.0, push_n=20.0, cabinet_kg=[5.0, 5.0], top_kg=5.0), F.STOCK)['best']
check('a light bench gets less: %.1f kg against %.1f' % (light['kg'], b['kg']), light['kg'] < b['kg'])
n = sum(c * l for _, c, l in b['cut'])
check('its cut list is all of it: %.1f m of bar' % (n / 1000), abs(n * F.bar(b['bar'])['kg_m'] * 1e-3 - b['kg']) < 1e-9 and sum(c for w, c, _ in b['cut'] if w == 'leg') == 6)
w_ = F.judge(o(), 'plywood-8', False, F.STOCK)
e_ = w_['end_sheets']
check('A PLYWOOD LEG IS LAPPED ONE WAY ONLY: front to back a sheet over each end holds the frame, %.0f N/mm by hand, its pieces cover both ends; the metal frame has none' % e_['k'],
      abs(e_['k'] - 2 * 620.0 * 6.0 * 665.0 / 832.0) < 1e-9 and abs(sum(c * x_ * y_ for c, x_, y_ in e_['pieces'][:1]) - 2 * 665.0 * 832.0) < 1e-6 and b['end_sheets'] is None and all(max(x_, y_) <= 590.0 and min(x_, y_) <= 390.0 for _, x_, y_ in e_['pieces']))
c_ = w_['corner']
weak = F.judge(o(push_n=1200.0), 'plywood-8', False, F.STOCK)
check('ITS CORNERS: %.2f of %.2f MPa in the glue, %.1f of %.1f in the half of the layers that runs on; pushed with 1200 N they are named as too weak' % (c_['mpa'], c_['allow'], c_['wood_mpa'], c_['wood_allow']), c_['ok'] and any('corner' in q for q in weak['why']))
bay = F.build(o(bays_mm=[460.0, 330.0, 460.0], cabinet_kg=[28.0, 0.0, 28.0]), F.STOCK)
bw = next(r for r in [bay['best']] + bay['others'] if r['kind'] == 'plywood')
check('A BAY WITHOUT A CABINET, for a cradle: the frame takes it; eight legs sway %.1f mm, less than six' % bw['sway_mm'], bay['fits'] and bw['sway_mm'] < w_['sway_mm'] and sum(c for w, c, _ in bw['cut'] if w == 'leg') == 8)
no = F.build(o(press_n=60000.0), F.STOCK)
check('what no bar holds is refused with the reason; so are a load missing and a lift above the top', not no['fits'] and no['why_not'] and refused(lambda: F.build(o(cabinet_kg=[28.0]), F.STOCK)) and refused(lambda: F.build(o(lift_mm=900.0), F.STOCK)), no)
import json  # noqa: E402
j = F.frame_build(order_json=json.dumps(o()))
check('by name and as JSON it gives the same, and words for a wrong order', j['ok'] and json.loads(json.dumps(j))['best']['bar'] == b['bar'] and not F.frame_build(order_json='{}')['ok'] and not F.frame_build(order_json='x')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
