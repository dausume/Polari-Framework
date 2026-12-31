"""
@module mech_pulleys.custom.joint_seat

The output end of one of our drive units at a joint of a maker's arm: the flange, the spindle, its two bearings, the screws on both sides and what length that adds (Dustin 2026-12-31, relayed by isle: plan A
of the OpenArm with our own drives first).

  joint_seat(...)   analysis mech-joint-seat

The flange copies the maker's turning circle, so the maker's bracket fits unchanged. Loads: the unit's own peak torque; the tilt another joint can put on it by pushing the hand sideways at ITS peak torque;
the weight that hangs beyond. Screws are asked for what they must bear (the yield stress they need), not assumed to have it. Bearings: static load by Stribeck, C0 = 12.3 Z D^2 N for balls of D mm, balls
ESTIMATED from the ring sizes, for no bearing's load is held here. MODEL, nothing made.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

VERSION = 'mjs-1'
G = 9.80665
RULE = dict(margin=2.0, friction_margin=1.3, mu=0.15, tighten_share=0.7, spindle_mpa=100.0, wall_least_mm=4.0, spread_mm=[20, 30, 40, 50, 60], ball_share=0.30, fill=0.60, stribeck=12.3, flange_mm=8.0, web_mm=5.0, screw_yield_most_mpa=640.0, pins=3, web_tears_mpa=84.0, bracket_most_mm=10.0, pin_sizes_mm=[3.0, 4.0, 5.0, 6.0, 8.0], pin_shear_mpa=165.0, pin_bears_mpa=80.0, bracket_mm=5.0,
            rods=4, rod_circle_mm=107.0, rod_mm=6.0, brake_long_mm=20.0, brake_kg=0.62)
RULE_BASIS = dict(pins='isle 2026-12-31: three thin pins leave more metal beside the screw holes than two thick ones; holes reamed together with the bracket', web_tears_mpa='isle: 0.577 of 145 MPa, 5052',
                  screw_yield_most_mpa='common steel screws of strength 8.8; what is asked beyond is refused', pin_shear_mpa='planning stress: 0.577 of 285 MPa, plain carbon steel', pin_bears_mpa='planning stress on the hole in a 5052 bracket, below its yield of 193',
                  bracket_mm='thinnest maker\'s bracket at these joints (J2_A)', margin='chosen: static, on screws, spindle and bearings', mu='chosen low: dry steel on aluminium', tighten_share='chosen: share of the yield a screw is drawn to', spindle_mpa='planning stress for plain carbon steel, far below any grade\'s yield',
                  ball_share='ESTIMATE: ball diameter as a share of ring height (outside less bore)', fill='ESTIMATE: share of the ball circle filled by balls in a deep groove bearing', stribeck='Stribeck\'s static rule for deep groove ball bearings, N per ball and mm2',
                  rod_circle_mm='PROPOSED: just outside the motors', rod_mm='PROPOSED: M6 rods through the frame of the unit', brake_long_mm='isle, shelving-motor-brake 2026-12-31', brake_kg='isle, shelving-motor-brake 2026-12-31')
#: thin section ball bearings by ring size: code, bore, outside, wide (mm); sizes are the common 68 series
RINGS = (('6804', 20, 32, 7), ('6805', 25, 37, 7), ('6806', 30, 42, 7), ('6807', 35, 47, 7), ('6808', 40, 52, 7), ('6809', 45, 58, 7), ('6810', 50, 65, 7), ('6811', 55, 72, 9), ('6812', 60, 78, 10))
#: tensile stress area of coarse threads, mm2: pi/4 (d - 0.9382 p)^2
PITCH = {3.0: 0.5, 4.0: 0.7, 5.0: 0.8, 6.0: 1.0}


def _g(r, k):
    return r.get(k) if isinstance(r, dict) else getattr(r, k, None)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _rows(manager, cls):
    held = list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager else []
    if held:
        return held
    from mech_pulleys import mech_pulleys_seed as S
    return S.SEEDS.get(cls, [])


def screw_area(d):
    return math.pi / 4.0 * (d - 0.9382 * PITCH[d]) ** 2


def screws(torque_nm, tilt_nm, pull_n, n, circle_mm, d, k):
    """n screws on a circle: the joint slips on friction alone, and the worst screw is pulled by the tilt. What yield stress they need, drawn to tighten_share of it."""
    r = circle_mm / 2000.0
    slip = torque_nm * k['friction_margin'] / (k['mu'] * n * r)                              # clamp each must keep so that nothing slips
    tilt = 4.0 * tilt_nm / (n * circle_mm * 1e-3) + pull_n / n
    draw = slip + tilt
    a = screw_area(d)
    shear = torque_nm / (n * r) / a
    return dict(count=n, thread_mm=d, circle_mm=circle_mm, tilt_pull_n=round(tilt), clamp_n=round(slip), needs_yield_mpa=round(draw / a / k['tighten_share']), shear_if_it_slips_mpa=round(shear, 1))


def pinned(torque_nm, tilt_nm, n, circle_mm, d, k):
    """Pins between flange and bracket take the turning, the screws only the tilt: pin size by its own shear and by how it bears on the bracket's hole."""
    each = torque_nm * k['margin'] / (k['pins'] * circle_mm / 2000.0)
    best = None
    for p in k['pin_sizes_mm']:
        # metal left between a pin and the screw hole next to it, both on the circle, half a gap apart
        web = circle_mm * math.sin(math.pi / (2 * n)) - p / 2.0 - (d + 0.3) / 2.0
        if web <= 0.5 or each / (math.pi * p * p / 4.0) > k['pin_shear_mpa']:
            continue
        t = max(each / (p * k['pin_bears_mpa']), each / (2.0 * web * k['web_tears_mpa']))
        if best is None or t < best[1] - 1e-9:
            best = (p, t, web)
    size, thick = (best[0], math.ceil(best[1])) if best and best[1] <= k['bracket_most_mm'] else (None, None)
    draw = 4.0 * tilt_nm / (n * circle_mm * 1e-3) * k['margin']
    return dict(count=k['pins'], size_mm=size, each_n=round(each), bracket_least_mm=thick, web_mm=round(best[2], 2) if best else None, screws_need_yield_mpa=round(draw / screw_area(d) / k['tighten_share']))


