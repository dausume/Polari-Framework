"""
@module jig_generation.custom.arm_tools

Two tools a robot arm needs to build a shelf (isle, 2026-12-30): long thin finger tips that go between panels, and a screwdriver head.

  grip tips     a pair of flat metal bars on printed sleeves over the free stub at the end of each of the arm's own fingers. A jaw that swings on two pivots does not close parallel: the
                bars are toed in so that they are parallel at one thickness, and a rubber pad takes up the rest. Their last bit is narrowed to go into a
                sunk screw hole, where they hold by spreading
  driver head   a small stepper that turns the bit directly. Its current is its clutch: it stalls at the torque asked. The motor is chosen so that even
                its full torque breaks no screw

Every solid is a spec for the CAD worker in mm. The jaw's figures are its maker's (a knob set names them). MODEL, NOT MEASURED.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-armtool-1'
#: the jaw: OpenArm 2.0 pinch gripper, openarm_description (Apache-2.0): joint_origins, joint_limits, reference_points, the finger's collision mesh
ARM_TOOL = dict(jaw='OpenArm 2.0 pinch gripper', pivot_half_mm=18.0, pivot_to_grasp_mm=70.0, stub_mm=[18.4, 8.5, 13.2], stub_from_pivot_mm=88.7, stub_side_mm=18.2, finger_torque_nm=7.0, open_most_deg=45.0, use_of_torque=0.6,
                reach_beyond_mm=90.0, thick_mm=6.0, wide_mm=14.0, pad_mm=1.5, parallel_at_mm=14.0, pad_deep_mm=15.0, end_long_mm=7.0, end_round_mm=11.8, wall_mm=3.0, behind_mm=14.0, before_mm=25.0, screw_mm=4.0,
                friction_pad=0.5, friction_bare=0.2, jerk=1.5, tip_material='aluminium-6061-t6', pad_stretch_most=0.35,
                slim_mm=25.0, slim_long_mm=75.0, bit_socket='mbh-ring-socket-hex-6.35', end_plate_mm=6.0, current_scatter=0.15, extra_kg=0.12)
NOT_MODELLED = ['how the rubber creeps and wears', 'the play in the jaw\'s pivots', 'slipping while the arm speeds up sideways']


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def knobs(manager, held='ARM-TOOL', stated=None, version=VERSION):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        g = (lambda k, r=r: r.get(k) if isinstance(r, dict) else getattr(r, k, None))
        if g('name') == 'knobs:%s@%s' % (held, version):
            return dict(stated or ARM_TOOL, **json.loads(g('knobs_json') or '{}'))
    return dict(stated or ARM_TOOL)


def _box(x0, x1, y0, y1, z0, z1):
    return dict(kind='box', origin=[round(v, 5) for v in (x0, y0, z0)], size=[round(v, 5) for v in (x1 - x0, y1 - y0, z1 - z0)])


def _cyl(r, h, o, axis=(0, 0, 1)):
    return dict(kind='cylinder', r=round(r, 5), h=round(h, 5), origin=[round(v, 5) for v in o], axis=list(axis))


def _prism(pts, z0, h):
    return dict(kind='prism', points=[[round(a, 5), round(b, 5)] for a, b in pts], z0=round(z0, 5), h=round(h, 5))


def _fuse(q):
    out = q[0]
    for s in q[1:]:
        out = dict(kind='fuse', base=out, tool=s)
    return out


def _cut(a, *b):
    return dict(kind='cut', base=a, tool=_fuse(list(b)))


def swing(k, half_gap, inward):
    """how far a finger must swing out, degrees, for the point of its inner face at the tip to stand half_gap from the middle"""
    R, p = k['pivot_to_grasp_mm'] + k['reach_beyond_mm'], k['pivot_half_mm']
    lo, hi = -10.0, 80.0
    for _ in range(60):
        a = (lo + hi) / 2.0
        g = p - (p + inward) * math.cos(math.radians(a)) + R * math.sin(math.radians(a))
        lo, hi = (a, hi) if g < half_gap else (lo, a)
    return (lo + hi) / 2.0


def toe_in(k):
    """(toe angle, how far the pad's face stands inside the finger's own at the tip): the bar lies on a seat that starts one wall inside the stub and slopes inward so
    that the two faces are parallel at the thickness asked"""
    toe = 5.0
    for _ in range(60):
        inward = k['wall_mm'] + k['thick_mm'] + math.tan(math.radians(toe)) * (k['pivot_to_grasp_mm'] + k['reach_beyond_mm'] - k['stub_from_pivot_mm'] + k['behind_mm'])
        toe = 0.5 * toe + 0.5 * swing(k, k['parallel_at_mm'] / 2.0, inward)
    return toe, inward


def twist_arm(a, b):
    """mean distance from the middle of a pad a x b: what friction has against turning, mm"""
    n = 40
    return sum(math.hypot((i + 0.5) / n * a - a / 2.0, (j + 0.5) / n * b - b / 2.0) for i in range(n) for j in range(n)) / n ** 2


def sleeve_of(k, toe):
    """the sleeve over the free stub of the arm's own finger, its seat for the bar sloping inward by the toe"""
    d, hold_long = k['screw_mm'], k['behind_mm'] + k['before_mm']
    # the sleeve, drawn in section and pulled along the stub: x along the finger from the stub's rear, y outward from its inner face; the seat slopes inward, to -y
    ws, hs, ls = k['stub_mm']
    w, c, t_ = k['wall_mm'], 0.2, math.tan(math.radians(toe))
    x0, x1, top = -k['behind_mm'], k['before_mm'], hs + c + w
    wide = ws - 0.4
    return _cut(_prism([(x0, -w), (x1, -w - (x1 - x0) * t_), (x1, top), (x0, top)], -wide / 2.0, wide), _box(-c, ls + c, -c, hs + c, -wide, wide),
                  *[_cyl(d / 2.0 + 0.2, top + 40.0, (x0 + z * math.cos(math.radians(toe)), -30.0, 0.0), (0, 1, 0)) for z in (5.0, hold_long - 4.5)], _cyl(1.4, 10.0, (ls / 2.0, hs - 1.0, 0.0), (0, 1, 0)))


