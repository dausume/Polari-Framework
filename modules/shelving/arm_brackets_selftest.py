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
b = lambda **c: dict(dict(size_mm=130.0, thick_mm=None, hole_mm=80.0, rods_mm=107.0, rods_deg=0, rod_mm=6.6, bolts_mm=112.0, bolt_mm=6.6, tilt_nm=82.0, torque_nm=74.0, metal='aluminium', factor=1.5), **c)
p = B.base_plate(b())
check('THE PLATE OF JOINT 1, 130 x 130 with a hole of 80: %.0f mm of 5052 do, %.2f kg, %.0f MPa beside a rod, %.0f N on a bolt' % (p['thick_mm'], p['kg'], p['mpa'], p['bolt_pull_n']), p['ok'] and p['thick_mm'] == 10.0
      and abs(p['mpa'] - (1.5 * 82000 / 107 * 112 / 4) / ((25 - 6.6) * 100 / 6)) < 1e-9 and abs(p['bolt_pull_n'] - 1.5 * 82000 / 224) < 1e-9)
check('a plate as narrow as the maker\'s, 79, or a wider hole does not take the rods, and says so', 'edge' in B.base_plate(b(size_mm=79.0, bolts_mm=60.0))['why'][0] and any('middle hole' in w for w in B.base_plate(b(hole_mm=100.0))['why']))
u = lambda **c: dict(dict(torque_nm=74.0, tilt_nm=76.0, works_nm=17.0, hand_mm=314.0, shift_mm=0.3, elbow_mm=[-220.0, 30.0], free_mm=[[-40.0, 41.0], [-255.0, -185.0], [-5.0, 65.0]], body_mm=64.0, pins=dict(thick_mm=6.0), front_mm=40.0,
                      metal='aluminium', factor=1.5), **c)
a = B.upper_arm(u())
print('  upper arm: box %.0f x %.0f, back %.0f, sides %.0f, cover %.0f mm; %.2f kg; %.0f MPa, the hand moves %.2f mm' % (a['wide_mm'], a['deep_mm'], a['back_mm'], a['side_mm'], a['cover_mm'], a['kg'], a['mpa'], a['shift_mm']))
hit = lambda p, q: all(min(i[1], j[1]) - max(i[0], j[0]) > 1e-6 for i, j in zip(p, q))


def in_body(b):
    (p, q), (r, s_), (t, v) = b
    x_, y_ = min(max(0.0, p), q), min(max(0.0, r), s_)
    return v > 1e-6 and math.hypot(x_, y_) < 62.0 - 1e-6


S = list(a['solids'].items())
check('IT CLEARS the drive behind its flange and the room kept for joint 4, and its plates do not stand in one another', not any(in_body(b) for _, b in S) and not any(hit(b, ((-40, 41), (-255, -185), (-5, 65))) for _, b in S)
      and not any(hit(p, q) for i, (_, p) in enumerate(S) for _, q in S[i + 1:]), S)
sq = B._box(50.0, 50.0, 2.0, 2.0, 2.0)
check('THE BOX BY HAND: a square tube 50 x 2 has %.0f mm4 bending and %.0f twisting' % (sq['ix'], sq['j']), abs(sq['ix'] - (50 ** 4 - 46 ** 4) / 12) < 1e-6 and abs(sq['j'] - 48 ** 3 * 2) < 1e-6 and abs(sq['ix'] - sq['iy']) < 1e-6)
flat = (81 + 2 * a['side_mm']) * a['back_mm'] ** 3 / 3.0
check('CLOSED IT TWISTS %.0f times less than its back plate alone, open' % (a['section']['j'] / flat), a['section']['j'] > 20 * flat)
check('a stiffer wish asks for more metal; no room in front, and it says what is missing', B.upper_arm(u(shift_mm=0.05)).get('kg', 99) > a['kg'] and not B.upper_arm(u(front_mm=10.0))['ok'] and not B.upper_arm(u(shift_mm=0.001))['ok'] and 'hand' in B.upper_arm(u(shift_mm=0.001))['why'])
arm8 = B.upper_arm(u(pins=dict(thick_mm=8.0)))
sh = lambda **c: dict(dict(torque_nm=74.0, tilt_nm=87.0, hole_mm=92.0, rods_mm=107.0, rod_mm=6.6, ring_mm=120.0, back_mm=37.0, front_mm=9.0, foot_mm=[64.0, 72.0], axis_z_mm=30.0, circle_mm=32.0, screw_mm=5.0, neck_mm=None, arm=arm8,
                      swing_deg=[10.0, 190.0], air_mm=1.5, metal='aluminium', factor=1.5), **c)
