"""
@module mech_pulleys.mech_pulleys_arms_seed

The suite of open arms (Dustin 2026-12-30: "a suite of 'fully open source arms' that we can test composing with orchestrators"):
  ARMS          skeletons read from the makers' own model files (joints, link masses, tool point), with licence and commit
  PLAN_DRIVES   the joint drives of three whole-arm plans of our own motors for OpenArm (answers of mech-arm-drive-plan,
                SIMULATED, kept as rows because one plan takes minutes to half an hour to find again)

Data only: the rows are put together in mech_pulleys_seed.
"""

ARMS = [{'name': 'mecharm-openmanipulator-x',
  'display_name': 'OpenMANIPULATOR-X (ROBOTIS), four joints',
  'description': 'A small table-top arm: one turn at the base, three joints in one plane.',
  'joints': [{'name': 'joint1',
              'parent': 'link1',
              'child': 'link2',
              'origin_m': [0.012, 0.0, 0.0],
              'rpy_rad': [0.0, 0.0, 0.0],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -3.141593,
              'upper_rad': 3.141593,
              'effort_nm': None,
              'velocity_rad_s': None},
             {'name': 'joint2',
              'parent': 'link2',
              'child': 'link3',
              'origin_m': [0.0, 0.0, 0.0595],
              'rpy_rad': [0.0, 0.0, 0.0],
              'axis': [0.0, 1.0, 0.0],
              'lower_rad': -1.5,
              'upper_rad': 1.5,
              'effort_nm': None,
              'velocity_rad_s': None},
             {'name': 'joint3',
              'parent': 'link3',
              'child': 'link4',
              'origin_m': [0.024, 0.0, 0.128],
              'rpy_rad': [0.0, 0.0, 0.0],
              'axis': [0.0, 1.0, 0.0],
              'lower_rad': -1.5,
              'upper_rad': 1.4,
              'effort_nm': None,
              'velocity_rad_s': None},
             {'name': 'joint4',
              'parent': 'link4',
              'child': 'link5',
              'origin_m': [0.124, 0.0, 0.0],
              'rpy_rad': [0.0, 0.0, 0.0],
              'axis': [0.0, 1.0, 0.0],
              'lower_rad': -1.7,
              'upper_rad': 1.97,
              'effort_nm': None,
              'velocity_rad_s': None}],
  'links': [{'name': 'link1', 'mass_kg': 0.07911996, 'com_m': [0.000308762, 0.0, -0.000121765]},
            {'name': 'link2', 'mass_kg': 0.09840684, 'com_m': [-0.000301849, 0.000540437, 0.04743346]},
            {'name': 'link3', 'mass_kg': 0.1385092, 'com_m': [0.01030839, 0.000377434, 0.101702]},
            {'name': 'link4', 'mass_kg': 0.1327456, 'com_m': [0.09090959, 0.000389298, 0.000224133]},
            {'name': 'link5', 'mass_kg': 0.1452757, 'com_m': [0.04472292, 3.63e-07, 0.0087915]}],
  'tip': {'link': 'link5', 'at_m': [0.126, 0.0, 0.0], 'basis': "the model file's own tool point"},
  'gravity': {'direction': [0.0, 0.0, -1.0],
              'g_m_s2': 9.80665,
              'basis': 'the base stands on a table: down is -z of the base link'},
  'payload': {'kg': None, 'basis': 'not stated in the model file'},
  'source': {'repo': 'https://github.com/ROBOTIS-GIT/open_manipulator',
             'commit': '1938884',
             'commit_date': '2026-12-01',
             'read': '2026-12-30',
             'licence': 'Apache-2.0',
             'files': 'open_manipulator_description/urdf/open_manipulator_x/open_manipulator_x.urdf'},
  'notes': 'The model file gives every joint an effort of 1000 and a speed of 4.8: placeholders, so no torque or '
           'speed is taken from it. Gripper fingers counted in the last link.',
  'armature': {'joint1': None, 'joint2': None, 'joint3': None, 'joint4': None}},
 {'name': 'mecharm-so-101',
  'display_name': 'SO-101 (TheRobotStudio), five joints',
  'description': 'A small printed arm: base turn, shoulder, elbow, wrist bend, wrist turn.',
  'joints': [{'name': 'shoulder_pan',
              'parent': 'base_link',
              'child': 'shoulder_link',
              'origin_m': [0.0388353, -9e-09, 0.0624],
              'rpy_rad': [3.14159, 0.0, -3.14159],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -1.91986,
              'upper_rad': 1.91986,
              'effort_nm': None,
              'velocity_rad_s': None},
             {'name': 'shoulder_lift',
              'parent': 'shoulder_link',
              'child': 'upper_arm_link',
              'origin_m': [-0.0303992, -0.0182778, -0.0542],
              'rpy_rad': [-1.5708, -1.570793, 0.0],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -1.74533,
              'upper_rad': 1.74533,
              'effort_nm': None,
              'velocity_rad_s': None},
             {'name': 'elbow_flex',
              'parent': 'upper_arm_link',
              'child': 'lower_arm_link',
              'origin_m': [-0.11257, -0.028, 0.0],
              'rpy_rad': [0.0, 0.0, 1.5708],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -1.69,
              'upper_rad': 1.69,
              'effort_nm': None,
              'velocity_rad_s': None},
             {'name': 'wrist_flex',
              'parent': 'lower_arm_link',
              'child': 'wrist_link',
              'origin_m': [-0.1349, 0.0052, 0.0],
              'rpy_rad': [0.0, 0.0, -1.5708],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -1.65806,
              'upper_rad': 1.65806,
              'effort_nm': None,
              'velocity_rad_s': None},
             {'name': 'wrist_roll',
              'parent': 'wrist_link',
              'child': 'gripper_link',
              'origin_m': [0.0, -0.0611, 0.0181],
              'rpy_rad': [1.5708, 0.0486795, 3.14159],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -2.74385,
              'upper_rad': 2.84121,
              'effort_nm': None,
              'velocity_rad_s': None}],
  'links': [{'name': 'base_link', 'mass_kg': 0.147, 'com_m': [0.0137179, -5.1971e-05, 0.0334843]},
            {'name': 'shoulder_link', 'mass_kg': 0.100006, 'com_m': [-0.0307604, -1.6673e-05, -0.0252713]},
            {'name': 'upper_arm_link', 'mass_kg': 0.103, 'com_m': [-0.0898471, -0.00838224, 0.0184089]},
            {'name': 'lower_arm_link', 'mass_kg': 0.104, 'com_m': [-0.0980701, 0.00324376, 0.0182831]},
            {'name': 'wrist_link', 'mass_kg': 0.079, 'com_m': [-0.000103312, -0.0386143, 0.0281156]},
            {'name': 'gripper_link', 'mass_kg': 0.099, 'com_m': [0.002445315, 0.000157801, -0.02860972]}],
  'tip': {'link': 'gripper_link',
          'at_m': [-0.0079, -0.000218121, -0.0981274],
          'basis': "the model file's own tool point"},
  'gravity': {'direction': [0.0, 0.0, -1.0],
              'g_m_s2': 9.80665,
              'basis': 'the base stands on a table: down is -z of the base link'},
  'payload': {'kg': None, 'basis': 'not stated in the model file'},
  'source': {'repo': 'https://github.com/TheRobotStudio/SO-ARM100',
             'commit': '141aea7',
             'commit_date': '2026-11-20',
             'read': '2026-12-30',
             'licence': 'Apache-2.0',
             'files': 'Simulation/SO101/so101_new_calib.urdf'},
  'notes': 'The model file gives every joint an effort of 10 and a speed of 10: placeholders, so no torque or speed '
           'is taken from it. Moving jaw counted in the last link.',
  'armature': {'shoulder_pan': None,
               'shoulder_lift': None,
               'elbow_flex': None,
               'wrist_flex': None,
               'wrist_roll': None}},
 {'name': 'mecharm-so-arm-102',
  'display_name': 'SO-ARM-102 (Robonine), five joints',
  'description': 'A longer printed arm in the SO-101 pattern with a parallel gripper.',
  'joints': [{'name': 'shoulder_pan',
              'parent': 'base',
              'child': 'shoulder',
              'origin_m': [-0.006, 0.0, 0.025],
              'rpy_rad': [0.0, 0.0, 0.0],
              'axis': [0.0, 0.0, -1.0],
              'lower_rad': -3.07178,
              'upper_rad': 3.07178,
              'effort_nm': 2.942,
              'velocity_rad_s': None},
             {'name': 'shoulder_lift',
              'parent': 'shoulder',
              'child': 'upper_arm',
              'origin_m': [0.04, -0.018, 0.0733567],
              'rpy_rad': [0.0, 0.366519, 0.0],
              'axis': [0.0, 1.0, 0.0],
              'lower_rad': -1.95477,
              'upper_rad': 1.95477,
              'effort_nm': 4.903,
              'velocity_rad_s': None},
             {'name': 'elbow_flex',
              'parent': 'upper_arm',
              'child': 'lower_arm',
              'origin_m': [3.3959e-05, 0.0359999, 0.113001],
              'rpy_rad': [0.0, -0.549779, 0.0],
              'axis': [0.0, 1.0, 0.0],
              'lower_rad': -2.12058,
              'upper_rad': 2.12058,
              'effort_nm': 4.903,
              'velocity_rad_s': None},
             {'name': 'wrist_flex',
              'parent': 'lower_arm',
              'child': 'wrist',
              'origin_m': [0.135059, -2.61e-07, 0.0336376],
              'rpy_rad': [0.0, -0.0174533, 0.0],
              'axis': [0.0, 1.0, 0.0],
              'lower_rad': -1.71042,
              'upper_rad': 1.71042,
              'effort_nm': 2.942,
              'velocity_rad_s': None},
             {'name': 'wrist_roll',
              'parent': 'wrist',
              'child': 'gripper',
              'origin_m': [0.0591946, -0.0180003, -4.0364e-05],
              'rpy_rad': [0.0, 0.0, 0.0],
              'axis': [-1.0, 0.0, 0.0],
              'lower_rad': -2.87979,
              'upper_rad': 2.84489,
              'effort_nm': 1.961,
              'velocity_rad_s': None}],
  'links': [{'name': 'base', 'mass_kg': 0.178499, 'com_m': [-0.00753657, 2.7096e-05, 0.013641]},
            {'name': 'shoulder', 'mass_kg': 0.201604, 'com_m': [0.000323478, -9.493e-06, 0.0277446]},
            {'name': 'upper_arm', 'mass_kg': 0.180993, 'com_m': [-9.0859e-05, 0.0179996, 0.0565028]},
            {'name': 'lower_arm', 'mass_kg': 0.121036, 'com_m': [0.0899346, -0.0180532, 0.0309297]},
            {'name': 'wrist', 'mass_kg': 0.0850685, 'com_m': [0.0367613, -0.00682773, -9.3651e-05]},
            {'name': 'gripper', 'mass_kg': 0.1213151, 'com_m': [0.03989575, 3.2331e-05, 0.01128729]}],
  'tip': {'link': 'gripper', 'at_m': [0.1315, 0.0, 0.0], 'basis': "the model file's own tool point"},
  'gravity': {'direction': [0.0, 0.0, -1.0],
              'g_m_s2': 9.80665,
              'basis': 'the base stands on a table: down is -z of the base link'},
  'payload': {'kg': None, 'basis': 'not stated in the model file'},
  'source': {'repo': 'https://github.com/roboninecom/SO-ARM-102',
             'commit': 'ca6a9d2',
             'commit_date': '2026-12-12',
             'read': '2026-12-30',
             'licence': 'CC-BY-4.0 (simulation files; hardware CERN-OHL-P-2.0)',
             'files': 'simulation/mjcf/so_arm_102.xml'},
  'notes': "Joint torques are the model file's force limits, not maker ratings. Gripper jaws counted in the last "
           'link.',
  'armature': {'shoulder_pan': 0.028,
               'shoulder_lift': 0.028,
               'elbow_flex': 0.028,
               'wrist_flex': 0.028,
               'wrist_roll': 0.00858196}},
 {'name': 'mecharm-parol6',
  'display_name': 'PAROL6 (Source Robotics), six joints, bare flange',
  'description': 'A desktop industrial-pattern arm: base, shoulder, elbow and a three-joint wrist, driven by stepper '
                 'motors.',
  'joints': [{'name': 'base_joint',
              'parent': 'base_link',
              'child': 'shoulder_link',
              'origin_m': [0.0, 0.0, 0.0],
              'rpy_rad': [0.0, 0.0, 0.0],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -2.844887,
              'upper_rad': 2.86234,
              'effort_nm': 4.21478,
              'velocity_rad_s': None},
             {'name': 'shoulder_joint',
              'parent': 'shoulder_link',
              'child': 'upper_arm_link',
              'origin_m': [0.023421, 0.0, 0.1105],
              'rpy_rad': [-1.570801, 0.0, 0.0],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -0.802851,
              'upper_rad': 1.43117,
              'effort_nm': 20.5759,
              'velocity_rad_s': None},
             {'name': 'elbow_joint',
              'parent': 'upper_arm_link',
              'child': 'forearm_link',
              'origin_m': [0.0, -0.18, 0.0],
              'rpy_rad': [-3.141585, 0.0, -1.570801],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -1.151917,
              'upper_rad': 3.420845,
              'effort_nm': 14.44,
              'velocity_rad_s': None},
             {'name': 'wrist_1_joint',
              'parent': 'forearm_link',
              'child': 'wrist_1_link',
              'origin_m': [0.0435, 0.0, 0.0],
              'rpy_rad': [1.570801, 0.0, 3.141585],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -2.617994,
              'upper_rad': 2.530727,
              'effort_nm': 1.7934,
              'velocity_rad_s': None},
             {'name': 'wrist_2_joint',
              'parent': 'wrist_1_link',
              'child': 'wrist_2_link',
              'origin_m': [0.0, 0.0, -0.177],
              'rpy_rad': [-1.570801, 0.0, 0.0],
              'axis': [0.0, 0.0, 1.0],
              'lower_rad': -1.675516,
              'upper_rad': 1.58825,
              'effort_nm': 1.7934,
              'velocity_rad_s': None},
             {'name': 'wrist_3_joint',
              'parent': 'wrist_2_link',
              'child': 'wrist_3_link',
              'origin_m': [0.0, 0.0, 0.0],
              'rpy_rad': [1.570792, 0.0, 3.141593],
              'axis': [0.0, 0.0, -1.0],
              'lower_rad': -3.316126,
              'upper_rad': 3.316126,
              'effort_nm': 1.7214,
              'velocity_rad_s': None}],
  'links': [{'name': 'base_link', 'mass_kg': 1.116843, 'com_m': [-0.03183251, 3.92e-07, 0.03014954]},
            {'name': 'shoulder_link', 'mass_kg': 1.99314, 'com_m': [0.00551, 0.01797, 0.10726]},
            {'name': 'upper_arm_link', 'mass_kg': 1.33224, 'com_m': [-0.011081, -0.07715007, 0.01587967]},
            {'name': 'forearm_link', 'mass_kg': 0.68511, 'com_m': [0.009579922, -0.02218907, -0.003739033]},
            {'name': 'wrist_1_link', 'mass_kg': 0.57956, 'com_m': [-9.0419e-05, -0.01712871, -0.1114292]},
            {'name': 'wrist_2_link', 'mass_kg': 0.52381, 'com_m': [-5.39e-07, -0.003550814, -0.000238528]},
            {'name': 'wrist_3_link', 'mass_kg': 0.0555, 'com_m': [6.2829e-05, 6.9648e-05, 0.0424535]}],
  'tip': {'link': 'wrist_3_link', 'at_m': [0.0, 0.0, 0.0505], 'basis': "the model file's own tool point"},
  'gravity': {'direction': [0.0, 0.0, -1.0],
              'g_m_s2': 9.80665,
              'basis': 'the base stands on a table: down is -z of the base link'},
  'payload': {'kg': None, 'basis': 'not stated in the model file'},
  'source': {'repo': 'https://github.com/Source-Robotics/robot_descriptions',
             'commit': '6b1c1de030ed8bbe569bfb25a43d4ef70e365f75',
             'commit_date': '2026-12-19',
             'read': '2026-12-30',
             'licence': 'CC-BY-4.0 (models; hardware CERN-OHL-S-2.0)',
             'files': 'mujoco/parol6/parol6_flange.xml'},
  'notes': 'Link masses are inherited from the maker\'s PAR6 model, "not independently measured for PAROL6" (its '
           "README). Joint torques are the model file's force limits, not maker ratings.",
  'armature': {'base_joint': 0.000417792,
               'shoulder_joint': 0.006375,
               'elbow_joint': 0.00186639,
               'wrist_1_joint': 9.12e-05,
               'wrist_2_joint': 9.12e-05,
               'wrist_3_joint': 0.00015}}]

