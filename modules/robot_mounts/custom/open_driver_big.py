"""
@module robot_mounts.custom.open_driver_big

BIG BOLTS, STRAIGHT DOWN FROM THE GANTRY, with 2, 4, 6 or 8 of our motors (Dustin 2027-01-01; a moving arm takes two at most).

MORE MOTORS DO NOT GIVE MORE TORQUE HERE, THEY GIVE SPEED; THE HEAD GIVES TORQUE. One gearbox for all: with n motors the first gears reduce 12 : n (6, 3, 2, 1.5 to 1), so the switched stages always see what they see with two motors and stay the same parts.
Behind them goes a HEAD: none, or one, two or three more planetary stages of 4 : 1 each, always working (nothing to shift under high load), each larger than the one before. Two motors with the right head tighten the same bolt as eight, in up to four times the time.
  Two motors: in line. Four, six, eight: boxes of two round the gear case (open_driver_split 'beside'), 90, 120 or 180 degrees apart; every box its own disc and drivers.

  head(n)       sizes, by the cube root of torque from econ's M8 stage: a first guess, no design      tool(motors, heads)   gears, weight of motors and gears
  bolt(...)     head, seconds, drive square, posts for one bolt                                       TIGHTEN_NM, SQUARE_NM   tables, both seen only through search
NOT here: bearings, cases, shafts of the heads; the bolt's real friction (torque says little about tension: most of it goes into friction); turning by angle or pulling the bolt (hydraulic tensioners) instead; holding the nut; what holds the work against the torque. mm, kg, N m, MPa; pure.
"""
import math

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_dock as K
from robot_mounts.custom import open_driver_split as S

#: class 8.8 and 10.9, coarse thread, friction 0.14, 90 percent of yield (Nord-Lock's table, 2027-01-01, through search); pitch ISO 261
TIGHTEN_NM = {'M10': (48.0, 68.0), 'M12': (83.0, 117.0), 'M16': (200.0, 285.0), 'M20': (390.0, 550.0), 'M24': (675.0, 960.0), 'M30': (1350.0, 1900.0)}
PITCH_MM = {'M10': 1.5, 'M12': 1.75, 'M16': 2.0, 'M20': 2.5, 'M24': 3.0, 'M30': 3.5}
#: what a driving square is TESTED with: 0.196 s^3 (ISO 3316:1975, superseded, through search)
SQUARE_NM = {s: 0.196 * s ** 3 for s in (6.3, 10.0, 12.5, 20.0, 25.0, 40.0)}
#: what it is tested with over what it works with: ASSUMED 2, about 470 MPa of shear in a plain square; econ finds 152 N m too much for 10 mm (855 MPa) and fit for 12.5 (361)
SQUARE_SPARE = 2.0
MOTORS = (2, 4, 6, 8)
#: spur gears round the middle, module 0.5, box 73 mm from the axis: teeth of pinion, idler, wheel
ROUND = {4: (36, 74, 108), 6: (48, 74, 96), 8: (56, 76, 84)}
STAGE_EFF = 0.98                                                     # one heavy stage, ASSUMED
M8_STAGE = dict(peak_nm=39.3, d_mm=49.2, long_mm=26.5, kg=0.18)      # econ's, margin 2.3

#: the first heavy stage as econ reckoned it, no row yet: 18/18/54, module 1.25, four planets, face 24; margin 2.5, 1.9 if three planets bear. Open: tooth faces 812 MPa (harden sun and planets), planet pins at 1460 N
FIRST_HEAVY = dict(peak_nm=152.0, d_mm=77.0, long_mm=39.0, kg=0.75)


def first_ratio(motors):
    if motors == 2:
        return 6.0
    p, _, w = ROUND[motors]
    return w / p


def head(stages):
    """-> [dict(peak_nm, d_mm, long_mm, kg)] of the heavy stages, each for four times the torque of the one before, same tooth stress: all lengths by the cube root"""
    out = []
    for k in range(1, stages + 1):
        t = 4.0 ** k
        out.append(dict(peak_nm=M8_STAGE['peak_nm'] * t * STAGE_EFF ** k, d_mm=M8_STAGE['d_mm'] * t ** (1 / 3.0), long_mm=M8_STAGE['long_mm'] * t ** (1 / 3.0), kg=M8_STAGE['kg'] * t))
    return out


