"""Open arm models for the optimiser (mfc-arms): one entry per handler arm (maker_kits kit_handlers) whose simulation model
can be loaded in MuJoCo. Models are NOT copied into the repo: each entry names the upstream repo, the path, the commit
read and the licence of the MODEL files, and `path_under` is where a scratch run finds it.

Every entry states:
  joints   the ARM joints, named explicitly (a five-joint arm must not take its gripper joint as a sixth)
  tcp      how the tool point is found (the model's own site or body, or derived from its finger geometry)
  force    the model's actuator force ranges are MODEL values, not maker ratings; where they disagree with the servo's
           stated rating it is said (the force check must use cited ratings, not these)

Not loadable yet (named gaps, not entries): BCN3D Moveo (community URDF only, ROS package paths, a placeholder 8.06 kg
odom link), Thor (URDF with DAE meshes that need conversion, every link a placeholder 1 kg inertia).

@consumers arm_reach scratch runs (mfc-arms)
"""

ARMS = {
    'parol6-ssg48': dict(
        handler='handler-parol6-ssg48', repo='https://github.com/Source-Robotics/robot_descriptions',
        path='mujoco/parol6/scene_ssg48.xml', fetched='rd', commit='(robot_descriptions main, read 2026-12-22)',
        licence='CC BY 4.0 (mujoco/parol6/LICENSE and ATTRIBUTION.md); the PAROL6-Desktop-robot-arm README puts "the '
                'robot models" under CERN-OHL-S-2.0 - we rely on the robot_descriptions LICENSE',
        joints=['base_joint', 'shoulder_joint', 'elbow_joint', 'wrist_1_joint', 'wrist_2_joint', 'wrist_3_joint'],
        tcp=dict(site='tcp'), floor='floor',
        stated=dict(reach_mm=408, payload_g=(500, 1000), basis='PAROL6-Desktop-robot-arm README'),
        force_note='model actuator forceranges (e.g. shoulder 20.576 N m) come from the model'),
    'so-101': dict(
        handler='handler-so-101', repo='https://github.com/google-deepmind/mujoco_menagerie',
        path='robotstudio_so101/so101.xml', fetched='menagerie', commit='0b8773a (2026-12-22)',
        licence='Apache-2.0 (Menagerie robotstudio_so101/LICENSE)',
        joints=['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll'],
        tcp=dict(site='gripperframe'), floor=None,
        stated=dict(reach_mm=None, payload_g=None, basis='none in the repo'),
        force_note='Menagerie default forcerange 2.94 N m for every joint (chosen by Menagerie over 3.35)'),
    'so-arm-102': dict(
        handler='handler-so-arm-102', repo='https://github.com/roboninecom/SO-ARM-102',
        path='simulation/mjcf/so_arm_102.xml', fetched='so102', commit='1e17154 (2026-12-22)',
        licence='CC BY 4.0 (LICENSING.md: "All files under `simulation/` are licensed under CC-BY-4.0.")',
        joints=['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll'],
        tcp=dict(site='gripper_tip'), floor=None,
        stated=dict(reach_mm=483, payload_g=300, basis='README: "Horizontal reach: 483 mm", "Rated payload: 300 g"'),
        force_note='model forceranges 1.961-4.903 N m by joint'),
    'koch-v1-1': dict(
        handler='handler-koch-v1-1', repo='https://github.com/google-deepmind/mujoco_menagerie',
        path='low_cost_robot_arm/low_cost_robot_arm.xml', fetched='menagerie', commit='0b8773a (2026-12-22)',
        licence='Apache-2.0 (Menagerie low_cost_robot_arm/LICENSE)',
        joints=['base_rotation', 'pitch', 'elbow', 'wrist_pitch', 'wrist_roll'],
        tcp=dict(from_geoms_of=['gripper_static_finger', 'gripper_moving_finger'], frame='gripper_static_finger'),
        floor=None, stated=dict(reach_mm=None, payload_g=None, basis='none in the repo'),
        force_note='model forcerange 87 N m on the first three joints is far above the XL430/XL330 servos: NOT a '
                   'rating; the README calls the joint limits "approximate"'),
    'openmanipulator-x': dict(
        handler='handler-openmanipulator-x', repo='https://github.com/ROBOTIS-GIT/robotis_mujoco_menagerie',
        path='robotis_open_manipulator_x/open_manipulator_x.xml', fetched='robotis', commit='d8344c0 (2026-02-02)',
        licence='Apache-2.0 (per-folder LICENSE; copyright line not filled in)',
        joints=['Joint1', 'Joint2', 'Joint3', 'Joint4'],
        tcp=dict(from_geoms_of=['gripper_left', 'gripper_right'], frame='link5'), floor=None,
        stated=dict(reach_mm=380, payload_g=500, basis='ROBOTIS e-manual specification: reach "380 (14.9)", payload "500"'),
        force_note='model XM430 forcerange 4.1 N m'),
    'openarm-right': dict(
        handler='handler-openarm', repo='https://github.com/enactic/openarm_mujoco',
        path='v1/openarm_bimanual.xml', fetched='openarm', commit='e7deade (2026-12-08)',
        licence='Apache-2.0 ("Licensed under the Apache License 2.0", Copyright 2025 Enactic)',
        joints=['openarm_right_joint%d' % i for i in range(1, 8)],
        tcp=dict(body='openarm_right_hand_tcp', offset=(0.0, 0.0, 0.0)), floor=None,
        stated=dict(reach_mm=None, payload_g=4100, basis='docs.openarm.dev v2.0: nominal payload "4.1 kg, held for 1 '
                                                          'minute in the worst posture" (the model here is v1)'),
        force_note='model effort forcerange 40 N m; the bimanual model also holds the left arm (not moved here); the '
                   'right arm\'s base is not the world origin, so station coordinates are in the model\'s world frame'),
    # the same maker's v2 arm on its pedestal (2026-12-29, for the sample sets compared with the URDF skeleton)
    'openarm-right-v2': dict(
        handler='handler-openarm', repo='https://github.com/enactic/openarm_mujoco',
        path='v2/pedestal/pedestal.xml', fetched='openarm_mujoco', commit='e7deade (2026-12-08)',
        licence='Apache-2.0 ("Licensed under the Apache License 2.0", Copyright 2025 Enactic)',
        joints=['openarm_right_joint%d' % i for i in range(1, 8)],
        # the model's own site right_ee_control_point sits ON the last joint's axis (the wrist), not where a load is held
        tcp=dict(from_geoms_of=['openarm_right_ee_inner_finger', 'openarm_right_ee_outer_finger'],
                 frame='openarm_right_ee_base_link'), floor='floor',
        stated=dict(reach_mm=None, payload_g=4100, basis='docs.openarm.dev v2.0: nominal payload "4.1 kg, held for 1 '
                                                          'minute in the worst posture"'),
        force_note='model joint actuatorfrcrange 40 / 40 / 27 / 27 / 7 / 7 / 7 N m; the pedestal model also holds the '
                   'left arm (not moved here); the arm\'s first axis is horizontal in the model\'s world'),
}