@read_only
def grip_tips(manager=None, thickness_mm='', holes_apart_mm='', hole_d_mm='', hole_deep_mm='', mass_kg='', offset_mm='', reach_beyond_mm='', thick_mm='', wide_mm='', material='', torque_nm=''):
    """analysis jgn-grip-tips"""
    from mech_fasteners.custom.fasteners import prop
    k = knobs(manager)
    for n, v in (('reach_beyond_mm', reach_beyond_mm), ('thick_mm', thick_mm), ('wide_mm', wide_mm), ('finger_torque_nm', torque_nm)):
        if _num(v) is not None:
            k[n] = _num(v)
    mat = material or k['tip_material']
    E, _s = prop(manager, mat, 'youngsModulus')
    y, _s = prop(manager, mat, 'yieldStrength')
    try:
        T = [float(t) for t in (json.loads(thickness_mm) if isinstance(thickness_mm, str) and thickness_mm.strip() else thickness_mm or [k['parallel_at_mm']])]
    except (TypeError, ValueError):
        return dict(ok=False, error='thickness_mm is a JSON list of the plates to be held')
    bar = k['thick_mm'] - k['pad_mm']
    if E is None or y is None:
        return dict(ok=False, error='nothing states stiffness and yield of %s' % mat)
    if bar < 2.0 or min(T) <= 0:
        return dict(ok=False, error='%.3g mm less a pad of %.3g leaves too thin a bar' % (k['thick_mm'], k['pad_mm']))
    E, y = E / 1e6 if E > 1e6 else E * 1e3 if E < 1e3 else E, y / 1e6 if y > 1e5 else y
    R = k['pivot_to_grasp_mm'] + k['reach_beyond_mm']
    toe, inward = toe_in(k)
    press = k['finger_torque_nm'] * 1e3 / R
    use = press * k['use_of_torque']
    free = R - k['stub_from_pivot_mm'] - k['before_mm']
    I, Z = k['wide_mm'] * bar ** 3 / 12.0, k['wide_mm'] * bar ** 2 / 6.0
    bend = use * free ** 3 / (3.0 * E * I)
    stress = press * free / Z
    plates = []
    for t in T:
        off = swing(k, t / 2.0, inward) - toe
        back = math.radians(off + toe)
        rear = 2 * (k['pivot_half_mm'] - (k['pivot_half_mm'] + k['wall_mm'] + k['thick_mm'] - k['pad_mm']) * math.cos(back) + (k['stub_from_pivot_mm'] - k['behind_mm']) * math.sin(back))
        eats = abs(math.tan(math.radians(off))) * k['pad_deep_mm'] / 2.0
        plates.append(dict(thickness_mm=t, swings_deg=off + toe, out_of_parallel_deg=off, pad_must_give_mm=eats, gap_at_the_rear_mm=rear, ok=rear > 0.5 and eats <= k['pad_stretch_most'] * k['pad_mm'] and off + toe <= k['open_most_deg']))
    m = _num(mass_kg)
    arm = twist_arm(k['wide_mm'], k['pad_deep_mm'])
    mu = k['friction_pad']
    checks = dict(plates=dict(verdict='passes' if all(p['ok'] for p in plates) else 'fails', plates=plates),
                  bar=dict(verdict='passes' if stress <= y / 2.0 else 'fails', bends_mm=bend, stress_mpa=stress, yield_mpa=y, free_mm=free, at='the jaw\'s most, twice over'))
    hold = dict(press_most_n=press, press_used_n=use, friction=mu, carries_straight_kg=2 * mu * use / 9.81 / k['jerk'])
    if m:
        w = m * 9.81 * k['jerk']
        hold['side_offset_most_mm'] = 2 * mu * use * arm / w
        o = _num(offset_mm)
        need = math.hypot(w, w * (o or 0.0) / arm) / (2 * mu)
        hold['press_needed_n'] = need
        checks['hold'] = dict(verdict='unknown' if o is None else 'passes' if need <= use else 'fails', mass_kg=m, offset_mm=o, why='the part\'s middle may lie this far to the side of the pads, or hang under them' if o is None else '')
    spread = None
    ap, hd, deep = _num(holes_apart_mm), _num(hole_d_mm), _num(hole_deep_mm)
    e = k['end_round_mm']
    if ap and hd and deep:
        out_ = ap / 2.0 + hd / 2.0 - k['thick_mm']                       # the bar's outer side presses, the pad looks inward and does nothing
        a = swing(k, out_, inward)
        tilt = a - toe
        room = hd - (k['thick_mm'] * math.cos(math.radians(tilt)) + deep * math.sin(math.radians(tilt)))
        top = _num(mass_kg)
        spread = dict(swings_deg=a, tilt_in_hole_deg=tilt, room_mm=room, fits=e < hd - 0.4 and room > 0.3 and a <= k['open_most_deg'], carries_kg=2 * k['friction_bare'] * use / 9.81 / k['jerk'], friction=k['friction_bare'])
        checks['spread'] = dict(verdict='passes' if spread['fits'] else 'fails', **spread)
    # solids. The bar: x across, y its thickness (inner side y = 0 is where the pad is glued), z along it from its rear end
    hold_long = k['behind_mm'] + k['before_mm']
    L = hold_long + free + k['pad_deep_mm'] / 2.0
    z1 = L - k['end_long_mm']
    n = 24
    half = min(k['wide_mm'], e) / 2.0
    disc = [(e / 2.0 * math.cos(2 * math.pi * i / 48), bar / 2.0 + e / 2.0 * math.sin(2 * math.pi * i / 48)) for i in range(48)]
    sect = [(x, v) for x, v in disc if 0.0 <= v <= bar]
    edge = math.sqrt((e / 2.0) ** 2 - (bar / 2.0) ** 2)
    right = sorted([p for p in sect if p[0] > 0] + [(edge, 0.0), (edge, bar)], key=lambda p: p[1])
    end = right + [(-x, v) for x, v in right[::-1]]
    d = k['screw_mm']
    holes = [_cyl(d / 2.0 + 0.2, bar + 2.0, (0, -1.0, z), (0, 1, 0)) for z in (5.0, hold_long - 4.5)]
    tip = _cut(_fuse([_box(-k['wide_mm'] / 2.0, k['wide_mm'] / 2.0, 0.0, bar, 0.0, z1), _prism(end, z1 - 0.5, k['end_long_mm'] + 0.5)]), *holes)
    sleeve = sleeve_of(k, toe)
    order = ('fails', 'unknown', 'passes')
    return dict(ok=True, version=VERSION, jaw=k['jaw'], checks=checks, verdict=min((q['verdict'] for q in checks.values()), key=order.index), hold=hold, toe_deg=toe, parallel_at_mm=k['parallel_at_mm'],
                tip=dict(material=mat, bar_mm=[k['wide_mm'], bar, round(L, 1)], pad_mm=[k['wide_mm'], k['pad_deep_mm'], k['pad_mm']], end_mm=dict(across=e, long=k['end_long_mm']), mass_g=k['wide_mm'] * bar * L * 2.7e-3,
                         reach_from_pivot_mm=R, end_beyond_working_point_mm=k['pad_deep_mm'] / 2.0), parts=dict(tip=dict(spec=tip, quantity=2), sleeve=dict(spec=sleeve, quantity=2)),
                jaw_change=dict(working_point_to_the_side_mm=k['stub_side_mm'], why='the tips sit on the free stubs, beside the middle of the jaw', stub_twisted_by_nm=use * (R - k['stub_from_pivot_mm'] - k['stub_mm'][2] / 2.0) * 1e-3,
                                stub_stress_mpa=use * (R - k['stub_from_pivot_mm'] - k['stub_mm'][2] / 2.0) / (0.215 * k['stub_mm'][2] * k['stub_mm'][1] ** 2), stub_material='not stated in the files read'), make=dict(tip='sawn from flat bar, two holes, its end filed round; pad: rubber sheet glued on the inner side, right to the end and cut to its shape', sleeve='printed on its side; the same part for both fingers, turned over; slid onto the stub and held by one M3 screw'),
                not_modelled=NOT_MODELLED + ['the finger\'s true shape: the sleeve is drawn on its collision mesh and must be tried on'],
                assumed=['friction of rubber on printed plastic %.2g, of bare metal %.2g' % (mu, k['friction_bare']), 'only %.0f %% of the jaw\'s torque used for long: its lasting torque is not stated' % (100 * k['use_of_torque'])])