def tool(motors, heads, two_kg, four_kg):
    """two_kg, four_kg: robotic forms of open_driver_split.variants ('two motors, to M8'; 'four, boxes beside'). A box more: block, cover and sensor, its two gears and its piece of flat case"""
    if motors not in MOTORS:
        raise ValueError('open_driver_big: %r motors (2, 4, 6 or 8)' % motors)
    base = O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)['gears'] if motors == 2 else S.fast('beside')['gears']
    k = (first_ratio(motors) / (6.0 if motors == 2 else 3.0))
    up, e = 4.0 ** heads, STAGE_EFF ** heads
    # torque is the same for any count of motors: n more, ratio n less
    gs = [dict(g, ratio=g['ratio'] * k * up, rpm=g['rpm'] / k / up, efficiency=g['efficiency'] * e, hold_nm=g['hold_nm'] * up * e, drive_nm=g['drive_nm'] * up * e, run_nm=g['run_nm'] * up * e) for g in base]
    box = S.H.BLOCKS[2]['kg'] + 0.10 + 0.07
    return dict(gears=gs, kg=(two_kg if motors == 2 else four_kg + (motors - 4) / 2 * box) + sum(h['kg'] for h in head(heads)), sure_nm=max(g['hold_nm'] for g in gs))


def bolt(size, grade, motors, turn_mm, turn_share, shift_s, angle_deg, apart_mm, arm_mm, allow_mpa, two_kg, four_kg):
    """grade 0: 8.8, 1: 10.9. turn_mm: length screwed in. The smallest head that is sure of the torque; seconds as open_driver.screw reckons them; the peak is 1.19 times what is sure at the same current.
    posts: apart_mm between two, pushed arm_mm over the jig, allow_mpa in bending -> their thickness"""
    nm = TIGHTEN_NM[size][grade]
    for heads in range(4):
        t = tool(motors, heads, two_kg, four_kg)
        if t['sure_nm'] >= nm:
            break
    else:
        return dict(ok=False, why='%s asks %.0f N m, three heavy stages are sure of %.0f' % (size, nm, t['sure_nm']))
    by = sorted(t['gears'], key=lambda g: -g['rpm'])
    fast = next(g for g in by if g['drive_nm'] >= nm * turn_share)
    slow = next(g for g in by if g['hold_nm'] >= nm)
    seat = math.sqrt(nm * math.radians(angle_deg) / (motors * O.ROTOR_KGM2)) * 30.0 / math.pi
    last = lambda g: min(g['rpm'], seat / g['ratio'])
    s = (turn_mm / PITCH_MM[size] - 1.0) / fast['rpm'] * 60.0 + 60.0 / last(fast) + (shift_s if fast is not slow else 0.0) + 30.0 / last(slow)
    peak = nm * O.MOTORS['block 2']['most_nm'] / O.MOTORS['block 2']['hold_nm']
    side = peak * 1000.0 / apart_mm
    return dict(ok=True, nm=nm, peak_nm=peak, heads=heads, seconds=s, rpm=slow['rpm'], kg=t['kg'], square_mm=next((q for q in sorted(SQUARE_NM) if SQUARE_NM[q] >= SQUARE_SPARE * peak), None), side_n=side, post_mm=(32.0 * side * arm_mm / math.pi / allow_mpa) ** (1 / 3.0))


#: real fasteners with much torque, N m; all seen only through search, 2027-01-01
EXAMPLES = {'car wheel nut (Tesla Cybertruck service manual)': 205.0, 'truck wheel nut M22 (Hendrickson: 475 lb-ft)': 645.0, 'bolt M30 class 10.9 (Nord-Lock)': 1900.0,
            'helicopter mast nut, upper end (5000 lb-ft, a popular article, no maintenance manual seen)': 5000.0 * 1.35582}


def last_half_turn(nm, motors):
    """(heavy stages, seconds) for the last half turn alone, the nut already run down by something quicker. motors: any even number: with more than eight the boxes need a second row round, not laid out. Speed is what the first gears 12 : n would give"""
    if motors < 2 or motors % 2:
        raise ValueError('open_driver_big: motors go in pairs')
    low = O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)['gears'][-1]
    h = 0
    while low['hold_nm'] * (4.0 * STAGE_EFF) ** h < nm:
        h += 1
    return h, 30.0 / (low['rpm'] * motors / 2.0 / 4.0 ** h)
