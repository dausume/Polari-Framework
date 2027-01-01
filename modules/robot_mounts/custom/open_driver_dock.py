"""
@module robot_mounts.custom.open_driver_dock

OUR SCREWDRIVER WHERE MUCH FORCE IS NEEDED, WITHOUT AN ARM (Dustin 2027-01-01): the two-motor tool stands upright, bit down, under the (turning) plate at the top of the work space and only goes up and down; a jig, bolted to the bottom, aligns the work and holds the tool against turning.

  THE DOCK: two upright round posts on the jig, one each side of the screw. The tool has a cross-piece with two bushings that slide down the posts as the screw goes in. Posts are pointed, bushings open wide: that is how a tool a few mm off finds its place (catches).
  THE TORQUE RUNS IN A SMALL LOOP: bit - screw - work - jig - posts - cross-piece - tool. Nothing of it reaches plate, gantry or bench, as long as (1) the work is held in the jig and (2) the tool hangs in the lift with some free turn and side play (play). Without (2) the stiffer way takes it, and that may be the gantry.
  THE LIFT: a screw and our own motor. It carries the tool and may press on it; the tool follows the screw by itself, with its weight and a spring.

  posts(...)   force, bending, give of a post; how high it must stand     play(...)   how freely the tool must hang      catches(...)   how far off it may come down
  lift(...)    torque at the lift's screw, speed, whether it stays up without power       stack(...)   height needed over the work, travel       cycle(...)   seconds a screw
NOT here: how well plate and gantry find the place (the caller states it), bending of plate and bars, the bit finding its recess beyond one slow turn, screws that are not upright (the work must be turned: shelving turning_cradle), putting the screw in place, cables, a sensor for "in the dock".
mm, N, N m, kg, MPa; pure; no defaults.
"""
import math

G, STEEL_E = 9.80665, 210000.0


def posts(peak_nm, apart_mm, post_d, bush_above_work_mm):
    """two posts, apart_mm between their middles; the bushings push on them bush_above_work_mm over the jig's top when the screw gets tight"""
    f = peak_nm * 1000.0 / apart_mm
    w, i = math.pi * post_d ** 3 / 32.0, math.pi * post_d ** 4 / 64.0
    give = f * bush_above_work_mm ** 3 / (3 * STEEL_E * i)
    return dict(side_n=f, mpa=f * bush_above_work_mm / w, give_mm=give, give_deg=math.degrees(give / (apart_mm / 2.0)), foot_nm=f * bush_above_work_mm / 1000.0)


def post_high(screw_mm, bush_above_tip_mm, point_mm, sure_mm):
    """the bushings must be on the posts before the bit meets the screw's head, which stands screw_mm over the work; point_mm: the post's pointed end, which does not guide yet"""
    return screw_mm + bush_above_tip_mm + point_mm + sure_mm


def catches(post_d, point_d, bush_open_mm):
    """sideways error at a post that still slides in: from the post's blunt point (point_d across) and how much wider than its bore a bushing opens, a side"""
    return (post_d - point_d) / 2.0 + bush_open_mm


def play(off_mm, off_deg, apart_mm, post, bush_loose_mm):
    """what the hanging must give so that the posts alone guide: side_mm and turn_deg, each way. off_mm, off_deg: how far off the plate may bring the tool"""
    return dict(side_mm=off_mm + bush_loose_mm, turn_deg=off_deg + post['give_deg'] + math.degrees(bush_loose_mm / (apart_mm / 2.0)), at_post_mm=off_mm + math.radians(off_deg) * apart_mm / 2.0)


def lift(kg, press_n, d2, lead, flank_deg, friction, friction_low, ratio, gear_eff, motor_nm, motor_rpm):
    """trapezoidal screw, d2 its middle diameter. Up: the weight; pressing: press_n beyond the weight. friction_low: the least the thread may have, for which 'stays' is judged. motor_nm: sure at a standstill"""
    phi = math.atan(lead / (math.pi * d2))
    rho = lambda m: math.atan(m / math.cos(math.radians(flank_deg)))
    most = max(kg * G, press_n)
    nm = most * d2 / 2000.0 * math.tan(phi + rho(friction))
    return dict(load_n=most, screw_nm=nm, motor_nm=nm / ratio / gear_eff, spare=motor_nm * ratio * gear_eff / nm, mm_s=motor_rpm / ratio / 60.0 * lead, stays=rho(friction_low) > phi, stays_from=math.tan(phi) * math.cos(math.radians(flank_deg)))


def stack(post_mm, over_mm, tool_mm, bit_mm, hang_mm):
    """travel: the bit's end from over_mm above the posts, where the plate may move sideways, down to the work. high_mm: from the work's top to the plate's underside"""
    return dict(travel_mm=post_mm + over_mm, high_mm=post_mm + over_mm + bit_mm + tool_mm + hang_mm)


def cycle(travel_mm, mm_s, drive_s, find_s, move_s):
    return dict(seconds=2 * travel_mm / mm_s + find_s + drive_s + move_s, driving=drive_s / (2 * travel_mm / mm_s + find_s + drive_s + move_s))
