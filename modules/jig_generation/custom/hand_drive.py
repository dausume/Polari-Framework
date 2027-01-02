"""
@module jig_generation.custom.hand_drive

THE HOUSING OF OUR OWN GRIPPER DRIVE in OpenArm's hand, its finger plate and its covers, from numbers (hand frame, mm: x along the wrist's axis, y from it down to the fingers (negative), z to the front; origin on the wrist's axis).
A worm beside the wheel on the finger's shaft, both in one housing split at the worm's axis; it stands where the bought motor stood: five feet on the maker's base, four posts up to the wrist plate, which that motor used to carry.
A spur pair brings the turn from a wheel that runs free on the wrist's shaft. The gears themselves: custom.gear figures in `gears`, teeth drawn by mech_gearbox; the thread of the worm is a true helix and is not drawn here.

Covers: a cap over the spur with a band round the wrist's wheel (turns with the hand, snaps on a post from the side), a shield before that wheel with a tunnel for the pinion (stands on the forearm; drawn with the rod along +y, to be turned by rod_deg round the wrist's axis),
a shield round the worm's wheel. The soft cover between cap and shield is jgn-fold-cover.
MODEL, NOT MEASURED. The finger plate is changed from the maker's (CERN-OHL-S-2.0) and stays under that licence.
"""
import json
import math
import os

from jig_generation.custom.arm_tools import _box, _cut, _cyl, _fuse, _prism, knobs
from jig_generation.custom.hand_fingers import HAND_FINGER, hull
from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-handdrive-1'
HAND_DRIVE = dict(
    worm_at_mm=[-38.25, 12.4], worm_r_mm=12.7, worm_x_mm=[8.0, 28.0], worm_bearing_mm=[8.0, 5.0], disc_r_mm=10.4, wheel_at_mm=[18.0, -68.0], wheel_r_mm=20.5, wheel_z_mm=[4.15, 20.95], hub_bearing_mm=[12.0, 5.0], hub_r_mm=7.5, hub_flange_mm=[15.5, 3.5], hub_bore_mm=2.5,
    hub_pins_mm=[[30.0, -70.1], [10.2, -77.3]], key_mm=[4.0, 12.0], block_y_mm=[-52.5, -24.5], block_x_mm=[1.0, 35.5], high_mm=[-2.0, 26.4], bridge_x_mm=[3.0, 33.0], bridge_y_mm=[-83.0, -50.0], bridge_low_mm=4.1, bridge_high_mm=21.0,
    screws_mm=[[5.5, -27.6], [30.5, -27.6], [-4.0, -56.0], [42.0, -66.0]], screw_mm=2.5, feet_mm=[[39.7, -55.5], [-3.6, -55.5], [18.0, -43.0], [39.7, -80.5], [-3.6, -80.5]], foot_z_mm=-7.9, post_mm=[[31.5, -81.5], [4.5, -81.5], [4.5, -54.5], [31.5, -54.5]], post_to_mm=37.1, post_r_mm=4.0,
    spur_r_mm=19.1, spur_x_mm=[33.8, 38.8], base_r_mm=28.5, plate_z_mm=[-27.9, -21.9],
    wrist_wheel_r_mm=23.1, band_mm=[23.9, 25.1], band_x_mm=[33.2, 39.8, 44.0], pinion_way_deg=[-59.0, 89.0], cap_wall_mm=1.5, cap_end_mm=[42.4, 44.0], rod_deg=15.19, cover_at_r_mm=29.6, cover_hand_deg=127.5, cover_arm_side_mm=13.4, groove_r_mm=1.75, groove_slot_mm=1.3,
    shield_r_mm=23.2, shield_x_mm=[42.0, 43.2], tunnel_mm=[7.5, 1.0, 52.0], sleeve_r_mm=10.4, block_from_mm=27.7)
#: what runs in it; margins and grip: AI-Notes plan SHARED_SUBASSEMBLY_PLAN, 2027-01-02
GEARS = dict(worm='module 1.25, one thread, 22 across', wheel='30 teeth, bronze', spur='44 on the wrist, 36 on the worm, module 1, face 5', bevel='44 and 14, module 0.8, face 5', elbow='5 : 1 planetary and 14 / 26', whole=716.0)


