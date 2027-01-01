"""
@module robot_mounts.custom.open_driver_hand

THE HAND-HELD FORM of our own screwdriver (open_driver.py has the core): gear case, thumb slides, trigger, grip, back cover, round econ's block of two motors. A paper layout: sizes and weights, nothing made.

Along the axis z = 0 is the front face of the motor block's cap, the bit points to +z. Angles round the axis as econ counts them, 270 is below.

  axis(...)        where everything sits along the axis: flange, first stage, the two sliding rings in both places, slots, clutch, spindle; how far the motor shaft may stand out
  slides(...)      the cover of a slot must close it in both places of the ring: may two of them follow each other on one side?
  interlock(...)   TRIGGER AND SLIDES HOLD EACH OTHER: pulling the trigger lifts a fork with one tongue each side of the case into a notch of each slide. Trigger pulled: no slide moves. A slide half way: the trigger cannot be pulled. No switch, no wire
  stop_s(...)      how long the motor takes to stop: why a switch on the slide would be too late
  tool(...)        parts, weight, balance, what the wrist holds
  grip_screws(...) what the grip's screws in the two caps carry

The robotic form leaves out slides, fork, trigger, grip; its solenoid frames take the same slots and screws. mm, kg, N m, N; pure.
"""
import math

from robot_mounts.custom import open_driver as O

G = 9.80665
AL_KG = 2.7e-6                                                       # kg/mm3
#: econ's front cap and block, 2027-01-01: shoulder, shaft end beyond the cap's face, screw circle, cap
CAP = dict(d_mm=75.0, thick_mm=10.0, shoulder_d=30.0, shoulder_mm=2.0, shaft_mm=7.0, circle_mm=64.0, screws_deg=(0, 60, 120, 180, 240, 300), rods_deg=(30, 90, 150, 210, 270, 330), rods_circle=67.0, case_max_d=58.0)
BLOCKS = {2: dict(long_mm=82.0, kg=1.44), 4: dict(long_mm=148.0, kg=2.67)}
SENSOR_MM = 12.0
#: two motors: six wire ends leave each through a slot 8 round by 4 along, this far behind the cap's face, at 75 degrees (top, off the middle); a cover leads them back along the block. Not in the weights
WIRES = dict(behind_mm=(24.5, 57.5), deg=75.0, wide_mm=8.0, along_mm=4.0)
#: the two windows with their slides sit upper right and upper left, half way between two of the case's screws: a slide at 0 or 180 would run into a screw head in its back place
SLIDES_DEG = (30.0, 150.0)


#: the steel ring in the case that takes the third ring's dogs (econ, slide_ring.dog_ring, 2027-01-01): bore, outside, long; the case swells to case_d there, over ring and a wall before and behind (COLLAR_MM, ours)
DOG_RING = dict(bore=49.8, out=60.8, long_mm=6.0, case_d=68.0)
COLLAR_MM = 10.0
GRIP_HALF_MM = 18.0                                                 # half the grip along the axis: nearer than this to the wide flange it meets the flange, not the slimmer gear case


def dog_ring_kg(case_d_out):
    """ring (slots not taken off) and the swelling of the case round it"""
    d = DOG_RING
    return math.pi / 4.0 * (d['out'] ** 2 - d['bore'] ** 2) * d['long_mm'] * 7.85e-6 + tube(d['case_d'], case_d_out, COLLAR_MM)


def head_clear_mm(slide_wide, head_d):
    """room between a slide (slide_wide round the case) and the nearest screw head of the flange, along the circle of the screws"""
    near = min(abs(a - s) for a in SLIDES_DEG for s in CAP['screws_deg'])
    return CAP['circle_mm'] * math.sin(math.radians(near) / 2.0) - slide_wide / 2.0 - head_d / 2.0


def axis(stage1_mm, clutch_mm, spindle_mm, pin_mm, play_mm, stages_mm=O.LONG_MM):
    """stage1_mm: from the cap's face to where the second stage begins. The ring goes BACK to turn its stage as one piece, FORWARD to stand in the case and reduce; its groove is in its middle. play_mm: free at each end of a slot. stages_mm: how long each switched stage is; its ring is one stroke shorter"""
    R, out, z = O.RING, [], stage1_mm
    for long in stages_mm:
        ring = long - R['stroke_mm']
        back = z + ring / 2.0
        out.append(dict(z0=z, ring_back=(z, z + ring), ring_forward=(z + R['stroke_mm'], z + R['stroke_mm'] + ring), pin_back=back, pin_forward=back + R['stroke_mm'],
                        slot=(back - pin_mm / 2.0 - play_mm, back + R['stroke_mm'] + pin_mm / 2.0 + play_mm)))
        z += long
    return dict(stages=out, gears_end=z, clutch_end=z + clutch_mm, tip=z + clutch_mm + spindle_mm, web_mm=out[1]['slot'][0] - out[0]['slot'][1], shaft_over_mm=CAP['shaft_mm'] - stage1_mm)