#: the other arm of the same v2 pedestal
ARMS['openarm-left-v2'] = dict(ARMS['openarm-right-v2'], joints=['openarm_left_joint%d' % i for i in range(1, 8)],
                               tcp=dict(from_geoms_of=['openarm_left_ee_inner_finger', 'openarm_left_ee_outer_finger'], frame='openarm_left_ee_base_link'))

GAPS = {
    'bcn3d-moveo': 'community URDF only (jesseweisberg/moveo_ros, MIT): ROS package:// paths, placeholder 8.06 kg odom '
                   'link, base_link without inertial - needs a cleaned MJCF before use',
    'thor': 'URDF/xacro (AngelLM/Thor-ROS, CC-BY-SA-4.0) with DAE meshes (need STL/OBJ conversion) and placeholder 1 kg '
            'inertia on every link - reach only after conversion; dynamics not usable as shipped',
}


def load(key, root, path=None, spare_boxes=0):
    """An arm_reach.Arm for ARMS[key], the model read from <root>/<fetched>/<path>. path: another file of the same
    repository to read in place of the registry's (the same arm with other actuators, say); the caller states which."""
    import os
    from materialsScience.arm_reach import Arm
    a = ARMS[key]
    p = os.path.join(root, a['fetched'], path or a['path'])
    t = a['tcp']
    kw = dict(joints=a['joints'], spare_boxes=spare_boxes)
    if 'site' in t:
        kw['tcp'] = t['site']
    elif 'body' in t:
        kw.update(tcp_body=t['body'], tcp_offset_m=t['offset'])
    else:
        kw.update(tcp_from_geoms_of=t['from_geoms_of'], tcp_frame=t['frame'])
    if a['floor']:
        kw['floor_geom'] = a['floor']
    else:
        kw['add_floor'] = True
    return Arm(p, **kw)