def _cx(k, r, a, b, at=None):
    y, z = at or k['worm_at_mm']
    return _cyl(r, b - a, (a, y, z), (1, 0, 0))


def _cz(r, a, b, at):
    return _cyl(r, b - a, (at[0], at[1], a))


def _b(x, y, z):
    return _box(*x, *y, *z)


def _after(body, *tools):
    """cut one after the other: tools that touch along a cylinder, glued together first, break the cut"""
    for t in tools:
        body = dict(kind='cut', base=body, tool=t)
    return body


def planes(box, cuts, name):
    """a box cut down by planes: [(normal, point)], the part on the far side of the normal stays"""
    (x, y, z) = box
    rows = [dict(name=name + '-0', family='primitive', primitive_kind='box', parameters_json=json.dumps(dict(size=[(q[1] - q[0]) / 10 for q in box], center=[(q[1] + q[0]) / 20 for q in box])))]
    for i, (n, p) in enumerate(cuts):
        q = [0.0] * 16
        q[3], q[7], q[11], q[15] = n[0] / 2, n[1] / 2, n[2] / 2, -sum(a * b for a, b in zip(n, p)) / 10
        rows.append(dict(name='%s-%d' % (name, i + 1), family='quadric', quadric_matrix_json=json.dumps(q)))
    rows.append(dict(name=name, family='csg', csg_json=json.dumps(dict(op='intersection', shapes=[r['name'] for r in rows])), bounds_json=json.dumps([[v / 10 for v in q] for q in box])))
    return dict(kind='csg', rows=rows, shape_ref=name)


def _way(deg):
    a = math.radians(deg)
    return (0.0, math.cos(a), math.sin(a)), (0.0, -math.sin(a), math.cos(a))


def strip(deg, r, side, x, name):
    """a bar that points away from the wrist's axis at deg: from r[0] to r[1] outward, side[0] to side[1] across, x along the axis"""
    out, across = _way(deg)
    neg = lambda v: tuple(-c for c in v)  # noqa: E731
    at = lambda v, d: tuple(c * d for c in v)  # noqa: E731
    return planes([x, (-90.0, 90.0), (-90.0, 90.0)], [(neg(out), at(out, r[0])), (out, at(out, r[1])), (neg(across), at(across, side[0])), (across, at(across, side[1]))], name)


def _groove(body, k, deg, turn, x0, x1, r0, name):
    """a strip with the groove for a bead of the soft cover; turn: +1 opens toward growing angles"""
    o, _a = _way(deg)
    r = k['cover_at_r_mm']
    s = (-2.2, 2.4) if turn > 0 else (-2.4, 2.2)
    return _cut(_fuse([body, strip(deg, (r0, 32.3), s, (33.2, x1), name)]), _cx(k, k['groove_r_mm'], x0, x0 + 40.0, (o[1] * r, o[2] * r)),
                strip(deg, (r - k['groove_slot_mm'] / 2, r + k['groove_slot_mm'] / 2), (0.0, 6.0) if turn > 0 else (-6.0, 0.0), (x0, 60.0), name + '-slot'))