q = B.shoulder(sh())
print('  upper arm with 8 mm at the flange: %.2f kg; shoulder: %s' % (arm8['kg'], 'ring %.0f thick, neck %.0f wide, foot %.0f high, %.2f kg from a block of %.0f x %.0f x %.0f; %s' % (q['thick_mm'], q['neck_mm'], q['foot_high_mm'], q['kg'], *q['block_mm'], ', '.join('%s %.0f' % v for v in q['mpa'].items())) if q['ok'] else q['why']))
check('THE SHOULDER PIECE holds and the arm swings clear of it, 190 degrees one way and 10 the other', q['ok'] and q['neck_mm'] >= q['foot_high_mm'])
run_ = B.swept(arm8, [10.0, 190.0], 0.0)
grid = [(x, y_, z) for x in range(-61, 73, 3) for y_ in range(-61, 62, 3) for z in (q['z_mm'][0], 37.0) if 46 <= math.hypot(x, y_) <= 60 or (30 < x and math.hypot(x, y_) > 46 and abs(y_) <= q['neck_mm'] / 2)]
check('point by point: none of %d points of ring, neck and foot is ever run over; a square plate instead of the ring would be' % len(grid), not any(run_(*g) for g in grid) and run_(-58.0, -58.0, 30.0) and run_(-58.0, 58.0, 30.0), ([g for g in grid if run_(*g)][:5], [run_(i * 58.0, k * 58.0, 30.0) for i in (-1, 1) for k in (-1, 1)]))
two = B.shoulder_two(sh(), q)
print('  in two pieces: ring of %.0f plate, angle from %.0f x %.0f x %.0f; %s; chips %.0f cm3 instead of %.0f' % (two['ring_t_mm'], *two['foot_block_mm'], ', '.join('%s %.0f' % v for v in two['mpa'].items()), two['chips_cm3'], two['chips_one_block_cm3']))
check('THE SHOULDER IN TWO PIECES holds, with a fifth of the chips; an M5 bears %.0f N by hand' % two['bolt_n'], two['ok'] and B.BOLTS_Y[0] - B.BOLTS_Y[1] > 8.5 and two['chips_cm3'] < 0.2 * two['chips_one_block_cm3']
      and abs(two['bolt_n'] - (1.5 * 87000 / 6.5 / 4 + 1.5 * 74000 * 33 / (2 * (33 ** 2 + 23.5 ** 2)))) < 1e-6)
check('it does not start from a shoulder that fails, nor from thinner plate', not B.shoulder_two(sh(), dict(q, ok=False))['ok'] and not B.shoulder_two(sh(), q, 10.0)['ok'])
check('a neck too wide, a swing too far toward the post, a ring too large: each is named', 'neck' in B.shoulder(sh(neck_mm=115.0))['why'][0] and not B.shoulder(sh(swing_deg=[70.0, 190.0]))['ok'] and 'ring' in B.shoulder(sh(ring_mm=135.0))['why'][0])
e = lambda **c: dict(dict(torque_nm=34.0, tilt_nm=49.0, down_n=45.0, seats_mm=[-36.0, 31.5], side_mm=4.0, holder_mm=8.0, rods_mm=107.0, rod_mm=6.6, hole_mm=90.0, ring_mm=120.0, lap_y_mm=[-168.0, -108.0], lap_z_mm=[0.0, 65.0], journal_mm=18.0,
                      bearing_mm=20.0, bearing_mpa=7.0, bearing_basis='ASSUMED: a sintered bronze bush turning slowly', metal='aluminium', factor=1.5), **c)
x = B.elbow_end(e(), arm8)
print('  elbow end: %.0f N on either side; %s' % (x['pair_n'], ', '.join('%s %.0f' % v for v in x['mpa'].items())))
check('THE ELBOW IS HELD ON BOTH SIDES: 49 N m of tilt over 67.5 mm and the weight, by hand %.0f N' % x['pair_n'], x['ok'] and abs(x['pair_n'] - 1.5 * (49000 / 67.5 + 45)) < 1e-9, x['why'])
flat_ = 1.5 * 49000 / (65 * 4 ** 2 / 6)
check('held on the left alone the side plate would be bent with %.0f MPa: that is what the bearing on the right is for' % flat_, flat_ > B.USE * 193)
check('a side plate too thin, seats too near one another: named', not B.elbow_end(e(side_mm=1.0), arm8)['ok'] and not B.elbow_end(e(seats_mm=[-36.0, -26.0]), arm8)['ok'])
# along the forearm: econ 2026-12-31, 115 N sideways at the tips of the narrow tray fingers, 428 below the elbow
ALONG = [[0.0, 49.0, 34.0], [42.0, 44.0, 31.0], [100.0, 38.0, 26.0], [158.0, 31.0, 22.0], [216.0, 24.0, 17.0]]
fa = lambda **c: dict(dict(loads=ALONG, six_nm=17.4, past_mm=8.0, root_screw_mm=4.0, torque_nm=34.0, tilt_nm=49.0, elbow_mm=[-220.0, 30.0], six_mm=[-320.0, 100.0], wrist_mm=[-436.0, 30.0], root_r_mm=22.0, root_x_mm=[-18.0, 19.0], plate_from_mm=30.0, body_mm=60.0, hole_mm=90.0, ring_mm=120.0,
                       rods_mm=107.0, rod_mm=6.6, wide_mm=44.0, fork_mm=[-20.0, 19.0], cheek_mm=10.0, bush_mm=[16.0, 20.0], wrist_n=880.0, metal='aluminium', factor=1.5), **c)
