"""
@module robot_grippers.custom.example_parts

Two real parts lists to try grippers on, sizes rounded to whole mm, in the form gripper_fingers.hold takes. mm, g.
"""
import math


def box(name, a, b, c, g, flat=None, free=0.0):
    return dict(name=name, size_mm=(a, b, c), g=g, shape='box', steel=False, flat_mm=flat, free_below_mm=free)


def rod(name, d, long, steel=True, hole=None, g=None):
    v = math.pi / 4 * (d * d - (hole or 0.0) ** 2) * long
    return dict(name=name, size_mm=(long, d, d), d_mm=d, g=g or v * 7.85e-3, shape='ring' if hole else 'round', steel=steel, hole_mm=hole, flat_mm=None, free_below_mm=0.0)


#: our plan A arm (~/work/openarm-plan-a/parts_list.json, 5052, rounded). Smooth patches are read off the sizes by eye: a third of plain plates
ARM = [box('base_plate', 130, 130, 10, 290, (25, 100)), box('forearm_bridge', 44, 39, 20, 64), box('forearm_left_cheek', 96, 44, 10, 92), box('forearm_plate', 236, 143, 12, 302, (45, 60)), box('forearm_root', 84, 44, 38, 187), box('joint_6_crank', 85, 38, 8, 37),
       box('shoulder_foot', 80, 46, 25, 134), box('shoulder_ring', 120, 120, 15, 189), box('upper_arm_back', 210, 81, 8, 227, (40, 60)), box('upper_arm_block', 55, 55, 20, 102), box('upper_arm_cover', 210, 81, 13, 111, (40, 60)), box('upper_arm_holder', 172, 120, 8, 149),
       box('upper_arm_left', 210, 90, 4, 124, (60, 60)), box('upper_arm_right', 275, 90, 3, 115, (60, 60)), box('wrist_block', 38, 37, 37, 95), box('wrist_crank', 87, 28, 8, 27), rod('steel shaft 16x91', 16, 91, hole=8.0), rod('journal 18x48', 18, 48),
       rod('bush 20x10', 20, 10, hole=16.0), rod('bush 24x20', 24, 20, hole=18.0), rod('pin 6x16', 6, 16), rod('pin 5x36', 5, 36), rod('M5x25', 8.5, 25, g=5.0), rod('M4x12', 7, 12, g=2.0), rod('M3x16', 5.5, 16, g=1.2)]
#: the printed shelf of six drawers (~/work/printed-unit-parts/framed_six_drawer/report.json), PLA taken as 1.24
SHELF = [box('back', 114, 97, 5, 68, (60, 60)), box('drawer', 101, 97, 48, 130, free=3.0), box('front', 112, 50, 46, 76), box('front sole', 116, 116, 15, 196), box('middle', 114, 106, 28, 340), box('rear sole', 116, 22, 15, 36), box('side', 114, 106, 14, 170), box('top', 116, 116, 12, 195, (60, 60))]