def housing(k):
    (wy, wz), W, (z0, z1) = k['worm_at_mm'], k['wheel_at_mm'], k['high_mm']
    (a, b), (br, bl), (hr, hl) = k['worm_x_mm'], k['worm_bearing_mm'], k['hub_bearing_mm']
    (bx, by), zz, low, high = (k['bridge_x_mm'], k['bridge_y_mm']), (z0, z1), k['bridge_low_mm'], k['bridge_high_mm']
    s, posts, feet = k['screws_mm'], k['post_mm'], k['feet_mm']
    wheel = _cz(k['wheel_r_mm'], *k['wheel_z_mm'], W)
    f0 = k['foot_z_mm']
    spur = k['spur_r_mm']
    body = _fuse([_b(k['block_x_mm'], k['block_y_mm'], zz), _b(bx, by, (high, z1)), _b(bx, by, (z0, low)), _cz(3.5, z0, z1, s[2]), _cz(3.5, z0, z1, s[3]), _b((s[2][0], 4.0), (s[2][1] - 3.5, s[2][1] + 4.5), zz), _b((32.0, s[3][0]), (s[3][1] - 3.5, s[3][1] + 3.5), zz),
                  _b((32.0, feet[0][0] + 4.0), (feet[0][1] - 4.0, feet[0][1] + 4.0), (z0, 2.2))])
    body = _cut(body, wheel)
    body = _fuse([body] + [_cz(4.0, f0, z0 + .1 if y > W[1] - 2 else low, (x, y)) for x, y in feet] + [_cz(3.4, f0, z0 + .1, (11.5, -43.9)), _b((feet[4][0], 4.0), (-83.0, -77.0), (z0, low)), _b((32.0, feet[3][0]), (-83.0, -77.0), (z0, low))])
    body = _cut(body, _cut(_b((22.0, 60.0), (-110.0, -74.0), (-9.0, 5.0)), _cz(k['base_r_mm'] - 1.0, -10.0, 6.0, W)))                       # the way of the opening finger
    body = _fuse([body] + [_cz(k['post_r_mm'], z1 - 1.4, k['post_to_mm'], p) for p in posts])
    tools = [wheel, _cz(hr + .02, low - hl + .05 - .0, low + .1, W), _cz(hr + .02, high - .1, high + hl + .05, W), _cz(9.0, -5.0, 30.0, W), _cz(k['hub_flange_mm'][0] + .4, f0 - .1, z0 - 3.0, W), _cz(1.52, f0 - .1, -3.8, (11.5, -43.9)),
             _cx(k, k['worm_r_mm'], a, b), _cx(k, br + .02, a - bl - .1, b + bl + .1), _cx(k, k['disc_r_mm'], -7.0, a - bl - .05), _cx(k, 8.5, b + bl + .1, 42.0), _cx(k, spur + .6, 33.4, 39.6), _cx(k, 6.0, 39.0, 45.0), _cx(k, k['wrist_wheel_r_mm'] + .9, 33.4, 45.4, (0.0, 0.0))]
    tools += [_cz(1.5, f0 - .1, -3.2, p) for p in feet] + [_cz(k['screw_mm'] / 2 + .1, -5.0, 30.0, p) for p in s] + [_cz(k['screw_mm'], 23.8, 30.0, p) for p in s] + [_cz(1.25, k['post_to_mm'] - 8.7, k['post_to_mm'] + 1.0, p) for p in posts]
    body = _cut(body, *tools)
    far = ((-60.0, 80.0), (-120.0, 20.0))
    return dict(low=_cut(body, _b(*far, (wz, 60.0))), high=_cut(body, _b(*far, (-30.0, wz))))


def hub(k):
    W, r, (fr, fl), (kw, kl) = k['wheel_at_mm'], k['hub_r_mm'], k['hub_flange_mm'], k['key_mm']
    return _cut(_fuse([_cz(r, -6.0, 26.0, W), _cz(fr, -8.9, -8.9 + fl, W)]), _b((W[0] - kw / 2, W[0] + kw / 2), (W[1] + 5.0, W[1] + 9.0), (6.5, 6.5 + kl)), _cz(k['hub_bore_mm'], -10.0, 30.0, W), *[_cz(2.02, -10.0, -5.3, p) for p in k['hub_pins_mm']])


def plate(k, f):
    """the maker's finger plate, grown round our two pins"""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hand_plate_outline.json')) as h:
        line = json.load(h)['outline_mm']
    (z0, z1), W = k['plate_z_mm'], k['wheel_at_mm']
    p = f['pins_mm']
    own = [(31.34, -99.95), (21.37, -100.83), (32.21, -109.92)]
    hubs = [(18.87, -63.08), (13.30, -69.71), (21.83, -71.21), (27.19, -75.71)]
    return _cut(_fuse([_prism(line, z0, z1 - z0), _prism(hull([(*q, 6.0) for q in p]), z0, z1 - z0)]), *[_cz(1.25, z0 - 2, z1 + 2, q) for q in own], *[_cz(1.7, z0 - 2, z1 + 2, q) for q in hubs], *[_cz(3.25, z0 - .1, z0 + 3.5, q) for q in hubs], _cz(8.5, z1 - 1.0, z1 + 2, W),
                *[_cz(2.01, z0 - 2, z1 + 2, q) for q in p], _cz(1.65, z0 - 2, z1 + 2, f['screw_mm']))