#: the tips for parts in trays: narrow, their rubber face rounded along the finger, so that they meet a part squarely at every width without a moving pad
TRAY_TIPS = dict(reach_beyond_mm=62.0, wide_mm=12.0, bar_mm=3.5, pad_mm=1.5, crown_mm=50.0, face_long_mm=25.0, press_in_mm=0.4, pocket_deep_mm=25.0, open_to_mm=66.0, tip_material='aluminium-6061-t6', margin=1.5)


@read_only
def tray_tips(manager=None, widths_mm='', mass_kg='', knobs_json=''):
    """analysis jgn-tray-tips"""
    from mech_fasteners.custom.fasteners import prop
    try:
        W = [float(w) for w in (json.loads(widths_mm) if isinstance(widths_mm, str) and widths_mm.strip() else widths_mm or [])]
        given = json.loads(knobs_json) if isinstance(knobs_json, str) and knobs_json.strip() else (knobs_json or {})
    except (TypeError, ValueError):
        return dict(ok=False, error='widths_mm is a JSON list of the widths to be gripped, knobs_json a JSON object')
    if not W or min(W) <= 0:
        return dict(ok=False, error='state widths_mm: the widths to be gripped')
    if set(given) - set(TRAY_TIPS):
        return dict(ok=False, error='no such knob: %s' % sorted(set(given) - set(TRAY_TIPS)))
    t = dict(knobs(manager, 'TRAY-TIPS', TRAY_TIPS), **given)
    k = dict(knobs(manager), reach_beyond_mm=t['reach_beyond_mm'], thick_mm=t['bar_mm'] + t['pad_mm'], parallel_at_mm=t['open_to_mm'] / 3.0)
    E, _s = prop(manager, t['tip_material'], 'youngsModulus')
    y, _s = prop(manager, t['tip_material'], 'yieldStrength')
    if E is None or y is None:
        return dict(ok=False, error='nothing states stiffness and yield of %s' % t['tip_material'])
    E, y = E / 1e6 if E > 1e6 else E * 1e3 if E < 1e3 else E, y / 1e6 if y > 1e5 else y
    toe, inward = toe_in(k)
    R = k['pivot_to_grasp_mm'] + k['reach_beyond_mm']
    press, use = k['finger_torque_nm'] * 1e3 / R, k['finger_torque_nm'] * 1e3 / R * k['use_of_torque']
    free = R - k['stub_from_pivot_mm'] - k['before_mm']
    stress, bend = press * free / (t['wide_mm'] * t['bar_mm'] ** 2 / 6.0), use * free ** 3 / (3.0 * E * t['wide_mm'] * t['bar_mm'] ** 3 / 12.0)
    half = math.sqrt(2.0 * t['crown_mm'] * t['press_in_mm'])                             # how far up and down the rubber bears when pressed in so far
    rows = []
    for w in W:
        a = swing(k, w / 2.0, inward)
        off = a - toe
        shift = t['crown_mm'] * math.sin(math.radians(off))                               # where on the round face the part meets it: + toward the end of the tip
        why = [s for s, no in (('wider than the jaw is meant to open', w > t['open_to_mm']), ('the jaw would have to open past its stop', a > k['open_most_deg']), ('the part meets the end of the round face', abs(shift) + half / 2.0 > t['face_long_mm'] / 2.0)) if no]
        rows.append(dict(width_mm=w, swings_deg=round(a, 1), off_square_deg=round(off, 1), meets_at_mm=round(shift, 1), ok=not why, why=why))
    good = [r for r in rows if r['ok']]
    carries = 2 * k['friction_pad'] * use / 9.81 / k['jerk']
    m = _num(mass_kg)
    sag = t['crown_mm'] - math.sqrt(t['crown_mm'] ** 2 - (t['face_long_mm'] / 2.0) ** 2)
    # behind the face the bar is thinnest: there the part presses with a lever of half the face and as far as it can wander
    neck = t['bar_mm'] - sag
    at_neck = press * (t['face_long_mm'] / 2.0 + max([abs(q['meets_at_mm']) for q in rows if q['ok']] or [0.0])) / (t['wide_mm'] * neck ** 2 / 6.0) if neck > 0 else math.inf
    bar_ok = max(stress, at_neck) * t['margin'] <= y
    # the bar: x across, z along; its inner face round over the last face_long, highest in the middle, so that the ends stand back
    L = k['behind_mm'] + k['before_mm'] + free + t['face_long_mm'] / 2.0
    z0, n = L - t['face_long_mm'], 16
    arc = [(z0 + t['face_long_mm'] * i / n, sag - (t['crown_mm'] - math.sqrt(t['crown_mm'] ** 2 - (t['face_long_mm'] * (i / n - 0.5)) ** 2))) for i in range(n + 1)]
    side = [(0.0, -sag), (z0 - 3.0, -sag), (z0, 0.0)] + [(z, -v) for z, v in arc[1:]] + [(L, neck), (0.0, neck)]            # full thickness again above the pocket
    hold_long = k['behind_mm'] + k['before_mm']
    tip = _cut(_prism(side, -t['wide_mm'] / 2.0, t['wide_mm']), *[_cyl(k['screw_mm'] / 2.0 + 0.2, 20.0, (z, -10.0, 0.0), (0, 1, 0)) for z in (5.0, hold_long - 4.5)])
    fails = [n_ for n_, ok in (('some widths', len(good) == len(rows)), ('the bar', bar_ok), ('the weight', m is None or m <= carries)) if not ok]
    return dict(ok=True, version='jgn-traytip-1', jaw=k['jaw'], verdict='fails' if fails else 'passes', fails=fails, widths=rows, gripped=len(good), of=len(rows), toe_deg=round(toe, 1), square_at_mm=k['parallel_at_mm'],
                bar=dict(material=t['tip_material'], wide_mm=t['wide_mm'], thick_mm=t['bar_mm'], long_mm=round(L, 1), stress_mpa=round(stress, 1), neck_mm=round(neck, 2), neck_stress_mpa=round(at_neck, 1), yield_mpa=y, bends_mm=round(bend, 2)), pad=dict(rubber_mm=t['pad_mm'], crown_mm=t['crown_mm'], bears_up_and_down_mm=round(half, 1)),
                hold=dict(press_n=round(use, 1), carries_kg=round(carries, 2), friction=k['friction_pad']), parts=dict(tip=dict(spec=tip, quantity=2), sleeve=dict(spec=sleeve_of(k, toe), quantity=2)), knobs=t,
                not_modelled=NOT_MODELLED + ['a round part between round faces: it is held on a small patch', 'the tips stand to the side of the jaw\'s middle, as jgn-grip-tips says'])


