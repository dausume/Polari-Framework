"""
@module jig_generation.custom.hand_fingers

FINGERS FOR OUR OWN GRIPPER (OpenArm's hand with our worm drive), any size from numbers. Each sits on two 4 mm pins and one M4 screw (mount rg-finger-mount-1); the screw is off the middle, so it goes on one way only.

OUR FINGERS SWING: a pair of jaws stands parallel at ONE width, `width_mm`; each finger is drawn bent for it. Kinds:
  flat   plain jaws; soft_mm > 0: a soft pad of that thickness slides into the jaw from the front on a dovetail
  rib    a flat jaw with a rib for the groove of a beam: full width over the lip, then narrowing, since the rib enters on an arc
  vee    a V along the finger that holds round parts by their rim and centres them; the step behind it pushes them on a shaft. width_mm is then the diameter

Drawn in mm in the frame of the LEFT finger with its jaw parallel: x across the hand (0 = the middle between the fingers), y along the finger toward the hand, z to the hand's front; the pivot stands at pivot_mm.
The right finger is its mirror image. Strength is a hand sum with the motor's highest torque, not a test. MODEL, NOT MEASURED.
"""
import json
import math

from jig_generation.custom.arm_tools import _box, _cut, _cyl, _fuse, _num, _prism, knobs
from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-handfinger-1'
#: pins, screw and pivot: where they stand with the finger shut, in the hand's frame; the two pins lie as near as the 36-tooth gear and the maker's base plate let them (kept clear by 1.6 mm over 50 degrees)
HAND_FINGER = dict(mount='rg-finger-mount-1', pivot_mm=[18.0, -68.0], pins_mm=[[32.99, -104.92], [17.01, -104.08]], screw_mm=[27.0, -104.6], stem_mm=[24.5, -117.5], pin_d_mm=4.0, screw_clear_d_mm=4.4, screw_head_mm=[8.2, 4.3], pivot_to_tip_mm=102.0,
                   foot_z_mm=[-21.9, -11.9], arm_top_mm=8.0, jaw_z_mm=[-21.9, 20.0], jaw_y_mm=[-172.0, -147.0], jaw_thick_mm=8.0, foot_round_mm=6.0, arm_round_mm=6.5, pin_cap_mm=2.0,
                   rib_land_mm=1.0, rib_taper=0.45, vee_deg=120.0, vee_long_mm=10.6, vee_mouth_mm=19.0, vee_back_mm=4.5, vee_lean_deg=5.0, dovetail_mm=[10.0, 13.0, 2.5], dovetail_play_mm=0.15, dovetail_stop_mm=2.0,
                   friction=0.23, friction_soft=0.6, open_most_deg=50.0, force_n=25.0, force_most_n=48.0, material='abs', soft_material='tpu-mdi', printed_share=0.75, margin=2.0, density_g_cm3=1.05)
#: the fingers drawn so far; rows of GripperFinger (robot_grippers) name what each is for
SIZES = {'jaw-20': dict(kind='flat', width_mm=20), 'jaw-60': dict(kind='flat', width_mm=60), 'jaw-70': dict(kind='flat', width_mm=70), 'jaw-100': dict(kind='flat', width_mm=100), 'soft-20': dict(kind='flat', width_mm=20, soft_mm=2.5), 'soft-60': dict(kind='flat', width_mm=60, soft_mm=2.5),
         'soft-100': dict(kind='flat', width_mm=100, soft_mm=2.5), 'rib-15': dict(kind='rib', width_mm=15, rib_high_mm=2.4, rib_deep_mm=3.0), 'rib-20': dict(kind='rib', width_mm=20, rib_high_mm=5.5, rib_deep_mm=4.0),
         'rib-20-at-70': dict(kind='rib', width_mm=70, rib_high_mm=5.5, rib_deep_mm=4.0), 'round-55': dict(kind='vee', width_mm=55)}
NOT_MODELLED = ['the print itself: layers, warping, how true the pin holes come out', 'wear of pads and ribs', 'whether the part reaches behind the jaws into the hand', 'the finger plate: our own, 634 mm3 longer than the maker\'s (CERN-OHL-S-2.0), is not drawn here']