def cap(k):
    (x0, xp, x1), (e0, e1), (r0, r1), W = k['band_x_mm'], k['cap_end_mm'], k['band_mm'], k['wheel_at_mm']
    r, p, zero = k['spur_r_mm'] + 1.0, k['post_mm'][3], (0.0, 0.0)
    lo, hi = k['pinion_way_deg']
    a, b = _way(lo)[1], _way(hi)[1]
    way = planes([(xp, 50.0), (-60.0, 60.0), (-60.0, 60.0)], [(tuple(-c for c in a), (0, 0, 0)), (b, (0, 0, 0))], 'pinion-way')
    # the order matters: the worker joins faces after every step, and two round walls that are already hollow do not join. So both rounds first, as full discs, then what is cut away, then what is added
    body = _after(_fuse([_cx(k, r + k['cap_wall_mm'], x0, x1), _cx(k, r1, x0, x1, zero)]), _b((30.0, 45.0), (-62.0, -48.0), (-20.0, 3.2)), _cz(k['base_r_mm'] + 1.1, -21.0, -7.0, W), _cz(k['wheel_r_mm'] + .5, 0.0, 26.4, W), _cx(k, r, x0 - 1.2, e0), _cx(k, r0, 20.0, 60.0, zero), way)
    add = _after(_fuse([_b((26.0, 43.9), (-60.0, -44.0), (26.7, 28.7)), _cz(6.0, 26.7, 36.8, p), _b((31.5, 43.8), (-57.9, -51.1), (26.7, 32.9))]), _cx(k, r, 10.0, e0), _cz(4.15, 20.0, 40.0, p), _b((10.0, p[0]), (p[1] - 3.85, p[1] + 3.85), (20.0, 40.0)))
    body = _groove(_fuse([body, add]), k, k['cover_hand_deg'], -1, 33.5, 50.0, 25.0, 'hand-strip')
    return _after(body, _cz(4.15, 20.0, 40.0, p), _cx(k, r, 10.0, e0), _b((30.0, 36.1), (k['block_y_mm'][0] - .6, k['block_y_mm'][1] + .6), (k['high_mm'][0] - .6, k['high_mm'][1] + .6)))


def shield(k):
    (a, b), (half, wall, top), zero, t = k['shield_x_mm'], k['tunnel_mm'], (0.0, 0.0), k['block_from_mm']
    deg = math.degrees(math.asin(k['cover_arm_side_mm'] / k['cover_at_r_mm']))
    body = _cut(_cx(k, k['shield_r_mm'], a, b, zero), _b((a - 1, b + 1), (12.4, 30.0), (-half, half)))
    walls = _cut(_b((a, top), (10.8, t), (-half - wall, half + wall)), _b((a - 1, top - 1), (10.8 + wall, 30.0), (-half, half)))
    body = _fuse([body, walls, _b((top - 1, top), (t, 36.5), (-11.0, 11.0)), _b((a, top), (26.6, 32.0), (8.4, 12.0))])
    body = _cut(body, _b((50.0, 53.0), (12.5, 25.0), (-3.1, 3.1)), *[_cyl(1.35, 3.0, (50.0, 33.0, z), (1, 0, 0)) for z in (-7.8, 7.8)], _cx(k, k['sleeve_r_mm'], 40.0, 60.0, zero))
    return _cut(_groove(body, k, deg, 1, 33.5, top, 25.8, 'arm-strip'), _b((38.0, top - 1), (27.9, 38.2), (-11.15, 11.15)), _cx(k, 25.4, 30.0, 41.9, zero))


