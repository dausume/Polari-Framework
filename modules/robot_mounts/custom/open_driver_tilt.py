"""
@module robot_mounts.custom.open_driver_tilt

OUR SCREWDRIVER ON THE GANTRY, TILTING FROM DOWN TO LEVEL, so that the work need not be laid on its side for every level screw (Bill the Bootstrap Mill: ao_screw_sides).

  THE YOKE: a post hangs from the gantry's lift and turns about itself; at its lower end a fork holds the tool on two stub shafts at its BALANCE POINT, which lies at the motor block's front cap. The fork is long enough for the motor block to stand up in it when the tool points down. Level, everything that holds the tool stands over it: what the post needs is a free way UP from behind the screw.
  TILTING takes little torque, for the weight is balanced: our own motor through the small gearbox, then a PIN falls into one of two holes (down, level) and takes all that comes: the motor holds nothing.
  THE TORQUE: down, two posts on a jig take it (open_driver_dock). LEVEL THERE ARE NONE: the screw's torque goes up the post into the gantry. So the screw's size level is limited by what the gantry bears.

  balance(...)   the tool with its nose ring and coupling: weight, where it balances, how far behind the bit's holder
  tilt(...)      torque to tilt with a bit or head on, what our motor is sure of
  pin(...)       shear and side force of the pin at the press and at a knock
  post(...)      bending and twist of the post, and how far the bit's tip gives, by press and torque
  envelope(...)  what ao_screw_sides.hung takes: tool, fork, post
NOT here: the turning of the post and its lock, the gantry's own give, cables over two joints, the wires' drag, strength of stub shafts in the cap. Nothing built. mm, N, N m, kg, MPa; pure.
"""
import math

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_hand as H

G, AL_E, AL_G = 9.80665, 70000.0, 26000.0
#: fork: cheek thick, free beside the tool, deep along the tool, free behind the motor block standing in it; post: square tube, wall; pin: across, from the tilt axis
YOKE = dict(cheek_mm=8.0, free_mm=2.0, deep_mm=40.0, behind_mm=16.0, post_mm=60.0, post_wall=3.0, pin_d=6.0, pin_r=30.0, low_mm=25.0)
#: solenoid frames of three rings, nose ring, spindle with bearings: the last two weights ASSUMED but for the ring (offset_head_cad)
PARTS = dict(coupling=0.027, spindle=0.10, nose=0.148, shifting=0.25, sensor=0.02)


def balance(second_stage_mm=16.1, spindle_mm=40.0):
    """the three-stage tool of two motors, no grip; the clutch is the magnetic one before the gears. second_stage_mm: from the cap's face, 9.0 before the clutch came in, 7.1 more with it (econ's drawing)"""
    ax = H.axis(second_stage_mm, 0.0, spindle_mm, 3.0, 0.3, O.LONG_M8_MM)
    g = O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)
    p = PARTS
    ps = [('coupling', p['coupling'], 5.0), ('spindle, bearings, bit holder', p['spindle'], ax['gears_end'] + spindle_mm / 2.0), ('nose ring', p['nose'], ax['tip'] - 4.0), ('solenoids, shifting', p['shifting'], 45.0), ('rotor sensor', p['sensor'], -H.BLOCKS[2]['long_mm'] - 6.0)]
    t = H.tool(2, ax, g['kg'], dict(d_out=58.0, d_in=50.0, flange_mm=5.0), dict(wall_mm=1.0), ps, dict(kg=0.0, down_mm=0.0), None)
    return dict(kg=t['kg'], front_mm=ax['tip'] - t['balance_z'], back_mm=t['balance_z'] - t['back'], long_mm=t['long_mm'], nose_mm=ax['tip'], at_cap_mm=t['balance_z'])


def tilt(extra_kg, extra_front_mm, b=None, ratio=96.0, eff=0.96, motor_nm=O.MOTORS['0.7']['hold_nm'], drag_nm=0.2):
    """extra: what is put on the front, its middle so far before the holder. drag_nm: wires and stub shafts, ASSUMED"""
    b = b or balance()
    need = extra_kg * G * (b['front_mm'] + extra_front_mm) / 1000.0 + drag_nm
    has = motor_nm * ratio * eff
    return dict(need_nm=need, has_nm=has, spare=has / need, quarter_s=ratio / 4.0 / 3000.0 * 60.0)


def pin(off_axis_n, arm_mm, y=None):
    """off_axis_n: a force at the bit across the tool, arm_mm from the tilt axis; along the tool the press goes through the axis and turns nothing"""
    y = dict(YOKE, **(y or {}))
    f = off_axis_n * arm_mm / y['pin_r']
    return dict(side_n=f, mpa=f / (math.pi * y['pin_d'] ** 2 / 4.0))


def post(long_mm, press_n, torque_nm, front_mm, y=None):
    """level: press along the tool and torque about it, both bend the post; long_mm: from the gantry's lift to the tool's axis. tip_mm: give at the bit along and across"""
    y = dict(YOKE, **(y or {}))
    a, i = y['post_mm'], y['post_mm'] - 2.0 * y['post_wall']
    inertia = (a ** 4 - i ** 4) / 12.0
    m = torque_nm * 1000.0
    along = press_n * long_mm ** 3 / (3.0 * AL_E * inertia)
    across = m * long_mm ** 2 / (2.0 * AL_E * inertia)
    return dict(mpa=math.hypot(press_n * long_mm, m) * a / 2.0 / inertia, along_mm=along, across_mm=across, turned_deg=math.degrees(m * long_mm / (AL_E * inertia)), top_nm=math.hypot(press_n * long_mm / 1000.0, torque_nm))


def envelope(b=None, y=None):
    """tool: [(radius, from, to)] from the holder's front; fork: (behind the holder from, to, half width, down below the axis); post: (behind, half width, begins above the axis)"""
    b, y = b or balance(), dict(YOKE, **(y or {}))
    half = H.CAP['d_mm'] / 2.0 + y['free_mm'] + y['cheek_mm']
    cap = b['front_mm'] + b['at_cap_mm']
    return dict(tool=((34.0, 0.0, cap), (H.CAP['d_mm'] / 2.0, cap, b['long_mm'])), fork=(b['front_mm'] - y['deep_mm'] / 2.0, b['front_mm'] + y['deep_mm'] / 2.0, half, y['low_mm'], b['back_mm'] + y['behind_mm']), post=(b['front_mm'], y['post_mm'] / 2.0))