PLAN_DRIVES = [{'name': 'majd-openarm-a-general-joint1',
  'plan_ref': 'openarm-a-general',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint1',
  'mounting': 'on-base',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 2,
  'reduction_num': 7056,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 37.35103,
  'rated_torque_nm': 46.24008,
  'rated_speed_rad_s': 1.3,
  'peak_torque_nm': 74.36434,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.003567,
  'reflected_inertia_kg_m2': 23.8601,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 84.51127,
  'supply_w_peak': None,
  'mass_kg': 2.974428,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 191.48, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9397, "runs_back": true, "gear_efficiency_driven_back": 0.9397, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9397, "most_share_of_load": 1.064169, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.06460073, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 23.179, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 18.23291, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 18.23291, "output_speed_rad_s": 1.3, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '1.3 rad/s"}, {"point": "peak", "output_torque_nm": 19.00913, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.896 kg m2 (point masses, worst pose) brought to that '
                'speed in 1.5 s"}], "least_margin": 1.439028, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (on-base): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-a-general-joint2',
  'plan_ref': 'openarm-a-general',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint2',
  'mounting': 'on-joint',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 2,
  'reduction_num': 7056,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 37.34705,
  'rated_torque_nm': 46.23516,
  'rated_speed_rad_s': 1.3,
  'peak_torque_nm': 74.35643,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.003567,
  'reflected_inertia_kg_m2': 23.86023,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 84.51127,
  'supply_w_peak': None,
  'mass_kg': 3.002498,
  'com_m_json': '[-0.12638, 0.0, 0.0]',
  'box_json': '{"length_mm": 192.76, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9396, "runs_back": true, "gear_efficiency_driven_back": 0.9396, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9396, "most_share_of_load": 1.064283, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.06522141, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 23.179, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 18.40809, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 18.40809, "output_speed_rad_s": 1.3, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '1.3 rad/s"}, {"point": "peak", "output_torque_nm": 19.14856, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.854 kg m2 (point masses, worst pose) brought to that '
                'speed in 1.5 s"}], "least_margin": 1.369249, "wanted": 1.3, "cords_passing": [{"name": "cord of '
                'joint4 passing, 0.225 of its peak", "torque_nm": 1.971525}, {"name": "cord of joint6 passing, 0.225 '
                'of its peak", "torque_nm": 0.4706702}], "peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-a-general-joint4',
  'plan_ref': 'openarm-a-general',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint4',
  'mounting': 'by-cord',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 6048,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 17.62989,
  'rated_torque_nm': 24.84694,
  'rated_speed_rad_s': 1.3,
  'peak_torque_nm': 34.84411,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.337495,
  'reflected_inertia_kg_m2': 8.764051,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 46.77707,
  'supply_w_peak': None,
  'mass_kg': 1.37374,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 109.48, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9555, "runs_back": true, "gear_efficiency_driven_back": 0.9555, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9555, "most_share_of_load": 1.046572, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.03532214, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 8.545131, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 8.545131, "output_speed_rad_s": 1.3, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '1.3 rad/s"}, {"point": "peak", "output_torque_nm": 8.762333, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.251 kg m2 (point masses, worst pose) brought to that '
                'speed in 1.5 s"}], "least_margin": 1.638379, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (by-cord): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-a-general-joint6',
  'plan_ref': 'openarm-a-general',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint6',
  'mounting': 'by-cord',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 128,
  'reduction_den': 1,
  'direction': None,
  'hold_torque_nm': 9.347507,
  'rated_torque_nm': 16.89282,
  'rated_speed_rad_s': 1.3,
  'peak_torque_nm': 18.47463,
  'peak_seconds': None,
  'speed_limit_rad_s': 4.417865,
  'reflected_inertia_kg_m2': 2.453349,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 36.06424,
  'supply_w_peak': None,
  'mass_kg': 1.255305,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 98.6, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9575, "runs_back": true, "gear_efficiency_driven_back": 0.9575, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9575, "most_share_of_load": 1.044386, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.01618137, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 2.071216, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 2.071216, "output_speed_rad_s": 1.3, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '1.3 rad/s"}, {"point": "peak", "output_torque_nm": 2.091868, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.0238 kg m2 (point masses, worst pose) brought to that '
                'speed in 1.5 s"}], "least_margin": 3.356854, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (by-cord): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b-dock-joint1',
  'plan_ref': 'openarm-b-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint1',
  'mounting': 'on-base',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 2312,
  'reduction_den': 5,
  'direction': None,
  'hold_torque_nm': 33.10486,
  'rated_torque_nm': 57.18179,
  'rated_speed_rad_s': 0.4,
  'peak_torque_nm': 65.42919,
  'peak_seconds': None,
  'speed_limit_rad_s': 1.222938,
  'reflected_inertia_kg_m2': 32.02501,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 37.00155,
  'supply_w_peak': None,
  'mass_kg': 1.793033,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 129.6, "across_mm": 120.5}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9387, "runs_back": true, "gear_efficiency_driven_back": 0.9387, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9387, "most_share_of_load": 1.065303, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.03826987, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 17.69599, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 17.69599, "output_speed_rad_s": 0.4, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '0.4 rad/s"}, {"point": "peak", "output_torque_nm": 18.15689, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.864 kg m2 (point masses, worst pose) brought to that '
                'speed in 0.75 s"}], "least_margin": 1.445246, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (on-base): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b-dock-joint2',
  'plan_ref': 'openarm-b-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint2',
  'mounting': 'on-joint',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 576,
  'reduction_den': 1,
  'direction': None,
  'hold_torque_nm': 41.18077,
  'rated_torque_nm': 77.2959,
  'rated_speed_rad_s': 0.24,
  'peak_torque_nm': 81.39062,
  'peak_seconds': None,
  'speed_limit_rad_s': 0.9817477,
  'reflected_inertia_kg_m2': 49.68379,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 33.44678,
  'supply_w_peak': None,
  'mass_kg': 1.790073,
  'com_m_json': '[-0.096, 0.0, 0.0]',
  'box_json': '{"length_mm": 132.0, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9374, "runs_back": true, "gear_efficiency_driven_back": 0.9374, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9374, "most_share_of_load": 1.06678, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.03195849, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 18.40809, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 18.40809, "output_speed_rad_s": 0.24, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                'speed 0.24 rad/s"}, {"point": "peak", "output_torque_nm": 18.68149, "output_speed_rad_s": null, '
                '"seconds": 4.0, "basis": "TASK: the rated torque + 0.854 kg m2 (point masses, worst pose) brought '
                'to that speed in 0.75 s"}], "least_margin": 1.726524, "wanted": 1.3, "cords_passing": [{"name": '
                '"cord of joint4 passing, 0.225 of its peak", "torque_nm": 1.936188}, {"name": "cord of joint6 '
                'passing, 0.225 of its peak", "torque_nm": 0.4669528}], "peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b-dock-joint4',
  'plan_ref': 'openarm-b-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint4',
  'mounting': 'by-cord',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 6048,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 17.48228,
  'rated_torque_nm': 34.29787,
  'rated_speed_rad_s': 0.18,
  'peak_torque_nm': 34.55238,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.337495,
  'reflected_inertia_kg_m2': 8.763837,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 20.66613,
  'supply_w_peak': None,
  'mass_kg': 1.326201,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 106.76, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9475, "runs_back": true, "gear_efficiency_driven_back": 0.9475, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9475, "most_share_of_load": 1.055409, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.03532214, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 8.545131, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 8.545131, "output_speed_rad_s": 0.18, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                'speed 0.18 rad/s"}, {"point": "peak", "output_torque_nm": 8.605279, "output_speed_rad_s": null, '
                '"seconds": 4.0, "basis": "TASK: the rated torque + 0.251 kg m2 (point masses, worst pose) brought '
                'to that speed in 0.75 s"}], "least_margin": 2.065525, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (by-cord): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b-dock-joint6',
  'plan_ref': 'openarm-b-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint6',
  'mounting': 'by-cord',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 13608,
  'reduction_den': 55,
  'direction': None,
  'hold_torque_nm': 17.9381,
  'rated_torque_nm': 35.03803,
  'rated_speed_rad_s': 0.13,
  'peak_torque_nm': 35.45327,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.28555,
  'reflected_inertia_kg_m2': 9.166835,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 18.94762,
  'supply_w_peak': None,
  'mass_kg': 1.269894,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 99.88, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9506, "runs_back": true, "gear_efficiency_driven_back": 0.9506, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9506, "most_share_of_load": 1.051967, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.008371315, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 2.071216, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 2.071216, "output_speed_rad_s": 0.13, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                'speed 0.13 rad/s"}, {"point": "peak", "output_torque_nm": 2.075346, "output_speed_rad_s": null, '
                '"seconds": 4.0, "basis": "TASK: the rated torque + 0.0238 kg m2 (point masses, worst pose) brought '
                'to that speed in 0.75 s"}], "least_margin": 7.510819, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (by-cord): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b7-dock-joint1',
  'plan_ref': 'openarm-b7-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint1',
  'mounting': 'on-base',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 2,
  'reduction_num': 25992,
  'reduction_den': 55,
  'direction': None,
  'hold_torque_nm': 62.91981,
  'rated_torque_nm': 110.8581,
  'rated_speed_rad_s': 0.4,
  'peak_torque_nm': 125.2707,
  'peak_seconds': None,
  'speed_limit_rad_s': 1.19659,
  'reflected_inertia_kg_m2': 66.92052,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 71.36672,
  'supply_w_peak': None,
  'mass_kg': 3.667072,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 208.04, "across_mm": 131.22}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9454, "runs_back": true, "gear_efficiency_driven_back": 0.9454, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9454, "most_share_of_load": 1.057753, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.07818998, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 23.179, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 36.95116, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 36.95116, "output_speed_rad_s": 0.4, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '0.4 rad/s"}, {"point": "peak", "output_torque_nm": 37.79004, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 1.57 kg m2 (point masses, worst pose) brought to that speed '
                'in 0.75 s"}], "least_margin": 1.315688, "wanted": 1.3, "cords_passing": [], "peak_asked_seconds": '
                '4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (on-base): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b7-dock-joint2',
  'plan_ref': 'openarm-b7-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint2',
  'mounting': 'on-joint',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 2,
  'reduction_num': 2286144,
  'reduction_den': 3509,
  'direction': None,
  'hold_torque_nm': 86.72388,
  'rated_torque_nm': 160.5065,
  'rated_speed_rad_s': 0.24,
  'peak_torque_nm': 172.6636,
  'peak_seconds': None,
  'speed_limit_rad_s': 0.8679649,
  'reflected_inertia_kg_m2': 127.1547,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 65.5981,
  'supply_w_peak': None,
  'mass_kg': 3.934982,
  'com_m_json': '[-0.13362, 0.0, 0.0]',
  'box_json': '{"length_mm": 207.24, "across_mm": 143.22}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9452, "runs_back": true, "gear_efficiency_driven_back": 0.9452, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9452, "most_share_of_load": 1.057977, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.05696532, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 23.179, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 37.1134, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 37.1134, "output_speed_rad_s": 0.24, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '0.24 rad/s"}, {"point": "peak", "output_torque_nm": 37.5983, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 1.52 kg m2 (point masses, worst pose) brought to that speed '
                'in 0.75 s"}], "least_margin": 1.645613, "wanted": 1.3, "cords_passing": [{"name": "cord of joint4 '
                'passing, 0.225 of its peak", "torque_nm": 3.065956}, {"name": "cord of joint6 passing, 0.225 of its '
                'peak", "torque_nm": 0.5162726}], "peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b7-dock-joint3',
  'plan_ref': 'openarm-b7-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint3',
  'mounting': 'on-joint',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 3,
  'reduction_num': 3024,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 23.69216,
  'rated_torque_nm': 43.55856,
  'rated_speed_rad_s': 1.35,
  'peak_torque_nm': 47.02741,
  'peak_seconds': None,
  'speed_limit_rad_s': 4.674989,
  'reflected_inertia_kg_m2': 6.577494,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 97.67542,
  'supply_w_peak': None,
  'mass_kg': 4.173457,
  'com_m_json': '[0.0, 0.0, -0.14282]',
  'box_json': '{"length_mm": 225.64, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9542, "runs_back": true, "gear_efficiency_driven_back": 0.9542, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9542, "most_share_of_load": 1.047998, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.1143131, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 33.7837, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 13.82731, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 13.82731, "output_speed_rad_s": 1.35, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                'speed 1.35 rad/s"}, {"point": "peak", "output_torque_nm": 14.47344, "output_speed_rad_s": null, '
                '"seconds": 4.0, "basis": "TASK: the rated torque + 0.359 kg m2 (point masses, worst pose) brought '
                'to that speed in 0.75 s"}], "least_margin": 1.380127, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b7-dock-joint4',
  'plan_ref': 'openarm-b7-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint4',
  'mounting': 'by-cord',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 6048,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 17.47674,
  'rated_torque_nm': 34.28701,
  'rated_speed_rad_s': 0.18,
  'peak_torque_nm': 34.54144,
  'peak_seconds': None,
  'speed_limit_rad_s': 1.731477,
  'reflected_inertia_kg_m2': 8.764044,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 20.66613,
  'supply_w_peak': None,
  'mass_kg': 1.370859,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 109.32, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9472, "runs_back": true, "gear_efficiency_driven_back": 0.9472, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9472, "most_share_of_load": 1.055743, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.05596058, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 13.53798, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 13.53798, "output_speed_rad_s": 0.18, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                'speed 0.18 rad/s"}, {"point": "peak", "output_torque_nm": 13.62647, "output_speed_rad_s": null, '
                '"seconds": 4.0, "basis": "TASK: the rated torque + 0.369 kg m2 (point masses, worst pose) brought '
                'to that speed in 0.75 s"}], "least_margin": 1.30348, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (by-cord): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b7-dock-joint5',
  'plan_ref': 'openarm-b7-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint5',
  'mounting': 'on-joint',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 2646,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 7.663027,
  'rated_torque_nm': 14.7871,
  'rated_speed_rad_s': 0.99,
  'peak_torque_nm': 15.14538,
  'peak_seconds': None,
  'speed_limit_rad_s': 5.342845,
  'reflected_inertia_kg_m2': 1.677447,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 29.1645,
  'supply_w_peak': None,
  'mass_kg': 1.306527,
  'com_m_json': '[0.0, 0.0, -0.08354]',
  'box_json': '{"length_mm": 107.08, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9493, "runs_back": true, "gear_efficiency_driven_back": 0.9493, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9493, "most_share_of_load": 1.053408, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.02153958, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 2.279749, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 2.279749, "output_speed_rad_s": 0.99, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                'speed 0.99 rad/s"}, {"point": "peak", "output_torque_nm": 2.322039, "output_speed_rad_s": null, '
                '"seconds": 4.0, "basis": "TASK: the rated torque + 0.032 kg m2 (point masses, worst pose) brought '
                'to that speed in 0.75 s"}], "least_margin": 2.582042, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b7-dock-joint6',
  'plan_ref': 'openarm-b7-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint6',
  'mounting': 'by-cord',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 6048,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 17.48228,
  'rated_torque_nm': 34.13825,
  'rated_speed_rad_s': 0.13,
  'peak_torque_nm': 34.55238,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.337495,
  'reflected_inertia_kg_m2': 8.763744,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 18.80598,
  'supply_w_peak': None,
  'mass_kg': 1.269209,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 98.6, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9475, "runs_back": true, "gear_efficiency_driven_back": 0.9475, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9475, "most_share_of_load": 1.055409, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.009461697, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 2.288974, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 2.288974, "output_speed_rad_s": 0.13, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                'speed 0.13 rad/s"}, {"point": "peak", "output_torque_nm": 2.294545, "output_speed_rad_s": null, '
                '"seconds": 4.0, "basis": "TASK: the rated torque + 0.0321 kg m2 (point masses, worst pose) brought '
                'to that speed in 0.75 s"}], "least_margin": 7.037884, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (by-cord): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-b7-dock-joint7',
  'plan_ref': 'openarm-b7-dock',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint7',
  'mounting': 'on-joint',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 3024,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 8.739294,
  'rated_torque_nm': 17.0735,
  'rated_speed_rad_s': 0.27,
  'peak_torque_nm': 17.27254,
  'peak_seconds': None,
  'speed_limit_rad_s': 4.674989,
  'reflected_inertia_kg_m2': 2.19094,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 18.99122,
  'supply_w_peak': None,
  'mass_kg': 1.284965,
  'com_m_json': '[0.08042, 0.0, 0.0]',
  'box_json': '{"length_mm": 100.84, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9473, "runs_back": true, "gear_efficiency_driven_back": 0.9473, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9473, "most_share_of_load": 1.055632, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.01745793, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 2.111711, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 2.111711, "output_speed_rad_s": 0.27, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                'speed 0.27 rad/s"}, {"point": "peak", "output_torque_nm": 2.120249, "output_speed_rad_s": null, '
                '"seconds": 4.0, "basis": "TASK: the rated torque + 0.0237 kg m2 (point masses, worst pose) brought '
                'to that speed in 0.75 s"}], "least_margin": 4.183051, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest',
  'is_prior': False,
  'provenance_id': 'mpl-10'}]

