"""
@module robot_mounts.custom.open_driver_split

FOUR MOTORS IN TWO BOXES, one each side of our own screwdriver (Dustin 2027-01-01), against two or four in one line. Each box is econ's block of two motors as it is, with its own disc, sensors and two drivers; both drive one wheel in the middle.

  beside   the boxes stand left and right of the gear case, their shafts to the back; pinion, idler, wheel in a flat case behind. Shortest; wide
  behind   the boxes lie side by side behind the gear case; pinion on wheel, no idler. Narrower; longer

FOUR MOTORS NEED HALF THE RATIO: the spur gears give 3 : 1 in place of the first planetary stage's 6 : 1. Every switched stage then sees what it sees with two motors, so it is the same part with the same margin, and the bit turns twice as fast in every gear: 3, 12, 48, 192 to 1.
COOLING IS OPEN: a box cools like the two-motor block only if air gets round it, a few cm from the next warm thing (econ). Beside, the gear case is 6 mm away (1.5 at the dog ring); behind, the other box 2 mm. So LOSS_W by the share of a box's rim that a near neighbour covers: half covered still beats an inner motor of four in line, 3.4 W, unless the gear case is hot itself, which is not in it.
At full speed four motors hold 16 J however they stand: the seating speeds for four apply. Each box gives what its current says, so the two share as evenly as the current is measured. econ checked the spur teeth in steel: margins of 15 and more.

  spur(...)     teeth, sizes, weight, tooth stress of the transfer      fast(...)   the gear list for four motors
  layout(...)   the parts of one layout in space                       feel(...)   weight, size, balance, how hard it is to swing
x: to the right, z: to the bit, both from the bit's axis and the front of the block's cap (in line) or of the transfer case (boxes). mm, kg, N m; weights of the transfer are solid discs and plates: too much rather than too little. Pure.
"""
import math

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_hand as H

G, STEEL_KG = 9.80665, 7.85e-6
R_BOX = H.CAP['d_mm'] / 2.0
#: spur gears: module, teeth of pinion, idler (0: none), wheel
SPUR = {'beside': dict(module=0.5, pinion=36, idler=74, wheel=108), 'behind': dict(module=0.6, pinion=32, idler=0, wheel=96)}
MESH = 0.98                                                          # one spur mesh, ASSUMED
#: what one motor of a box may lose without end, W, by the covered share of the rim (econ, rough, 2027-01-01)
LOSS_W = {0.0: 5.2, 0.25: 4.5, 0.5: 3.8}
FACE_MM, CASE_MM, WALL_MM = 4.0, 12.0, 2.0                           # width of the spur gears; the flat case, outside; its wall


def spur(kind, box_peak_nm):
    """box_peak_nm: the most one box of two motors gives. centre_mm: bit's axis to the box's; stress by Lewis with a form factor of 0.3 (low for these tooth counts), MPa"""
    s = SPUR[kind]
    d = {k: s['module'] * s[k] for k in ('pinion', 'idler', 'wheel')}
    disc = lambda x: math.pi / 4.0 * x * x * FACE_MM * STEEL_KG
    centre = (d['pinion'] + d['wheel']) / 2.0 + d['idler']
    area = math.pi * R_BOX ** 2 + 2 * centre * 2 * R_BOX
    rim = (2 * math.pi * R_BOX + 4 * centre) * (CASE_MM - 2 * WALL_MM) * WALL_MM
    return dict(ratio=s['wheel'] / s['pinion'], efficiency=MESH ** (2 if s['idler'] else 1), centre_mm=centre, gears_kg=2 * disc(d['pinion']) + 2 * disc(d['idler']) + disc(d['wheel']), case_kg=(2 * WALL_MM * area + rim) * H.AL_KG,
                mpa=2000.0 * box_peak_nm / d['pinion'] / (FACE_MM * s['module'] * 0.3), rim_m_s=math.pi * d['pinion'] / 1000.0 * O.MOTORS['block 2']['run_rpm'] / 60.0)



def pause_s(seconds, loss_w):
    """seconds from one screw to the next, for ever, when each takes `seconds` at full current all the time (more than it takes)"""
    return seconds * O.BURST_W * O.PHASES_ON / loss_w


def fast(kind):
    """the two-motor tool's gears with the spur gears in place of the first planetary stage: half the ratio, twice the speed, twice the motors"""
    two = O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)
    first = O.gears(O.STAGES_M8[:1], O.MOTORS['block 2'], 2.0)
    s = spur(kind, O.MOTORS['block 2']['most_nm'])
    k, e = first['gears'][0]['ratio'] / s['ratio'], s['efficiency'] / first['gears'][0]['efficiency']
    out = [dict(g, ratio=g['ratio'] / k, rpm=g['rpm'] * k, efficiency=g['efficiency'] * e, run_nm=g['run_nm'] * e * 2 / k, drive_nm=g['drive_nm'] * e * 2 / k, hold_nm=g['hold_nm'] * e * 2 / k) for g in two['gears']]
    return dict(gears=out, kg=two['kg'] - first['kg'] + s['gears_kg'])