def slides(ax, lap_mm, other=1):
    """a cover sits on the pin and laps over the slot's ends by lap_mm in either place -> its length, how near two covers come with the first ring forward and the second back, and whether they fit on one side; other: which ring besides the first"""
    s = ax['stages'][0]
    half = max(s['slot'][1] - s['pin_back'], s['pin_forward'] - s['slot'][0]) + lap_mm
    gap = ax['stages'][other]['pin_back'] - s['pin_forward'] - 2 * half
    return dict(long_mm=2 * half, gap_mm=gap, one_side=gap >= 0)


def interlock(tongue_mm, notch_mm, depth_mm, lift_mm, trigger_mm, start_mm):
    """Each slide has two notches one stroke apart. trigger_mm: the finger's full travel, which lifts the fork by lift_mm; start_mm: travel at which the motor may begin.
    hold_mm: the least length ring and carrier, or ring and case, still have in each other when the tongue just enters; in_mm: how deep the tongue is when the motor begins"""
    R, off = O.RING, (notch_mm - tongue_mm) / 2.0
    d = dict(off_mm=off, hold_mm=min(R['case_mm'], R['carrier_mm']) - off, land_mm=R['stroke_mm'] - notch_mm, in_mm=lift_mm * start_mm / trigger_mm - (lift_mm - depth_mm), deep_mm=depth_mm)
    return dict(d, ok=off > 0 and d['hold_mm'] > 0 and d['land_mm'] > 0 and d['in_mm'] > 0)


def stop_s(rotors, rpm, brake_nm):
    """seconds to bring the rotors from rpm to rest with brake_nm, gears left out"""
    return rotors * O.ROTOR_KGM2 * rpm * math.pi / 30.0 / brake_nm


def tube(d_out, d_in, long):
    return math.pi / 4.0 * (d_out ** 2 - d_in ** 2) * long * AL_KG


def tool(motors, ax, gears_kg, case, cover, parts, grip, grip_z):
    """case: dict(d_out, d_in, flange_mm); cover: dict(wall_mm) over the block's back end, its nut and the sensor; the block itself is closed all round by its distance rings; parts: [(name, kg, z)]; grip: dict(kg, down_mm); grip_z: where the hand's middle is along the axis, None: under the balance point"""
    b = BLOCKS[motors]
    back = -b['long_mm'] - SENSOR_MM
    D, w = CAP['d_mm'], cover['wall_mm']
    f, L = case['flange_mm'], ax['clutch_end']
    ps = [('motor block', b['kg'], -b['long_mm'] / 2.0), ('back cover', tube(D, D - 2 * w, SENSOR_MM) + math.pi / 4 * D * D * w * AL_KG, back + SENSOR_MM / 3.0),
          ('gear case', tube(CAP['d_mm'], case['d_in'], f) + tube(case['d_out'], case['d_in'], L - f), L / 2.0), ('gears', gears_kg, (ax['stages'][0]['z0'] + ax['gears_end']) / 2.0)] + list(parts)
    top = sum(p[1] for p in ps)
    bal = sum(p[1] * p[2] for p in ps) / top
    z = bal if grip_z is None else grip_z
    arm = (D if z < f + GRIP_HALF_MM else case['d_out']) / 2.0 + grip['down_mm']
    return dict(kg=top + grip['kg'], long_mm=ax['tip'] - back, d_mm=D, back=back, balance_z=bal, grip_z=z, arm_mm=arm, down_nm=top * G * arm / 1000.0, level_nm=top * G * abs(bal - z) / 1000.0, hand_n=1000.0 / arm, parts=ps + [('grip', grip['kg'], z)])


def grip_screws(bit_nm, motors, deg):
    """two M3 from below in the rim of each cap, deg either side of straight down. -> pull of one screw when the bit's torque tips the grip sideways, and how near the holes come to econ's screws and rods (middle to middle, at the screw's circle)"""
    half = CAP['d_mm'] / 2.0 * math.sin(math.radians(deg))
    near = lambda a, c: 2 * c / 2.0 * math.sin(math.radians(min(abs((270 + s * deg) - x) for s in (-1, 1) for x in a)) / 2.0)
    return dict(pull_n=bit_nm * 1000.0 / (2 * half) / 2.0, apart_mm=2 * half, to_screw_mm=near(CAP['screws_deg'], CAP['circle_mm']), to_rod_mm=near(CAP['rods_deg'], CAP['rods_circle']))
