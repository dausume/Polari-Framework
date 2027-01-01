"""
@module robot_mounts.custom.open_driver_control

HOW OUR OWN SCREWDRIVER KNOWS WHERE ITS ROTORS STAND AND WHEN THE SCREW SEATS. Rules on paper, for the firmware to come; nothing run on a motor.

THE DISC: a steel disc on the motor shaft with four teeth, each 45 degrees wide, like the rotors' own count; three yes/no sensors 30 degrees apart, and the same three once more a few degrees on, one row for each way of turning. Together they change every 15 degrees and never read all-on or all-off: those two mean a broken sensor or wire. Sure from
the first moment, without turning first. Any sensor that tells steel from no steel will do; which one is open.
  The three phases change over every 30 degrees, the second rotor 15 later: every change of either motor, turning forward, can fall on an edge of the same disc. Turning BACK (to take a screw out) the changes lie mirrored, and would fall on the same edges only if the change-over angle were
  a whole number of 7.5 degrees before the aligned place (shared()). econ simulated it: 2 degrees (CHANGE), so one row misses by 4 and is too weak to take out an M5. Hence the second row, second_row() degrees from the first.
  Running fast a phase must be switched on earlier than at standstill: by time from the last edge. Not here.

THE SCREW: nobody tells the tool how long the screw is. Either it is told (seat_rpm in open_driver.py: slow for the last turn), or it runs in all the way no faster than it can still stop once the torque begins to rise (find_rpm, unknown_screw).
Degrees of the rotor, 0 where phase A's tooth is aligned; N m, s; pure.
"""
import math

from assembly_orchestrator.custom import ao_arm_layouts as AL
from robot_mounts.custom import open_driver as O

TEETH, TOOTH_DEG, SENSORS = 4, 45.0, (0.0, 30.0, 60.0)
PERIOD, STROKE, STEP = 90.0, 30.0, 15.0
_EPS = 1e-9
#: degrees before the aligned place at which the next phase gives more, the same at 1.9 and 3 A (econ, simulated, 2027-01-01)
CHANGE = 2.0
#: what two spread motors are sure of at 3 A (lower, upper reading) when the change comes so many degrees late (+) or early (-): early is forgiving, late is not
OFF_NM = {0: (0.073, 0.080), 1: (0.069, 0.073), 2: (0.056, 0.056), 3: (0.027, 0.042), 5: (0.011, 0.015), -1: (0.058, 0.070), -2: (0.058, 0.062), -3: (0.057, 0.057), -5: (0.054, 0.056)}
#: braking torque of ONE motor, current held at 3 A from 36 V, the least of 5400, 3000, 1500 a minute (two: 0.088, 0.091, 0.094); part of what the rotors hold comes back into the supply
BRAKE_NM = 0.044


def read(angle, mount):
    """the three sensors at this rotor angle; mount: how the disc is turned on the shaft"""
    return tuple(int((angle - mount - s + _EPS) % PERIOD < TOOTH_DEG) for s in SENSORS)


#: reading -> which 15 degree piece of the period, 0 to 5
PIECE = {read(STEP * k + STEP / 2.0, 0.0): k for k in range(6)}


def piece(bits):
    """None: no such reading in a whole disc, stop the motor"""
    return PIECE.get(tuple(bits))


def phase_true(angle, change, way, offset):
    """the phase (0, 1, 2) that should carry current, from the exact angle. change: how many degrees BEFORE its aligned place a phase hands over to the next; each works for 30 degrees. way: +1, -1; offset: this rotor against the first"""
    a = way * (angle - offset)
    k = math.ceil((a + change) / STROKE - _EPS)                      # aligned places of the phases lie at 30 k
    return (way * k) % 3


def table(change, way, offset):
    """what the firmware looks up: piece -> phase, the disc mounted so that its edges lie on the forward change-over. Taken at the middle of each piece"""
    return tuple(phase_true(-change + STEP * k + STEP / 2.0, change, way, offset) for k in range(6))


def shared(change):
    """degrees by which the backward changes miss the disc's edges; 0: one disc is exact both ways"""
    r = (2.0 * change) % STEP
    return min(r, STEP - r)


def second_row(change):
    """how far the row for turning back stands from the row for turning forward, in the way of turning forward"""
    return 2.0 * change


def table_back(change, offset):
    """piece of the SECOND row -> phase, turning back"""
    return tuple(phase_true(change + STEP * k + STEP / 2.0, change, -1, offset) for k in range(6))


def find_rpm(name, rotors, angle_deg, ratio, brake_nm, seen_share):
    """the fastest the motor may run in while it does not know when the head comes down. From loose to tight the torque rises evenly over angle_deg; the tool notices at seen_share of the full torque and brakes with brake_nm at the motor.
    What the rotors hold must go into the screw and the brake before the screw is tight. angle_deg, seen_share: ASSUMED by the caller; losses in the gears left out"""
    phi = math.radians(angle_deg)
    joule = AL.TIGHTEN_NM[name] * phi / 2.0 + brake_nm * ratio * phi * (1.0 - seen_share)
    return math.sqrt(2.0 * joule / (rotors * O.ROTOR_KGM2)) * 30.0 / math.pi


def unknown_screw(gearset, motor, name, long_mm, rotors, angle_deg, turn_share, seen_share, shift_s):
    """seconds for a screw of a length the tool does not know; the best of the gears that give turn_share of the torque while running in. Then as screw(): change, tighten half a turn slowly"""
    nm = AL.TIGHTEN_NM[name]
    by = sorted((g for g in gearset['gears'] if g['ok']), key=lambda g: g['ratio'])
    slow = next((g for g in by if g['hold_nm'] >= nm), None)
    if slow is None:
        return dict(ok=False, why='%s asks %g N m' % (name, nm))
    best = None
    for g in by:
        if g['run_nm'] < nm * turn_share:
            continue
        rpm = min(motor['run_rpm'], find_rpm(name, rotors, angle_deg, g['ratio'], rotors * BRAKE_NM, seen_share))
        last = min(slow['rpm'], O.seat_rpm(name, rotors, angle_deg) / slow['ratio'])
        s = long_mm / AL.PITCH_MM[name] / (rpm / g['ratio']) * 60.0 + (shift_s if g is not slow else 0.0) + 30.0 / last
        if best is None or s < best['seconds']:
            best = dict(ok=True, run_in=g['ratio'], tighten=slow['ratio'], motor_rpm=rpm, seconds=s)
    return best