def layout(kind, case, small, grip, side_handle):
    """kind: 'two', 'four' in line, 'beside', 'behind'. case: as open_driver_hand.tool; small: [(name, kg, mm from the end of the gears)]; grip: dict(kg, down_mm); side_handle: (kg, mm of its middle from the axis).
    -> parts [(name, kg, x, z, radius, long)], with radius 0 a point"""
    line = kind in ('two', 'four')
    ax = H.axis(9.0 if line else 2.0, 14.0, 40.0, 3.0, 0.3, O.LONG_M8_MM)
    end, L = ax['gears_end'], ax['clutch_end']
    kg = O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)['kg'] if line else fast(kind)['kg']
    ps = [('gears', kg, 0.0, end / 2.0, 0.0, 0.0), ('gear case', H.tube(case['d_out'], case['d_in'], L) + (H.tube(H.CAP['d_mm'], case['d_out'], case['flange_mm']) if line else 0.0), 0.0, L / 2.0, 0.0, 0.0), ('side handle', side_handle[0], side_handle[1], end, 0.0, 0.0),
          ('dog ring', H.dog_ring_kg(case['d_out']), 0.0, end - H.DOG_RING['long_mm'] / 2.0, 0.0, 0.0)]
    ps += [(n, k, 0.0, end + z, 0.0, 0.0) for n, k, z in small]
    cover = H.tube(75.0, 73.0, H.SENSOR_MM) + math.pi / 4 * 75.0 ** 2 * H.AL_KG
    if line:
        b = H.BLOCKS[2 if kind == 'two' else 4]
        ps += [('motor block', b['kg'], 0.0, -b['long_mm'] / 2.0, R_BOX, b['long_mm']), ('back cover, sensor', cover + 0.02, 0.0, -b['long_mm'] - 6.0, 0.0, 0.0)]
        back, half, front = -b['long_mm'] - H.SENSOR_MM, R_BOX, 0.0
    else:
        b, s = H.BLOCKS[2], spur(kind, 0.0)
        way = 1.0 if kind == 'beside' else -1.0
        root = 0.0 if kind == 'beside' else -CASE_MM
        for side in (-1, 1):
            ps += [('motor box', b['kg'], side * s['centre_mm'], root + way * b['long_mm'] / 2.0, R_BOX, b['long_mm']), ('cover, sensor', cover + 0.02, side * s['centre_mm'], root + way * (b['long_mm'] + 6.0), 0.0, 0.0)]
        ps.append(('transfer case', s['case_kg'], 0.0, -CASE_MM / 2.0, 0.0, 0.0))
        back, half = (-CASE_MM if kind == 'beside' else root - b['long_mm'] - H.SENSOR_MM), s['centre_mm'] + R_BOX
        front = b['long_mm'] + H.SENSOR_MM if kind == 'beside' else 0.0
    return dict(kind=kind, parts=ps, tip=ax['tip'], back=back, half_mm=half, front=front, grip=grip, case=case, axis=ax)


def feel(a):
    """balance without the grip; the grip stands under it. arm_mm: bit's axis to the hand. down_nm: what the wrist holds with the bit down. swing: kg m2 about the hand, tipping the bit up and down; roll: about the bit's axis, what resists a jerk of the screw. beyond_mm: how far the tool reaches past the bit's end
    to the back; half_mm: how near to a wall a screw may be"""
    ps, g = a['parts'], a['grip']
    top = sum(p[1] for p in ps)
    z = sum(p[1] * p[3] for p in ps) / top
    under = R_BOX if (a['kind'] != 'beside' and z < a['case']['flange_mm'] + H.GRIP_HALF_MM) else a['case']['d_out'] / 2.0
    arm = under + g['down_mm']
    swing = sum(k * ((zz - z) ** 2 + arm ** 2 + (3 * r * r + L * L) / 12.0) for _, k, _, zz, r, L in ps) * 1e-6
    roll = sum(k * (x * x + r * r / 2.0) for _, k, x, _, r, _ in ps) * 1e-6
    return dict(kg=top + g['kg'], long_mm=a['tip'] - a['back'], wide_mm=2 * a['half_mm'], half_mm=a['half_mm'], grip_z=z, arm_mm=arm, down_nm=top * G * arm / 1000.0, swing=swing, roll=roll)