r_ = B.forearm(fa())
print('  forearm: plate %.0f mm, bars %.0f and %.0f mm; %s; %s' % (r_['plate_mm'], r_['first_mm'], r_['second_mm'], ', '.join('%s %.0f' % v for v in r_['mpa'].items()), r_['why']))
t2 = r_['plate_mm']
flat = B.slanting(10.0, 40.0, 1000.0, 0.0, 0.0)
check('A SLANTING BAR IS TWISTED TOO: flat on its way only bent, %.2f MPa by hand; at 90 degrees only twisted, %.2f' % (flat, B.slanting(10.0, 40.0, 1000.0, 0.0, 1.0)), abs(flat - 1000 / (40 * 100 / 6)) < 1e-12 and abs(B.slanting(10.0, 40.0, 1000.0, 0.0, 1.0) - math.sqrt(3) * 3 * 1000 / 4000) < 1e-12)
heavy_ = B.forearm(fa(loads=[[0.0, 49.0, 34.0]], past_mm=15.0))          # nothing thinned past the bridge
ring_ = lambda q: q['mpa']['the ring beside the housing']
check('THE FOREARM HOLDS with a plate of %.0f mm, twist and all; the loads falling toward the hand spare its ring: %.0f MPa, with the elbow\'s load all the way %.0f' % (t2, ring_(r_), ring_(heavy_)),
      r_['ok'] and t2 == 12.0 and heavy_['plate_mm'] == t2 and ring_(heavy_) > ring_(r_), (r_['why'], heavy_['why'], heavy_['plate_mm']))
check('SIX M4 AT THE ROOT, as econ asks for a margin of 2: M3 would bear %.0f of 480 MPa, M4 %.0f' % (B.forearm(fa(root_screw_mm=3.0))['mpa']['a screw of the root'], r_['mpa']['a screw of the root']), r_['mpa']['a screw of the root'] < 240 < B.forearm(fa(root_screw_mm=3.0))['mpa']['a screw of the root'])
check('no room for its screws, a drive too near the hand, more tilt: named or thicker', 'M5' in B.forearm(fa(body_mm=80.0))['why'][0] and any('bridge' in w for w in B.forearm(fa(wrist_mm=[-400.0, 60.0]))['why']) and B.forearm(fa(loads=[[h, 1.6 * u, v] for h, u, v in ALONG]))['plate_mm'] > t2)
wide_ = B.base_plate(b(hole_mm=86.0))
check('JOINT 1 WITH LARGER BEARINGS (housing 82, econ 2026-12-31): a hole of 86 in the same plate, %.0f mm thick, %.0f MPa' % (wide_['thick_mm'], wide_['mpa']), wide_['ok'] and wide_['thick_mm'] == 10.0)
turned = B.base_plate(b(hole_mm=86.0, rods_deg=45, thick_mm=10.0))
gap_ = 56.0 * math.sqrt(2.0) - 53.5
check('ITS RODS TOWARD THE CORNERS, as on the rail cradle and on the drive unit: beside the bolts, %.1f mm off, the same plate bends with %.0f MPa instead of %.0f, by hand; another angle is refused' % (gap_, turned['mpa'], wide_['mpa']), turned['ok'] and turned['mpa'] < wide_['mpa'] / 2
      and abs(turned['mpa'] - 1.5 * 82000 / 107 * gap_ / ((2 * gap_ - 6.6) * 100 / 6)) < 1e-9 and all(abs(abs(x) - abs(y)) < 1e-9 and abs(math.hypot(x, y) - 53.5) < 1e-9 for x, y in turned['rods']) and refused(lambda: B.base_plate(b(rods_deg=30))))
wr = lambda **c: dict(dict(torque_nm=18.5, crank_mm=36.0, rod_mm=5.0, rod_long_mm=135.5, most_deg=50.0, pivot_mm=6.0, offset_mm=8.0, crank_t_mm=8.0, crank_wide_mm=16.0, hub_mm=14.0, shaft_mm=16.0, pin_mm=5.0, stop_mm=6.0, stop_r_mm=16.0,
                       metal='aluminium', factor=1.5), **c)