KGCM = 0.0980665   # N m per kgf cm (standard gravity, exact by definition)

# Joint torque ratings from the makers' own statements, NOT the models' force ranges. One per arm joint, in the
# registry's joint order. kind says what the number is:
#   continuous  the maker's rated (continuous) torque
#   stall       a momentary maximum only; the continuous rating is not stated, so passing it does not prove the joint
#   upper-bound motor holding torque x the stated ratio, gear efficiency unknown (so the real figure is lower)
#   stated      a torque the source gives without saying which kind
RATINGS = {
    'parol6-ssg48': dict(
        kind='upper-bound', Nm=[0.65 * 6.4, 0.65 * 20, 0.45 * 18.095, 0.45 * 4, 0.45 * 4, 0.16 * 10],
        basis='PAROL-docs docs/03-technical-data/drives-and-ratios.md: J1 65 N cm motor 6.4:1, J2 65 N cm 20:1, '
              'J3 45 N cm 18.095:1, J4 and J5 45 N cm 4:1, J6 16 N cm 10:1 (holding torques of the BOM steppers); '
              'gearbox and belt efficiency and the gearboxes\' own torque limits are not stated'),
    'so-101': dict(
        kind='stall', Nm=[16.5 * KGCM] * 5,
        basis='SO-ARM100 README: follower STS3215 7.4 V, "stall torque of 16.5kg.cm at 6V (and likely slightly less '
              'for a 5V power supply)"; the 12 V version is 30 kg cm'),
    'so-arm-102': dict(
        kind='stated', Nm=[30 * KGCM, 50 * KGCM, 50 * KGCM, 30 * KGCM, 30 * KGCM],
        basis='SO-ARM-102 docs/bom.md: joints 1 and 4 STS3235 "30 kg cm", joints 2 and 3 STS3250 "50 kg cm", '
              'joint 5 STS3215 12V30KG; the kind (stall or rated) is not stated'),
    'koch-v1-1': dict(
        kind='stall', Nm=[1.4, 1.4, 0.52, 0.52, 0.52],
        basis='low_cost_robot README: XL430 "used for the first two joints", XL330-M288 for the rest; ROBOTIS '
              'e-manual: XL430-W250 stall 1.4 N m at 11.1 V, XL330-M288 0.52 N m at 5.0 V; ROBOTIS: "Stall torque is '
              'the maximum momentary torque output"'),
    'openmanipulator-x': dict(
        kind='stall', Nm=[4.1] * 4,
        basis='ROBOTIS OpenMANIPULATOR-X specification: actuator XM430-W350-T, input 12 V; XM430-W350 e-manual: '
              'stall 4.1 N m at 12.0 V (momentary)'),
    'openarm-right': dict(
        kind='continuous', Nm=[20, 20, 9, 9, 3, 3, 3], peak_Nm=[40, 40, 27, 27, 7, 7, 7],
        basis='joint classes in the model (right_arm.xml: joints 1-2 motor_DM8009, 3-4 motor_DM4340, 5-7 '
              'motor_DM4310); docs.openarm.dev/1.0/hardware/specifications/motor: rated 20 / 9 / 3 N m, peak '
              '40 / 27 / 7 N m'),
    'openarm-right-v2': dict(
        kind='stated', Nm=[40, 40, 27, 27, 7, 7, 7],
        basis='the v2 model\'s own joint actuatorfrcrange (read from the compiled model: 40 / 40 / 27 / 27 / 7 / 7 / 7 '
              'N m); these equal the v1 motors\' PEAK figures, so they are probably peaks, but the v2 motor '
              'specification was not read: the kind is not stated'),
}


def joint_check(key, hold_Nm):
    """Holding torques (registry joint order) against the cited ratings -> per joint utilisation |tau| / rating,
    the worst joint, and what a pass means for that kind of rating."""
    r = RATINGS[key]
    u = [abs(t) / n for t, n in zip(hold_Nm, r['Nm'])]
    w = max(range(len(u)), key=lambda i: u[i])
    out = dict(kind=r['kind'], utilisation=[round(x, 4) for x in u], worst_joint=ARMS[key]['joints'][w],
               worst=round(u[w], 4), within=u[w] <= 1.0)
    if 'peak_Nm' in r:
        out['peak_utilisation'] = round(max(abs(t) / n for t, n in zip(hold_Nm, r['peak_Nm'])), 4)
    return out