def hand_room(a):
    """'beside': room between the two boxes where the hand goes round the grip, just under the gear case; and between gear case and box at the axis, where the trigger's fork must pass; ring_mm: the same where the case swells round the dog ring"""
    c, y = a['half_mm'] - R_BOX, a['case']['d_out'] / 2.0
    return dict(hand_mm=2 * (c - math.sqrt(R_BOX ** 2 - y * y)), fork_mm=c - R_BOX - y, ring_mm=c - R_BOX - H.DOG_RING['case_d'] / 2.0)


#: what can be built from the same parts: kind, switched stages, motors, coils (24 a pair of motors), drivers
VARIANTS = {'two motors, to M5': ('two', O.STAGES, 2), 'two motors, to M8': ('two', O.STAGES_M8, 2), 'four in line, to M8': ('four', O.STAGES_M8, 4), 'four, boxes beside, to M8': ('beside', O.STAGES_M8, 4), 'four, boxes behind, to M8': ('behind', O.STAGES_M8, 4)}
ARM_MOTORS = 2
SCREWS = (('M5', 20.0), ('M6', 25.0), ('M8', 30.0))


def variants(case, small, grip, side_handle, robot_parts_kg):
    """every variant with its figures, for hand and robot. robot_parts_kg: what the robotic form has instead of grip, slides, side handle (solenoids, coupling): ASSUMED by the caller. small: as layout(); a part named 'slides' is left out for the robot.
    The M5 tool is the M8 one without the third stage and side handle. Four in line have 6 : 1 first, so their top gear must be held to half the torque; the boxes have 3 : 1 and need no such limit"""
    from robot_mounts.custom import open_driver_control as C
    out = {}
    for name, (kind, stages, motors) in VARIANTS.items():
        m5 = stages is O.STAGES
        a = layout(kind, case, small, grip, (0.0, 0.0) if m5 else side_handle)
        f = feel(a)
        gs = O.gears(stages, O.MOTORS['block %d' % motors], 2.0) if kind in ('two', 'four') else fast(kind)
        less = long = 0.0
        if m5:
            long = sum(O.LONG_M8_MM) - sum(O.LONG_MM)
            less = O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)['kg'] - gs['kg'] + H.tube(case['d_out'], case['d_in'], long) + H.dog_ring_kg(case['d_out'])
        t = {s: O.screw(gs, s, L, 0.15, 0.5, O.seat_rpm(s, motors, 45.0)) for s, L in SCREWS}
        hand = grip['kg'] + sum(k for n, k, _ in small if n == 'slides') + (0.0 if m5 else side_handle[0])
        out[name] = dict(motors=motors, coils=12 * motors, drivers=motors, kg=f['kg'] - less, robot_kg=f['kg'] - less - hand + robot_parts_kg, long_mm=f['long_mm'] - long, half_mm=f['half_mm'], swing=None if m5 else f['swing'], down_nm=None if m5 else f['down_nm'],
                         seconds={s: x['seconds'] if x['ok'] else None for s, x in t.items()}, wood={d: O.wood_s_per_turn(gs, nm) for d, nm in O.WOOD_MOST_NM.items()})
    return out


def choose(table, screw, robot_kg=None, half_mm=None, long_mm=None, motors=None, carrier=None):
    """the variants that do the job, lightest first. screw: 'M5', 'M6', 'M8' or 8, 10 (wood); robot_kg: what the robot may carry besides the screw (None: hand-held); half_mm: free room from the screw's axis to the nearest wall; long_mm: free room behind the bit; motors: how many there are;
    carrier: 'arm' (a moving robot arm takes two motors at most, Dustin 2027-01-01), 'gantry' or None (by hand).
    -> (names that fit, {name: why not})"""
    fit, no = [], {}
    for n, v in table.items():
        why = ['a robot arm takes %d motors at most, more goes on a gantry' % ARM_MOTORS] if carrier == 'arm' and v['motors'] > ARM_MOTORS else []
        if (v['seconds'] if isinstance(screw, str) else v['wood'])[screw] is None:
            why.append('not strong enough')
        if robot_kg is not None and v['robot_kg'] > robot_kg:
            why.append('weighs %.1f kg' % v['robot_kg'])
        if half_mm is not None and v['half_mm'] > half_mm:
            why.append('reaches %.0f mm to the side' % v['half_mm'])
        if long_mm is not None and v['long_mm'] > long_mm:
            why.append('is %.0f mm long' % v['long_mm'])
        if motors is not None and v['motors'] > motors:
            why.append('needs %d motors' % v['motors'])
        if why:
            no[n] = why
        else:
            fit.append(n)
    return sorted(fit, key=lambda n: table[n]['kg' if robot_kg is None else 'robot_kg']), no
