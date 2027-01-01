"""
@module robot_mounts.custom.open_driver_control

HOW OUR OWN SCREWDRIVER KNOWS WHERE ITS ROTORS STAND AND WHEN THE SCREW SEATS. Rules on paper, for the firmware to come; nothing run on a motor.

THE DISC: a steel disc on the motor shaft with four teeth, each 45 degrees wide, like the rotors' own count; three yes/no sensors 30 degrees apart, nothing more (both_table, the rule to use: two phases at once where both pull the right way, at no more than 3 A each). Together they change every 15 degrees and never read all-on or all-off: those two mean a broken sensor or wire. Sure from
the first moment, without turning first. Any sensor that tells steel from no steel will do; which one is open.
  The three phases change over every 30 degrees, the second rotor 15 later: every change of either motor, turning forward, can fall on an edge of the same disc. Turning BACK (to take a screw out) the changes lie mirrored, and would fall on the same edges only if the change-over angle were
  a whole number of 7.5 degrees before the aligned place (shared()). econ simulated it: 2 degrees (CHANGE), so with ONE phase at a time one row misses by 4 and is too weak to take out an M5; that rule would need a second row, second_row() degrees from the first. Kept for comparison.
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


#: ONE phase at 3 A, N m at -45, -43.5, ... 0 degrees from its aligned place (econ, simulated, 2027-01-01, steps of 1.5), read two ways; past the aligned place the same with the sign turned. Between -18 and -13.5 the spline's jump is the mesh, econ believes
PHASE_NM = {'spline': tuple(v / 1000.0 for v in (0, .6, 1.2, 2.1, 3.4, 5.0, 7.6, 11.8, 19.2, 33.7, 47.6, 52.0, 51.8, 51.4, 51.3, 50.6, 49.6, 50.2, 39.8, 55.7, 63.2, 48.9, 52.6, 51.0, 51.0, 49.5, 48.2, 46.3, 40.8, 25.8, 0)),
            'smoothed': tuple(v / 1000.0 for v in (0, -.4, .7, 2.8, 4.4, 4.8, 6.0, 11.2, 21.5, 34.4, 45.3, 51.5, 53.0, 52.3, 51.1, 49.9, 48.6, 47.7, 48.8, 51.8, 55.2, 56.2, 54.0, 50.2, 48.0, 48.7, 50.4, 48.7, 39.7, 22.5, 0))}
#: what two neighbouring phases at once really give of the sum of each alone: 93 to 100 percent before the aligned place, 87 to 90 at 1.5 past it (econ, one field solution); taken off every torque here
TOGETHER = 0.95


#: econ's own sums under both_table for two motors, turning forward, by how far the disc sits off (+ late): lower reading, plain sums before TOGETHER. From 1 percent above to 11 below this file's; why is NOT settled. The lower of the two is what is relied on
ECON_SURE = {0: 0.097, 1: 0.082, 2: 0.071, 3: 0.064, -1: 0.092, -2: 0.070, -3: 0.058}


def phase_nm(a, read_as):
    """torque of one phase at a degrees from its aligned place (any angle), forward positive; straight lines between econ's points"""
    a = (a + 45.0) % PERIOD - 45.0
    if a > 0:
        return -phase_nm(-a, read_as)
    x = (a + 45.0) / 1.5
    i = min(29, int(x))
    t = PHASE_NM[read_as]
    return t[i] + (t[i + 1] - t[i]) * (x - i)


def both_table(way, offset):
    """THE RULE TO USE: each phase is on all the way it pulls right, from 45 degrees before its aligned place to it, so that two are on for half the time. piece of ONE row, disc edges at 0, 15, 30 ... -> phases with current. All changes lie on multiples of 15 both ways"""
    return tuple(tuple(p for p in range(3) if 0.0 < (way * (30.0 * p + offset - (STEP * k + STEP / 2.0))) % PERIOD < 45.0) for k in range(6))


def torque(angle, way, offsets, late, read_as):
    """all motors together at this angle under both_table, N m in the way of turning; offsets: one a motor; late: how far the disc sits off, + switches late when turning forward"""
    bits, out = read(angle, late), 0.0
    for o in offsets:
        out += sum(way * phase_nm(angle - o - 30.0 * p, read_as) for p in both_table(way, o)[piece(bits)])
    return TOGETHER * out


def sure_and_most(way, offsets, late):
    """(least, most) over a turn and both readings of the table: least tightens the screw, most loads the teeth. The least lies right beside a change, so both sides of every change are looked at"""
    at = [i * 0.25 + 0.01 for i in range(360)] + [STEP * k + late + d for k in range(6) for d in (-0.001, 0.001)]
    v = [torque(a, way, offsets, late, r) for r in PHASE_NM for a in at]
    return min(v), max(v)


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
        if g['drive_nm'] < nm * turn_share:
            continue
        rpm = min(motor['run_rpm'], find_rpm(name, rotors, angle_deg, g['ratio'], rotors * BRAKE_NM, seen_share))
        last = min(slow['rpm'], O.seat_rpm(name, rotors, angle_deg) / slow['ratio'])
        s = long_mm / AL.PITCH_MM[name] / (rpm / g['ratio']) * 60.0 + (shift_s if g is not slow else 0.0) + 30.0 / last
        if best is None or s < best['seconds']:
            best = dict(ok=True, run_in=g['ratio'], tighten=slow['ratio'], motor_rpm=rpm, seconds=s)
    return best
