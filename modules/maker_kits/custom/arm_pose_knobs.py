"""
@module maker_kits.custom.arm_pose_knobs

The shape of our four-joint arm for arm_poses and how finely it is sampled: the seed of the row KitStorageKnobs 'poses:arm-openarm-a-rods'. Data only, no numpy, so that seeding needs none.
"""
#: basis beside each value: BASIS
KNOBS = dict(tip_mm=212.0, step_deg=2.0, wrist_step_deg=3.0, near_mm=6.0, tilt_deg=15.0, hook_side_deg=20.0, jump_rad=0.6, air_mm=5.0, upper_r_mm=45.0, fore_r_mm=45.0, hand_r_mm=30.0, hand_from_mm=55.0, drive_r_mm=58.5,
             drive2_mm=[30.0, 220.0], drive4_mm=[30.0, 155.0], column_half_mm=100.0, grip_below_rim_mm=10.0, lift_out_mm=100.0, lift_step_mm=60.0, wall_mm=6.0, pull_steps=5, handle_out_mm=25.0, grip_s=12.0, pull_s=6.0, fold_s=3.0)
BASIS = dict(tip_mm='from the wrist axis to the end of our narrow tray tips, measured in the maker\'s CAD (2026-12-31)', step_deg='chosen: how finely joints are sampled', wrist_step_deg='chosen', near_mm='chosen: a sampled pose this near counts as there; so every edge of reach is known to about this',
             tilt_deg='CHOSEN: a tray of loose parts may lean this much', hook_side_deg='CHOSEN: how far the hand may lean sideways while it hooks a drawer', jump_rad='chosen: no joint turns further between two neighbouring points of a way',
             air_mm='chosen: least air to anything', upper_r_mm='half of our 87 mm upper arm box', fore_r_mm='ESTIMATE: as the upper arm', hand_from_mm='the hand begins 25 above the end of our tray tips (jgn-tray-tips, pocket_deep_mm) and is taken as balls of hand_r_mm', hand_r_mm='ESTIMATE from the pinch gripper: 18 mm pivots and its links', drive_r_mm='half of 117 mm: rows MechArmJointDrive',
             drive2_mm='from, to along joint 2: row majd-openarm-a-rods-joint2', drive4_mm='from, to along joint 4: row majd-openarm-a-rods-joint4', column_half_mm='half of the 200 mm column of mas-gantry-arm-hung (mech_axis_specs); joint 1\'s plate is 130', grip_below_rim_mm='chosen: how far the tips go below a drawer\'s rim',
             lift_out_mm='a tray lifted this high is clear of its drawer (the highest is 100)', lift_step_mm='chosen: how finely a lift is followed', wall_mm='the drawer walls of KitSheetMaterial plywood', pull_steps='chosen', handle_out_mm='ASSUMED: a grip standing this far out of the front, at its top edge; no front has one drawn yet',
             grip_s='ESTIMATE, one thing from drawer to tray: two long moves of 3 s and four short ones of 0.35 rad, 1.3 s each, by joint_speed_rad_s 1.3 reached in 1.5 s (row MechArmTask mat-assembly-move, itself provisional), and the jaws twice at 0.5 s (chosen)', pull_s='ESTIMATE, opening or closing a drawer: one long move of 3 s and a slow pull of as long', fold_s='ESTIMATE: one long move of 3 s before the gantry runs')