def hull(circles, n=48):
    """corners of the shape a band round (x, y, r) circles makes"""
    P = sorted({(round(x + r * math.cos(2 * math.pi * i / n), 6), round(y + r * math.sin(2 * math.pi * i / n), 6)) for x, y, r in circles for i in range(n)})

    def half(q):
        o = []
        for p in q:
            while len(o) > 1 and (o[-1][0] - o[-2][0]) * (p[1] - o[-2][1]) - (o[-1][1] - o[-2][1]) * (p[0] - o[-2][0]) <= 1e-9:
                o.pop()
            o.append(p)
        return o[:-1]
    return half(P) + half(P[::-1])


def wedge(vx, zv, lean, y0, y1):
    """the V as a tool: two half spaces meeting in a line along y at (vx, zv), opening toward -x; lean: degrees of each face from the middle plane"""
    a = math.radians(lean)
    rows = [dict(name='v-box', family='primitive', primitive_kind='box', parameters_json=json.dumps(dict(size=[20.0, (y1 - y0) / 10, 20.0], center=[vx / 10 - 10.0, (y0 + y1) / 20, zv / 10])))]
    for name, s in (('v-up', 1), ('v-low', -1)):
        n = (math.sin(a), 0.0, s * math.cos(a))                                # material of the tool where n.(p - apex) <= 0
        q = [0.0] * 16
        q[3], q[7], q[11], q[15] = n[0] / 2, n[1] / 2, n[2] / 2, -(n[0] * vx + n[2] * zv) / 10
        rows.append(dict(name=name, family='quadric', quadric_matrix_json=json.dumps(q)))
    rows.append(dict(name='v-tool', family='csg', csg_json=json.dumps(dict(op='intersection', shapes=['v-box', 'v-up', 'v-low'])), bounds_json=json.dumps([[vx / 10 - 20, vx / 10], [y0 / 10, y1 / 10], [zv / 10 - 10, zv / 10 + 10]])))
    return dict(kind='csg', rows=rows, shape_ref='v-tool')


def finger(k, kind, width, soft=0.0, rib=(0.0, 0.0)):
    """-> dict(specs, angle_deg, half_mm (the jaw's face from the middle), pins, screw as they stand in the jaw's frame)"""
    cx, cy = k['pivot_mm']
    (z0, z1), (j0, j1), (f0, f1) = k['jaw_z_mm'], k['jaw_y_mm'], k['foot_z_mm']
    zm, ym = (z0 + z1) / 2, (j0 + j1) / 2
    lean = k['vee_deg'] / 2
    vx = width / 2 / math.sin(math.radians(lean)) if kind == 'vee' else 0.0
    half = vx - k['vee_mouth_mm'] / math.tan(math.radians(lean)) if kind == 'vee' else width / 2 + soft
    th = math.asin((half if kind == 'vee' else width / 2) / k['pivot_to_tip_mm'])
    thick = k['jaw_thick_mm'] if kind != 'vee' else vx - half + k['vee_back_mm']

    def turned(p):
        x, y = p[0] - cx, p[1] - cy
        return cx + x * math.cos(th) - y * math.sin(th), cy + x * math.sin(th) + y * math.cos(th)
    pins, screw, stem = [turned(p) for p in k['pins_mm']], turned(k['screw_mm']), turned(k['stem_mm'])
    end = (half + 6.0, ym + 4.0)
    r, ra = k['foot_round_mm'], k['arm_round_mm']
    body = _fuse([_prism(hull([(*p, r) for p in pins + [stem]]), f0, f1 - f0), _prism(hull([(*stem, ra), (*end, ra)]), f0, k['arm_top_mm'] - f0)])
    body = _cut(body, _box(half - 60.0, half, j0 - 6.0, j1 + 8.0, z0 - 10.0, z1 + 20.0))
    jaw = _box(half, half + thick, j0, j1, z0, z1)
    tools, parts = [], {}
    if kind == 'rib':
        h, d = rib[0] / 2, rib[1]
        t, land = h * (1 - k['rib_taper'] * (d - k['rib_land_mm']) / 3.0), min(k['rib_land_mm'], d)
        jaw = _fuse([jaw, _prism([(half + .5, ym - h), (half + .5, ym + h), (half - land, ym + h), (half - d, ym + t), (half - d, ym - t), (half - land, ym - h)], z0, z1 - z0)])
    if kind == 'vee':
        tools.append(wedge(vx, zm, lean, j0 - 1.0, j0 + k['vee_long_mm']))
    if soft:
        a, b, deep = k['dovetail_mm']
        tail = lambda e: [(half - .01, ym - a / 2 - e), (half - .01, ym + a / 2 + e), (half + deep + e, ym + b / 2 + e), (half + deep + e, ym - b / 2 - e)]    # noqa: E731
        zs = z0 + k['dovetail_stop_mm']
        tools.append(_prism(tail(k['dovetail_play_mm']), zs, z1 - zs + 1.0))
        parts['pad'] = dict(quantity=2, material=k['soft_material'], spec=_fuse([_box(half - soft, half, j0, j1, zs, z1), _prism(tail(0.0), zs, z1 - zs)]))
    solid = _fuse([body, jaw])
    hd, hh = k['screw_head_mm']
    holes = [_cyl(k['pin_d_mm'] / 2, f1 - k['pin_cap_mm'] - f0 + 5.0, (*p, f0 - 5.0)) for p in pins] + [_cyl(k['screw_clear_d_mm'] / 2, f1 - f0 + 10.0, (*screw, f0 - 5.0)), _cyl(hd / 2, 60.0, (*screw, f1 - hh))]
    solid = _cut(solid, *tools, *holes)
    parts['finger'] = dict(quantity=1, material=k['material'], spec=solid)
    parts['finger, right'] = dict(quantity=1, material=k['material'], spec=dict(kind='mirror', base=solid))
    return dict(parts=parts, angle_deg=math.degrees(th), half_mm=half, thick_mm=thick, pins_mm=pins, screw_mm=screw, stem_mm=stem, end_mm=end)


