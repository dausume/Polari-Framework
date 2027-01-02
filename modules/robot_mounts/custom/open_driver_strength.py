"""
@module robot_mounts.custom.open_driver_strength

DO THE PARTS ROUND OUR SCREWDRIVER HOLD ITS HIGHEST TORQUE? Hand formulas for what open_driver_hand only laid out: the grip's screws in the rims of the motor block's caps, the side handle and its clamp, the spindle, the bit.
Each answer has `margin`: what the part bears over what it gets. What a material bears and friction come from the caller: nothing is measured.

  rim_screws(...)   pulled by the grip when it holds the torque       handle(...)   a tube held at its end, and the clamp round the case by friction
  spindle(...)      torsion with the sideways push of the hand          hexagon(...)  the bit's own hexagon in torsion and bending
A HAND IS NO COUPLE: one hand pushing at the end of a handle pushes the whole tool sideways as well, and the bit has to bear that (side_n).
Not here: shock, fatigue, the hexagon's hole in the spindle, bearings. mm, N, N m, MPa; pure.
"""
import math

#: stress area of a thread, mm2 (ISO 898-1)
AREA = {'M3': 5.03, 'M4': 8.78, 'M5': 14.2, 'M6': 20.1}


def rim_screws(pull_n, thread, engaged_mm, yield_mpa, tight_share, soft_shear_mpa, load_share):
    """pull_n: what the torque pulls at one screw; it is tightened to tight_share of its yield; load_share: how much of pull_n the screw itself feels on top of that.
    opens: preload over pull (the joint stays closed above 1); thread: what the softer part's thread bears, 0.62 of the cylinder round it"""
    d = float(thread[1:])
    pre = tight_share * yield_mpa * AREA[thread]
    bears = 0.62 * math.pi * d * engaged_mm * soft_shear_mpa
    out = dict(preload_n=pre, opens=pre / pull_n, thread=bears / (pre + load_share * pull_n), screw=yield_mpa * AREA[thread] / (pre + load_share * pull_n))
    return dict(out, margin=min(out['opens'], out['thread'], out['screw']))


def handle(nm, out_mm, case_r, tube_d, tube_in, bears_mpa, e_mpa, clamp_r, clamp_screws, thread, yield_mpa, tight_share, friction):
    """the hand pushes out_mm from the bit's axis; the tube is held at the case (case_r). The clamp: two halves pressed on the case by its screws; counted as two lines of contact"""
    f, arm = nm * 1000.0 / out_mm, out_mm - case_r
    i = math.pi / 64.0 * (tube_d ** 4 - tube_in ** 4)
    mpa = f * arm * tube_d / 2.0 / i
    holds = 2.0 * friction * clamp_screws * tight_share * yield_mpa * AREA[thread] * clamp_r / 1000.0
    return dict(side_n=f, mpa=mpa, give_mm=f * arm ** 3 / (3.0 * e_mpa * i), clamp_nm=holds, tube=bears_mpa / mpa, clamp=holds / nm, margin=min(bears_mpa / mpa, holds / nm))


def spindle(nm, side_n, lever_mm, d, d_in, yield_mpa):
    """round shaft, d_in its bore; the sideways push bends it with lever_mm"""
    w = math.pi / 32.0 * (d ** 4 - d_in ** 4) / d
    bend, twist = side_n * lever_mm / w, nm * 1000.0 / (2.0 * w)
    v = math.sqrt(bend ** 2 + 3.0 * twist ** 2)
    return dict(mpa=v, margin=yield_mpa / v)


def hexagon(nm, side_n, out_mm, flats, yield_mpa):
    """a plain hexagon bar: torsion 0.188 s^3, bending 0.12 s^3; out_mm of it stand free"""
    twist, bend = nm * 1000.0 / (0.188 * flats ** 3), side_n * out_mm / (0.12 * flats ** 3)
    v = math.sqrt(bend ** 2 + 3.0 * twist ** 2)
    return dict(twist_mpa=twist, bend_mpa=bend, mpa=v, margin=yield_mpa / v)
