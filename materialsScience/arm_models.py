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
}

GAPS = {
    'bcn3d-moveo': 'community URDF only (jesseweisberg/moveo_ros, MIT): ROS package:// paths, placeholder 8.06 kg odom '
                   'link, base_link without inertial - needs a cleaned MJCF before use',
    'thor': 'URDF/xacro (AngelLM/Thor-ROS, CC-BY-SA-4.0) with DAE meshes (need STL/OBJ conversion) and placeholder 1 kg '
            'inertia on every link - reach only after conversion; dynamics not usable as shipped',
}


def load(key, root):
    """An arm_reach.Arm for ARMS[key], the model read from <root>/<fetched>/<path>."""
    import os
    from materialsScience.arm_reach import Arm
    a = ARMS[key]
    p = os.path.join(root, a['fetched'], a['path'])
    t = a['tcp']
    kw = dict(joints=a['joints'])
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