#: plan A without long cords (arc oaf, 2026-12-31): joint 4's unit at the elbow, joint 6's on the forearm with two rods to the wrist
PLAN_DRIVES += [{'name': 'majd-openarm-a-rods-joint1',
  'plan_ref': 'openarm-a-rods',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint1',
  'mounting': 'on-base',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 2,
  'reduction_num': 7056,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 37.35103,
  'rated_torque_nm': 46.24008,
  'rated_speed_rad_s': 1.3,
  'peak_torque_nm': 74.36434,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.003567,
  'reflected_inertia_kg_m2': 23.8601,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 84.51127,
  'supply_w_peak': None,
  'mass_kg': 2.974428,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 191.48, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9397, "runs_back": true, "gear_efficiency_driven_back": 0.9397, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9397, "most_share_of_load": 1.064169, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.06460073, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 23.179, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 23.47765, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 23.47765, "output_speed_rad_s": 1.3, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '1.3 rad/s"}, {"point": "peak", "output_torque_nm": 24.21445, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.964 kg m2 (point masses, worst pose) brought to that '
                'speed in 1.7 s"}], "least_margin": 1.347216, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (on-base): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest; layout without long cords, task mat-assembly-move-gentle, every '
           'bracket, joint end and screw weighed (2026-12-31): margins 1.59 at rest, 1.97 moving, 1.35 speeding up '
           'its own rotors too, a loop factor of 1.3 included; the unit the brackets are drawn for, a plan run chose '
           'one of 324:1 with a harder peak',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-a-rods-joint2',
  'plan_ref': 'openarm-a-rods',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint2',
  'mounting': 'on-joint',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 2,
  'reduction_num': 7056,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 37.34705,
  'rated_torque_nm': 46.23516,
  'rated_speed_rad_s': 1.3,
  'peak_torque_nm': 74.35643,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.003567,
  'reflected_inertia_kg_m2': 23.86023,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 84.51127,
  'supply_w_peak': None,
  'mass_kg': 3.002498,
  'com_m_json': '[-0.12638, 0.0, 0.0]',
  'box_json': '{"length_mm": 192.76, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9396, "runs_back": true, "gear_efficiency_driven_back": 0.9396, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9396, "most_share_of_load": 1.064283, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.06522141, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 23.179, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 23.86181, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 23.86181, "output_speed_rad_s": 1.3, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '1.3 rad/s"}, {"point": "peak", "output_torque_nm": 24.57788, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.936 kg m2 (point masses, worst pose) brought to that '
                'speed in 1.7 s"}], "least_margin": 1.335637, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest; layout without long cords, task mat-assembly-move-gentle, every '
           'bracket, joint end and screw weighed (2026-12-31): margins 1.57 at rest, 1.94 moving, 1.34 speeding up '
           'its own rotors too, a loop factor of 1.3 included; the unit the brackets are drawn for, a plan run chose '
           'one of 324:1 with a harder peak',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-a-rods-joint4',
  'plan_ref': 'openarm-a-rods',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint4',
  'mounting': 'on-joint',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 6084,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 17.27638,
  'rated_torque_nm': 24.21049,
  'rated_speed_rad_s': 1.3,
  'peak_torque_nm': 34.14542,
  'peak_seconds': None,
  'speed_limit_rad_s': 2.323663,
  'reflected_inertia_kg_m2': 8.868662,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 46.67301,
  'supply_w_peak': None,
  'mass_kg': 1.425945,
  'com_m_json': '[0.0, -0.09248, 0.0]',
  'box_json': '{"length_mm": 124.96, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9308, "runs_back": true, "gear_efficiency_driven_back": 0.9308, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9308, "most_share_of_load": 1.074345, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.03275112, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 8.286699, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 8.286699, "output_speed_rad_s": 1.3, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '1.3 rad/s"}, {"point": "peak", "output_torque_nm": 8.449895, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.213 kg m2 (point masses, worst pose) brought to that '
                'speed in 1.7 s"}], "least_margin": 1.724398, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest; layout without long cords, task mat-assembly-move-gentle, every '
           'bracket, joint end and screw weighed (2026-12-31): margins 2.08 at rest, 2.92 moving, 1.72 speeding up '
           'its own rotors too, a loop factor of 1.3 included; the unit the brackets are drawn for, a plan run chose '
           'one of 324:1 with a harder peak',
  'is_prior': False,
  'provenance_id': 'mpl-10'},
 {'name': 'majd-openarm-a-rods-joint6',
  'plan_ref': 'openarm-a-rods',
  'arm_ref': 'mecharm-openarm-v2-with-hand',
  'joint_ref': 'joint6',
  'mounting': 'on-link-by-rods',
  'units': 1,
  'drive_unit_ref': '',
  'motor_design_ref': 'srx6-srm-axial-torque-s1',
  'motors_per_unit': 1,
  'reduction_num': 3024,
  'reduction_den': 25,
  'direction': None,
  'hold_torque_nm': 8.790035,
  'rated_torque_nm': 16.23171,
  'rated_speed_rad_s': 1.3,
  'peak_torque_nm': 17.37282,
  'peak_seconds': None,
  'speed_limit_rad_s': 4.674989,
  'reflected_inertia_kg_m2': 2.190949,
  'viscous_nm_s_per_rad': None,
  'coulomb_nm': None,
  'backlash_rad': None,
  'stiffness_nm_per_rad': None,
  'command_json': '{"command_kind": null, "command_full_scale": null, "output_nm_at_full_scale": null, '
                  '"inner_loop_hz": null}',
  'encoder_json': '{"part": null, "variant": null, "shaft": null, "turns_num": null, "turns_den": null, "direction": '
                  'null, "zero": null, "zero_survives_power_cut": null}',
  'supply_v': 36.0,
  'supply_w_continuous': 35.50299,
  'supply_w_peak': None,
  'mass_kg': 1.29703,
  'com_m_json': 'null',
  'box_json': '{"length_mm": 99.88, "across_mm": 117.0}',
  'rest_rule_json': '{"host_silent": null, "host_silent_why": "a safety decision, not made here", "brake": false, '
                    '"gear_efficiency": 0.9528, "runs_back": true, "gear_efficiency_driven_back": 0.9528, '
                    '"driven_back_basis": "the tooth sliding loss model is the same share of the power whichever '
                    'side drives: one figure both ways; bearings, seals and churning are not modelled", '
                    '"holds_without_power": false, "why": "a reluctance motor gives no torque without current and '
                    'the unit has no brake; a gear set runs back when its efficiency driven forward is above one '
                    'half (the loss cannot hold the load), so with no current the joint falls under its load", '
                    '"standing_torque_band": {"least_share_of_load": 0.9528, "most_share_of_load": 1.049538, '
                    '"meaning": "standing still, the torque the motors are commanded (seen at the joint without '
                    "loss) lies between the load x efficiency (the gears' loss helps hold, after lowering) and the "
                    'load / efficiency (after raising); tooth sliding loss only, bearings and seals not modelled"}, '
                    '"brake_on_motor_shaft_nm": 0.01409881, "brake_meaning": "what a brake on a unit\'s motor shaft '
                    "would have to hold for the task's torque at rest, with no help counted from the gears' loss; no "
                    'brake is designed", "heat_holding_at_the_limit_w": 12.5538, "heat_meaning": "copper loss of all '
                    'the unit\'s motors holding the most they can at rest, without end"}',
  'asked_json': '{"duty": [{"point": "hold", "output_torque_nm": 1.705392, "output_speed_rad_s": 0.0, "seconds": '
                'null, "basis": "TASK: the most weight puts on the joint at any sampled pose, held still without '
                'end"}, {"point": "rated", "output_torque_nm": 1.705392, "output_speed_rad_s": 1.3, "seconds": null, '
                '"basis": "TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint speed '
                '1.3 rad/s"}, {"point": "peak", "output_torque_nm": 1.719989, "output_speed_rad_s": null, "seconds": '
                '4.0, "basis": "TASK: the rated torque + 0.0191 kg m2 (point masses, worst pose) brought to that '
                'speed in 1.7 s"}], "least_margin": 3.935804, "wanted": 1.3, "cords_passing": [], '
                '"peak_asked_seconds": 4.0}',
  'not_stated_json': '{"direction": "which way the motor turns against the joint is set when the unit is laid out at '
                     'the joint: not done", "viscous_nm_s_per_rad": "no friction model of the unit beyond tooth '
                     'sliding loss; needs a measured unit", "coulomb_nm": "no friction model of the unit beyond '
                     'tooth sliding loss; needs a measured unit", "backlash_rad": "the gear check gives no backlash; '
                     'needs tolerances of the made gears", "stiffness_nm_per_rad": "no stiffness model of teeth, '
                     'shafts and case", "command": "the unit\'s driver is not designed; a reluctance motor\'s torque '
                     'is set by a current loop with commutation by rotor angle, not by a duty figure", "encoder": '
                     '"where the unit\'s sensor sits is not designed (the generator names an encoder row only)", '
                     '"supply_w_peak": "peak draw and driver loss are not modelled", "peak_seconds": "the peak here '
                     'is what the motors hold without end at their best speed: short-time rating not modelled, so no '
                     'time limit applies and none is gained", "rest_rule": "every torque here is held without end, '
                     'so nothing makes the unit rest; a short-time rating would", "com_m": "the unit does not ride '
                     'on the arm (by-cord): it sits at the base, placed by a drive bay"}',
  'status': 'met',
  'basis': 'MODEL, SIMULATED motors: mech-arm-drive-plan; torques at the joint of 1 unit(s) together, the gear loss '
           'of turning charged also at rest; layout without long cords, task mat-assembly-move-gentle, every '
           'bracket, joint end and screw weighed (2026-12-31): margins 5.15 at rest, 9.52 moving, 3.94 speeding up '
           'its own rotors too, a loop factor of 1.3 included; the unit the brackets are drawn for, a plan run chose '
           'one of 324:1 with a harder peak; rides on the forearm and turns the wrist by two rods, one to one '
           '(mech-rod-pair)',
  'is_prior': False,
  'provenance_id': 'mpl-10'}]