def reach(k, f, kind, width, soft):
    """which widths it serves: flat jaws until the part would squirt out (tilt = friction angle), a V until it leans vee_lean_deg"""
    most = k['vee_lean_deg'] if kind == 'vee' else math.degrees(math.atan(k['friction_soft'] if soft else k['friction']))
    cx, cy = k['pivot_mm']
    face = f['half_mm'] - (soft if kind != 'vee' else 0.0)
    x, y = face - cx, sum(k['jaw_y_mm']) / 2 - cy
    out = []
    for s in (-1, 1):
        a = max(-f['angle_deg'], min(k['open_most_deg'] - f['angle_deg'], s * most))
        shift = cx + x * math.cos(math.radians(a)) - y * math.sin(math.radians(a)) - face
        out.append(width + 2 * shift * (math.sin(math.radians(k['vee_deg'] / 2)) if kind == 'vee' else 1.0))
    if kind == 'vee':                                                             # the rim must touch inside the mouth
        out[1] = min(out[1], 2 * k['vee_mouth_mm'] / math.cos(math.radians(k['vee_deg'] / 2)))
    return [max(0.0, out[0]), out[1]], most


def strength(manager, mat):
    """(Pa, what it is) of a printed part: across the layers, the weak way, as where the layers lie to each load is not followed; else the yield of the material itself; (None, None): nothing states it"""
    from materialsScience.material_view import value
    for key, cond, says in (('tensileStrength', 'printed-Z', 'tensile strength across the layers'), ('yieldStrength', '', 'yield strength; no value of a print held')):
        try:
            hit = value(manager, mat, key, condition=cond)
        except KeyError:
            return None, None
        if hit and hit.get('value') and (not cond or hit.get('condition') == cond):
            return float(hit['value']), says
    return None, None