z_ = B.wrist(wr())
print('  wrist: %.0f N in a rod, buckles at %.0f; %s' % (z_['rod_n'], z_['buckles_n'], ', '.join('%s %.0f' % v for v in z_['mpa'].items())))
check('THE WRIST HOLDS with pivots of 6 mm; 4 mm ones, standing out on one side, would bend with %.0f MPa' % B.wrist(wr(pivot_mm=4.0))['mpa']['a pivot'], z_['ok'] and 'pivot' in B.wrist(wr(pivot_mm=4.0))['why'][0] and abs(z_['rod_n'] - 1.5 * 18500 / 72 / math.cos(math.radians(50))) < 1e-9)
check('thin rods buckle, and it says so', any('buckles' in w for w in B.wrist(wr(rod_mm=2.5))['why']))
lt = lambda **c: dict(dict(arm=arm8, works_nm=17.0, hand_mm=314.0, shift_mm=0.5, tilt_nm=76.0, torque_nm=74.0, back_left_mm=3.0, pair_n=x['pair_n'], holder_left_mm=5.0, ring_mm=120.0,
                       hole_mm=90.0, elbow_torque_nm=35.0, shaft_mm=16.0, bore_mm=8.0, wrist_nm=18.5, metal='aluminium', factor=1.5), **c)
l_ = B.lighter(lt())
print('  lighter: hand moves %.2f mm; %s' % (l_['shift_mm'], ', '.join('%s %.0f' % v for v in l_['mpa'].items())))
check('WHAT IS MILLED AWAY IS NOT MISSED: back plate down to 3 mm, holder to 5, shaft bored 8', l_['ok'], l_['why'])
check('too much of it is refused by name', all(any(n in w for w in B.lighter(lt(**c))['why']) for n, c in (('hand', dict(back_left_mm=0.4)), ('shaft', dict(bore_mm=14.0)))))
eo = dict(arm=arm8, tilt_nm=76.0, long_mm=210.0, flange_mm=2.0, end_mm=9.0, metal='aluminium', factor=1.5)
g_ = B.edges(eo)
print('  edges: %.0f N a mm, %d M4 on each of four edges, %.0f apart, %.0f N each; %s' % (g_['flow_n_mm'], g_['screws'], g_['pitch_mm'], g_['each_n'], ', '.join('%s %.0f' % v for v in g_['mpa'].items())))
check('THE EDGES HAND THE TWIST ROUND: by hand %.1f N a mm' % (114000 / 2 / arm8['section']['ring']), g_['ok'] and abs(g_['flow_n_mm'] - 114000 / 2 / arm8['section']['ring']) < 1e-9 and g_['pitch_mm'] <= 40 and B.edges(dict(eo, tilt_nm=250.0))['screws'] > g_['screws'])
rc = lambda **c: dict(dict(kg=18.5, push_n=139.0, tilt_nm=87.0, torque_nm=74.0, body_mm=58.5, air_mm=2.5, cheek_mm=10.0, high_mm=130.0, long_mm=230.0, saddle_mm=8.0, rails_mm=200.0, carriages_mm=150.0, rods_mm=107.0, rod_mm=6.6,
                       hole_mm=86.0, screw_mm=5.0, edge_mm=9.0, carriage_n=1500.0, carriage_basis='ASSUMED: half of what small profile rail carriages are usually sold for; go by the maker', metal='aluminium', factor=1.5), **c)
k_ = B.rail_cradle(rc())
print('  rail cradle: base plate %.0f x %.0f x %.0f, %.0f N on the hardest carriage, %.2f kg; %s' % (*k_['plate_size_mm'], k_['plate_mm'] or 0, k_['carriage_n'], k_['kg'], ', '.join('%s %.0f' % v for v in k_['mpa'].items())))
check('THE ARM ON ITS RAIL: the cradle holds; a carriage by hand', k_['ok'] and abs(k_['carriage_n'] - 1.5 * (87000 / 300 + 74000 / 400 + (18.5 * 9.80665 + 139) / 4)) < 1e-6, k_['why'])
check('thin cheeks, weak carriages, a saddle too thin: named', all(any(n in w for w in B.rail_cradle(rc(**c))['why']) for n, c in (('too thin for M5', dict(cheek_mm=6.0)), ('carriage', dict(carriage_n=300.0)), ('saddle', dict(saddle_mm=2.0)))))
check('what is not stated is asked for', refused(lambda: B.flange({})) and refused(lambda: B.flange(f('joint1', pins=1))) and refused(lambda: B.base_plate({})) and refused(lambda: B.upper_arm({})) and refused(lambda: B.shoulder({})))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