def wheel_shield(k):
    W, p = k['wheel_at_mm'], k['post_mm'][:2]
    r = k['wheel_r_mm'] + .9
    body = _cut(_cz(r + 1.6, 4.5, 28.7, W), _cz(r, 0.0, 26.7, W), _b((-20.0, 60.0), (-62.0, -20.0), (0.0, 40.0)), _cz(12.4, 20.0, 40.0, W), _b((2.4, 33.6), (-83.6, -49.0), (20.0, 26.7)))
    return _cut(_fuse([body] + [_cz(6.0, 26.7, 36.8, q) for q in p]), *[_cz(4.15, 20.0, 40.0, q) for q in p], _cz(4.0, -3.0, 40.0, k['screws_mm'][3]), _b((31.0, 46.0), (-70.0, -62.0), (-3.0, 40.0)), _b((-5.0, 4.6), (-62.0, -51.0), (-3.0, 40.0)))


@read_only
def hand_drive(manager=None, knobs_json=''):
    """analysis jgn-hand-drive"""
    try:
        given = json.loads(knobs_json) if isinstance(knobs_json, str) and knobs_json.strip() else dict(knobs_json or {})
    except ValueError:
        return dict(ok=False, error='knobs_json is a JSON object')
    if set(given) - set(HAND_DRIVE):
        return dict(ok=False, error='no such knob: %s' % sorted(set(given) - set(HAND_DRIVE)))
    k, f = dict(knobs(manager, 'HAND-DRIVE', HAND_DRIVE, VERSION), **given), knobs(manager, 'HAND-FINGER', HAND_FINGER, '')
    (wy, wz), W = k['worm_at_mm'], k['wheel_at_mm']
    worm_air = abs(wy - W[1]) - k['wheel_r_mm']
    wall = [min(abs(y - wy) - (k['worm_bearing_mm'][0] + .02) - (k['screw_mm'] / 2 + .1), abs(y - k['block_y_mm'][1]) - (k['screw_mm'] / 2 + .1)) for _x, y in k['screws_mm'][:2]]
    apart = math.hypot(wy, wz)
    checks = dict(worm_in_the_wheel=dict(verdict='passes' if 0 < worm_air < k['worm_r_mm'] else 'fails', why='the worm\'s room must cut into the wheel\'s, or they do not mesh', axis_to_wheel_rim_mm=worm_air),
                  walls_beside_the_screws=dict(verdict='passes' if min(wall) >= 1.0 else 'fails', least_mm=min(wall)), spur_pair=dict(verdict='passes' if abs(apart - 40.0) < 0.3 else 'fails', apart_mm=apart, why='44 and 36 teeth of module 1 stand 40 apart; up to 0.3 more is taken up by shifting the teeth'),
                  cap_over_band=dict(verdict='passes' if k['band_mm'][0] > k['wrist_wheel_r_mm'] + .5 else 'fails', air_mm=k['band_mm'][0] - k['wrist_wheel_r_mm']))
    h = housing(k)
    metal, plastic = 'aluminium-5052', 'abs'
    parts = {'housing low': (h['low'], metal, 1), 'housing high': (h['high'], metal, 1), 'hub': (hub(k), 'carbon-steel', 1), 'finger plate': (plate(k, f), metal, 1), 'cap with band': (cap(k), plastic, 1), 'shield on the forearm': (shield(k), plastic, 1), 'shield of the worm wheel': (wheel_shield(k), plastic, 1)}
    return dict(ok=True, version=VERSION, verdict='fails' if 'fails' in [c['verdict'] for c in checks.values()] else 'passes', checks=checks, gears=GEARS, knobs=k, parts={n: dict(spec=s, material=m, quantity=q) for n, (s, m, q) in parts.items()},
                shield_turned_deg=k['rod_deg'], licence='finger plate: CERN-OHL-S-2.0, changed from OpenArm 2.0 (enactic/openarm_hardware)', not_modelled=['the worm\'s thread and the teeth', 'the second finger plate (the maker\'s side without drive: the mirror image)', 'the thin plate behind the spur', 'strength: see the plan, simulated 2027-01-02'])