@read_only
def hand_finger(manager=None, size='', kind='', width_mm='', soft_mm='', rib_high_mm='', rib_deep_mm='', material='', knobs_json=''):
    """analysis jgn-hand-finger: one finger pair from its numbers, with what it serves and how hard it is loaded"""
    try:
        given = json.loads(knobs_json) if isinstance(knobs_json, str) and knobs_json.strip() else (knobs_json or {})
    except ValueError:
        return dict(ok=False, error='knobs_json is a JSON object')
    k = knobs(manager, 'HAND-FINGER', HAND_FINGER, VERSION)
    if set(given) - set(HAND_FINGER):
        return dict(ok=False, error='no such knob: %s' % sorted(set(given) - set(HAND_FINGER)))
    k.update(given)
    if size and size not in SIZES:
        return dict(ok=False, error='no such size: %s; drawn so far: %s' % (size, ', '.join(SIZES)))
    q = dict(SIZES.get(size) or {})
    q.update({n: v for n, v in (('kind', kind or None), ('width_mm', _num(width_mm)), ('soft_mm', _num(soft_mm)), ('rib_high_mm', _num(rib_high_mm)), ('rib_deep_mm', _num(rib_deep_mm))) if v is not None})
    kind, w, soft, rib = q.get('kind'), q.get('width_mm'), q.get('soft_mm') or 0.0, (q.get('rib_high_mm') or 0.0, q.get('rib_deep_mm') or 0.0)
    if kind not in ('flat', 'rib', 'vee') or not w or w <= 0:
        return dict(ok=False, error='state a size (%s), or a kind (flat, rib, vee) and width_mm' % ', '.join(SIZES))
    if soft and kind != 'flat':
        return dict(ok=False, error='a soft pad goes on flat jaws only')
    if kind == 'rib' and (min(rib) <= 0 or rib[1] < k['rib_land_mm'] or k['rib_taper'] * (rib[1] - k['rib_land_mm']) / 3.0 >= 0.8):
        return dict(ok=False, error='a rib needs rib_high_mm and rib_deep_mm, %.3g deep at least and not so deep that it narrows to nothing' % k['rib_land_mm'])
    if kind == 'vee' and w / 4.0 > k['vee_mouth_mm']:
        return dict(ok=False, error='a rim of %.3g touches outside the mouth of the V' % w)
    if kind == 'vee' and w / 2 / math.sin(math.radians(k['vee_deg'] / 2)) - k['vee_mouth_mm'] / math.tan(math.radians(k['vee_deg'] / 2)) <= 0.5:
        return dict(ok=False, error='the jaws would meet before they hold %.3g: make the mouth smaller' % w)
    if w / 2 / k['pivot_to_tip_mm'] >= math.sin(math.radians(k['open_most_deg'])):
        return dict(ok=False, error='the hand does not open to %.3g mm' % w)
    mat = material or k['material']
    k['material'] = mat
    f = finger(k, kind, w, soft, rib)
    serves, lean = reach(k, f, kind, w, soft)
    # strength by hand: the whole grip at the middle of the jaw
    y, at = strength(manager, mat)
    y = None if y is None else y / 1e6 if y > 1e5 else y
    F, jm = k['force_most_n'], ((f['half_mm'], sum(k['jaw_y_mm']) / 2))
    tall, wide = k['arm_top_mm'] - k['foot_z_mm'][0], 2 * k['arm_round_mm']
    arm = F * math.dist(f['stem_mm'], jm) / (tall * wide ** 2 / 6.0)
    left = k['jaw_thick_mm'] - (k['dovetail_mm'][2] + k['dovetail_play_mm'] if soft else 0.0) if kind != 'vee' else k['vee_back_mm']
    jaw = F * (k['jaw_y_mm'][1] - k['jaw_y_mm'][0]) / 2 / ((k['jaw_z_mm'][1] - k['jaw_z_mm'][0]) * left ** 2 / 6.0)
    mid = [sum(p[i] for p in f['pins_mm']) / 2 for i in (0, 1)]
    apart = math.dist(*f['pins_mm'])
    pin = (F * abs(mid[1] - jm[1]) / apart + F / 2) / (k['pin_d_mm'] * (k['foot_z_mm'][1] - k['foot_z_mm'][0] - k['pin_cap_mm']))
    may = None if y is None else y * k['printed_share'] / k['margin']
    worst = max(arm, jaw, pin)
    checks = dict(strength=dict(verdict='unknown' if may is None else 'passes' if worst <= may else 'fails', arm_mpa=arm, jaw_mpa=jaw, pin_hole_mpa=pin, may_mpa=may, strength_mpa=y, strength_is=at if y is not None else None, force_n=F, how='hand sum: the whole grip at the middle of the jaw, the motor at its highest torque; printed parts to %.2g of the allowance' % k['printed_share']))
    return dict(ok=True, version=VERSION, size=size or None, kind=kind, width_mm=w, parallel_at_mm=w, swings_deg=round(f['angle_deg'], 2), serves_mm=[round(v, 1) for v in serves], leans_most_deg=round(lean, 1), mount=k['mount'], checks=checks, verdict=checks['strength']['verdict'],
                parts=f['parts'], holes_in_the_drawing=dict(pins_mm=[[round(c, 3) for c in p] for p in f['pins_mm']], screw_mm=[round(c, 3) for c in f['screw_mm']]), made='printed flat on its back (z low), no supports%s' % ('; the pad on its edge, soft' if soft else ''),
                assumed=['friction %.2g%s' % (k['friction_soft'] if soft else k['friction'], ' of the soft pad' if soft else '')], not_modelled=NOT_MODELLED)
