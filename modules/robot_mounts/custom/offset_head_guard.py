"""
@module robot_mounts.custom.offset_head_guard

THE SCREWDRIVER KNOWS ITS FLAT HEAD IS ON, AND CANNOT BREAK IT (offset_head.py: good for 10 N m, the three-stage screwdriver gives 39 in its lowest gear).

  THE LOCK, without electricity: the head's two pins go through the ring on the screwdriver's nose and push a loose plate back; rods on the plate then stand before the THIRD sliding ring, so that it cannot leave the planet carrier and reach the case (lock). The lowest gear needs all three rings in the case, so it is shut; in every other
  gear the motor at its full 3 A peaks near 10 N m. If the lowest gear is in when the head comes, the rods meet the ring, the pins do not go home and the sensors say so.
  THE SENSORS: three yes/no sensors for steel, as on the rotor's disc. Two see the plate in front, one sees it home behind. FREE needs both front ones, HEAD the back one alone; every other reading, all off and all on among them, is a fault and nothing turns. No single broken sensor or wire makes a head look like none (state).
  THE PROOF: at the rack the reading must change with every head taken or left, or a sensor sticks (changed).
  THE SPEED: the lock holds the motor's torque, not what the turning rotors add when a screw gets tight (over_nm). The firmware slows down (open_driver_seat); if it fails, the magnetic coupling cuts the rotors off (open_driver_coupling).

  lock(...)      travel against the ring's own strokes: is the lowest gear shut with the head on, and open without
  state(bits)    'free', 'head' or 'fault'          changed(before, after, took)    did the reading follow
  gears(...)     the gears left with the head on, and the one for a screw: what is sure, what is the peak
  over_nm(...)   what the rotors add at a motor speed; slow_rpm(...) the speed for a permitted addition
  order(...)     what the firmware may do: gear, motor speed for the last half turn, or why nothing
NOT here: which sensor (the clutch sits before the gears, open_driver_coupling, so the rods have the room before the spindle's bearings to share with nothing else), WHICH head is on (M4 or M6: only the rack's place tells), slip of a pin on the land between two holes (reads as a fault: turn some degrees, try again). Nothing built. mm, N m, a minute; pure.
"""
import math

from assembly_orchestrator.custom import ao_arm_layouts as AL
from robot_mounts.custom import offset_head as H
from robot_mounts.custom import open_driver as O

#: of the ring on the nose: wall before the plate, plate, how deep the pins go in, rod, rod_r: on the third ring's solid rim, 22.6 to 24.6, its teeth stand inside that (econ's drawing), free between the rod and the third ring standing forward, cover behind, wider than the plate each side; spring_n: of each of the rods, together some 7 times the weight of plate and rods
GUARD = dict(face_mm=1.5, plate_mm=1.5, pin_in=5.0, rods=3, rod_d=2.0, rod_r=23.6, clear_mm=0.3, cover_mm=1.0, plate_r=(20.0, 24.8), side_mm=0.2, spring_n=0.4)
#: face of the third sliding ring standing forward, and the last carrier's end, from the motor block's front cap (econ's drawing with the magnetic clutch, 2027-01-02)
THIRD_RING_MM, LAST_CARRIER_MM = 83.1, 80.6
#: what offset_head_cad draws that belongs to the screwdriver
ON_TOOL = ('ring on the screwdriver', 'loose plate with rods', 'cover of the ring')
#: front, front, home
STATES = {(1, 1, 0): 'free', (0, 0, 1): 'head'}
SCREW_DEG = 45.0                                                     # from loose to tight, ASSUMED as in open_driver


def lock(g=None):
    """ring places counted from back (on the carrier) to forward (in the case), stroke_mm between"""
    g, R = dict(GUARD, **(g or {})), O.RING
    travel = g['pin_in'] - g['face_mm']
    stops = R['stroke_mm'] + g['clear_mm'] - travel                   # as far forward as the ring gets with the head on
    case_from = R['stroke_mm'] - R['case_mm']
    end = g['pin_in'] + g['plate_mm']
    return dict(travel_mm=travel, ring_stops_mm=stops, short_of_case_mm=case_from - stops, free_of_rods_mm=stops, room_behind_mm=H.STOP['ring_mm'] - g['cover_mm'] - end, shut=case_from - stops > 0.3 and stops > 0.3, opens=g['clear_mm'] > 0)


def rod_mm(nose_mm, pushed=True, g=None):
    """how far the rods stand out behind the ring on the nose, whose front lies nose_mm from the front cap; pushed: head on"""
    g = dict(GUARD, **(g or {}))
    return nose_mm - H.STOP['ring_mm'] - (THIRD_RING_MM + g['clear_mm']) + (lock(g)['travel_mm'] if pushed else 0.0)


def state(bits):
    return STATES.get(tuple(int(b) for b in bits), 'fault')


def changed(before, after, took):
    """took: True, a head was taken from the rack; False, left there"""
    return (state(before), state(after)) == (('free', 'head') if took else ('head', 'free'))


def gears(gearset, motor, size, head=True):
    """with the head on: only gears whose third ring is back. -> (gear or None, [(ratio, sure, peak)]). The gear: peak no more than 1.05 of the screw's torque (and of 10 N m), the highest sure torque of those"""
    nm = min(AL.TIGHTEN_NM[size], 10.0) if head else AL.TIGHTEN_NM[size]
    left = [x for x in gearset['gears'] if x['ok'] and not (head and x['rings'][-1] == 'reduces')]
    row = [dict(ratio=x['ratio'], rings=x['rings'], sure_nm=x['hold_nm'], peak_nm=motor['most_nm'] * x['ratio'] * x['efficiency'], rpm=x['rpm']) for x in left]
    fit = [r for r in row if r['peak_nm'] <= 1.05 * nm]
    return (max(fit, key=lambda r: r['sure_nm']) if fit else None), row


def over_nm(rpm, size, rotors, deg=SCREW_DEG):
    """the screw a spring that reaches its torque over deg; what the rotors still hold when it has the motor's whole torque goes into it on top. No loss counted. The gear falls out"""
    k = AL.TIGHTEN_NM[size] / math.radians(deg)
    return rpm * math.pi / 30.0 * math.sqrt(k * rotors * O.ROTOR_KGM2)


def slow_rpm(add_nm, size, rotors, deg=SCREW_DEG):
    return add_nm / over_nm(1.0, size, rotors, deg)


def order(bits, want_head, size, gearset, motor, rotors, add_share=0.15):
    """want_head: what the plan says is on. The reading must agree. add_share: of the screw's torque that the rotors may add"""
    s = state(bits)
    if s == 'fault':
        return dict(turn=False, why='the plate on the nose is neither in front nor home, or a sensor is broken')
    if (s == 'head') != bool(want_head):
        return dict(turn=False, why='the plan says %s, the nose says %s' % ('head' if want_head else 'no head', s))
    if s == 'free':
        return dict(turn=True, head=False)
    if size not in H.SCREWS:
        return dict(turn=False, why='no flat head for %s' % size)
    g, _ = gears(gearset, motor, size)
    if g is None:
        return dict(turn=False, why='no gear is weak enough for %s' % size)
    rpm = min(motor['run_rpm'], slow_rpm(add_share * AL.TIGHTEN_NM[size], size, rotors))
    return dict(turn=True, head=True, gear=g['ratio'], rings=g['rings'], sure_nm=g['sure_nm'], peak_nm=g['peak_nm'], motor_rpm=rpm, bit_rpm=rpm / g['ratio'], half_turn_s=30.0 * g['ratio'] / rpm, most_nm=g['peak_nm'] + over_nm(rpm, size, rotors))