def ring_c0(bore, outside, k):
    ball = k['ball_share'] * (outside - bore)
    z = int(k['fill'] * math.pi * (bore + outside) / 2.0 / ball)
    return k['stribeck'] * z * ball * ball, ball, z


@read_only
def joint_seat(manager=None, drive='', brake='', side_n='', hung_kg='', hung_at_mm='', knobs=''):
    """analysis mech-joint-seat"""
    row = next((r for r in _rows(manager, 'MechArmJointDrive') if _g(r, 'name') == drive), None)
    if row is None:
        return dict(ok=False, error='drive: one of the MechArmJointDrive rows')
    face = next((r for r in _rows(manager, 'MechArmJointFace') if _g(r, 'joint_ref') == _g(row, 'joint_ref') and str(_g(row, 'arm_ref')).startswith(_g(r, 'arm_ref'))), None)
    if face is None:
        return dict(ok=False, error='no MechArmJointFace row for %s of %s' % (_g(row, 'joint_ref'), _g(row, 'arm_ref')))
    try:
        given = json.loads(knobs) if isinstance(knobs, str) and knobs else (knobs or {})
    except ValueError as e:
        return dict(ok=False, error='knobs is JSON: %s' % e)
    if set(given) - set(RULE):
        return dict(ok=False, error='no such knob: %s' % sorted(set(given) - set(RULE)))
    k = dict(RULE, **given)
    T, reach = _num(_g(row, 'peak_torque_nm')), _num(_g(face, 'reach_beyond_mm'))
    kg, at = _num(hung_kg), _num(hung_at_mm)
    if not T or not reach or kg is None or at is None:
        return dict(ok=False, error='state hung_kg and hung_at_mm: what hangs beyond the joint and how far along its axis its middle lies from the front bearing')
    F, whence = _num(side_n), 'stated'
    if F is None:                                                       # the joint square to this one pushes the hand until its own drive gives way
        other = next((r for r in _rows(manager, 'MechArmJointDrive') if _g(r, 'plan_ref') == _g(row, 'plan_ref') and _g(r, 'joint_ref') == _g(face, 'side_joint_ref')), None)
        far = next((_num(_g(r, 'reach_beyond_mm')) for r in _rows(manager, 'MechArmJointFace') if _g(r, 'joint_ref') == _g(face, 'side_joint_ref') and _g(r, 'arm_ref') == _g(face, 'arm_ref')), None)
        if other is None or not far:
            return dict(ok=False, error='state side_n: no drive of joint %s in this plan to take it from' % _g(face, 'side_joint_ref'))
        F, whence = _num(_g(other, 'peak_torque_nm')) / (far * 1e-3), 'peak of %s at the finger tips' % _g(face, 'side_joint_ref')
    tilt = F * reach * 1e-3 + kg * G * at * 1e-3
    weight = kg * G
    turn = screws(T, tilt, 0.0, int(_g(face, 'turn_screws')), _num(_g(face, 'turn_circle_mm')), _num(_g(face, 'turn_thread_mm')), k)
    pins = None
    if turn['needs_yield_mpa'] > k['screw_yield_most_mpa']:
        pins = pinned(T, tilt, turn['count'], turn['circle_mm'], turn['thread_mm'], k)
    # spindle: twist and bending together, hollow; the flange needs room for its screws round the circle
    need_d = (32.0 * math.sqrt((tilt * k['margin']) ** 2 + 0.75 * (T * k['margin']) ** 2) * 1e3 / (math.pi * k['spindle_mpa'])) ** (1 / 3.0)
    tried, seat = [], None
    for code, bore, out, wide in RINGS:
        c0, ball, z = ring_c0(bore, out, k)
        inner = bore - 2 * k['wall_least_mm']
        hollow = (1 - (inner / bore) ** 4) ** (1 / 3.0) * bore
        for s in k['spread_mm']:
            front = (tilt * 1e3 / s) + F + weight
            ok = c0 >= k['margin'] * front and hollow >= need_d
            tried.append(dict(bearing=code, spread_mm=s, front_n=round(front), static_n=round(c0), spindle_as_solid_mm=round(hollow, 1), ok=ok))
            if ok:
                long_ = s + wide + k['web_mm'] + k['flange_mm']
                cand = dict(bearing=code, bore_mm=bore, outside_mm=out, wide_mm=wide, spread_mm=s, front_n=round(front), static_n=round(c0), balls='%d of %.1f mm, estimated' % (z, ball), spindle_out_mm=bore, spindle_hole_mm=inner, long_mm=long_)
                if seat is None or (long_, out) < (seat['long_mm'], seat['outside_mm']):
                    seat = cand
    box = json.loads(_g(row, 'box_json') or '{}')
    body = screws(T, tilt, 0.0, int(k['rods']), k['rod_circle_mm'], k['rod_mm'], k)
    whole = None
    if seat and box.get('length_mm'):
        # the unit's own front plate goes into the bearing housing
        whole = dict(long_mm=round(box['length_mm'] - 6.0 + seat['long_mm'] + (k['brake_long_mm'] if str(brake).lower() in ('yes', 'true', '1') else 0.0), 1), across_mm=box['across_mm'],
                     kg=round(_num(_g(row, 'mass_kg')) + (k['brake_kg'] if str(brake).lower() in ('yes', 'true', '1') else 0.0), 2), bought_long_mm=_num(_g(face, 'bought_long_mm')), bought_across_mm=_num(_g(face, 'bought_across_mm')))
    holds = turn['needs_yield_mpa'] <= k['screw_yield_most_mpa'] or bool(pins and pins['size_mm'] and pins['screws_need_yield_mpa'] <= k['screw_yield_most_mpa'])
    # a circle of our own on which the same screws would hold by friction alone
    own = next((c for c in range(int(turn['circle_mm']), 201, 2) if screws(T, tilt, 0.0, turn['count'], float(c), turn['thread_mm'], k)['needs_yield_mpa'] <= k['screw_yield_most_mpa']), None)
    return dict(ok=True, version=VERSION, verdict='found' if seat and holds else 'none', grip='friction' if not pins else 'pins and screws' if holds else 'neither friction nor pins hold on this circle', pins=pins, friction_circle_mm=own, joint=_g(row, 'joint_ref'), loads=dict(torque_nm=round(T, 1), side_n=round(F, 1), side_from=whence, tilt_nm=round(tilt, 1), hung_n=round(weight, 1)),
                flange=dict(turn, thick_mm=k['flange_mm'], outside_mm=round(_num(_g(face, 'turn_circle_mm')) + 3.0 * _num(_g(face, 'turn_thread_mm')), 1), copies='the maker\'s turning circle: %s' % _g(face, 'bought')),
                spindle_least_solid_mm=round(need_d, 1), seat=seat, body=body, whole=whole, tried=len(tried), closest=None if seat else max(tried, key=lambda t: t['static_n'] / t['front_n']), rule=k, rule_basis=RULE_BASIS,
                source=_g(face, 'source'), licence=_g(face, 'licence'),
                not_checked=['whether the unit has room at the joint through its whole turn', 'life of the bearings', 'housing and plates, the thread in the flange', 'the spindle\'s stiffness and its step to the flange', 'cables through the hollow spindle', 'mass of flange, spindle and housing: not in the unit\'s weight'])