@read_only
def driver_head(manager=None, torque_nm='', screw_breaks_at_nm='', motor='', slim_mm='', slim_long_mm=''):
    """analysis jgn-driver-head"""
    from mech_fasteners.custom.fasteners import _g, _rows
    from mech_fasteners.custom.printed_screws import printed_screw
    k = knobs(manager)
    T = _num(torque_nm)
    if T is None or T <= 0:
        return dict(ok=False, error='torque_nm not stated: how hard is the screw to be tightened?')
    br = _num(screw_breaks_at_nm)
    if br is None:
        s = printed_screw(manager, d_mm=6)
        br = s.get('breaking_torque_nm') if s.get('ok') else None
    C = list(_rows(manager, 'MotorCatalogEntry')) if manager is not None and (getattr(manager, 'objectTables', None) or {}).get('MotorCatalogEntry') else None
    if C is None:
        from motors.motor_card_seed import SEED_MOTOR_CATALOG as C
    rows = []
    for c in C:
        h, L, m, a = (_num(_g(c, q)) for q in ('holding_torque_nm', 'body_length_mm', 'mass_kg', 'rated_current_a'))
        if min(v if v is not None else -1.0 for v in (h, L, m, a)) <= 0:       # -1 in the catalogue: not stated
            continue
        run = min([p['torque_nm'] for p in json.loads(_g(c, 'torque_speed_json') or '[]') if p.get('speed_rps') is not None and p['speed_rps'] <= 3.4] or [None], key=lambda v: 0 if v is None else v)
        why = 'too weak: it needs %.2g N m while turning, with room for scatter' % (T * (1 + k['current_scatter'])) if (run if run is not None else 0.8 * h) < T * (1 + k['current_scatter']) else \
            'its full torque would break the screw' if br is not None and h >= 0.8 * br else ''
        rows.append(dict(motor=_g(c, 'name'), display_name=_g(c, 'display_name'), frame=str(_g(c, 'nema_frame')), holding_nm=h, long_mm=L, mass_kg=m, current_a=a * T / h, rated_a=a, usable=not why, why=why))
    good = sorted([r for r in rows if r['usable'] and (not motor or r['motor'] == motor)], key=lambda r: r['mass_kg'] * r['long_mm'])
    if not good:
        return dict(ok=False, error='no motor held turns %.2g N m and yet breaks no screw' % T if not motor else 'not usable: %s' % (next((r['why'] for r in rows if r['motor'] == motor), 'not held')))
    p = good[0]
    slim, sl = _num(slim_mm) or k['slim_mm'], _num(slim_long_mm) or k['slim_long_mm']
    across = {'14': 35.0, '16': 39.3, '17': 42.3, '11': 28.0}.get(''.join(ch for ch in p['frame'] if ch.isdigit())[:2])
    total = sl + k['end_plate_mm'] + p['long_mm']
    sc = k['current_scatter']
    return dict(ok=True, version=VERSION, torque_nm=T, motor=p, others=good[1:4], clutch=dict(how='none: the driver\'s current is set to %.2g A and the motor stalls at the torque asked' % p['current_a'], stalls_between_nm=[T * (1 - sc), T * (1 + sc)],
                                                                                   at_full_current_nm=p['holding_nm'], screw_breaks_at_nm=br, safe_even_then=br is None or p['holding_nm'] < br),
                size_mm=dict(slim_across=slim, slim_long=sl, motor_across=across, motor_long=p['long_mm'], whole=total), mass_kg=p['mass_kg'] + k['extra_kg'],
                holds_the_bit=k['bit_socket'], bit='4 mm hexagon, ball-ended, on a 1/4 inch shank', turns=dict(seconds_for_8_turns=8 / 2.0, at_turns_per_s=2.0),
                note='the motor is bought and closed: NOT ALLOWED on our arms (Dustin 2027-01-01: only our own fully open motors); one of ours for this head is owed, and size and weight change with it', not_modelled=['the arm must follow the screw down, one pitch a turn', 'a stalled stepper hums and rattles: stop it at the first missed step'],
                checks=dict(slim=dict(verdict='passes' if slim >= 24.9 else 'fails', why='the socket on the jigs is 24.9 across: thinner gains nothing there, thicker does not go beside a panel')))
