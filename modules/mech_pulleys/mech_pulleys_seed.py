"""
@module mech_pulleys.mech_pulleys_seed

Seed rows of the mech_pulleys module (arc mpl, Dustin 2026-12-28): the skeleton of one open arm, the ways of sampling
its poses, and the analyses.

Source of the arm row: enactic/openarm_description @ 1717c4fa (Apache-2.0), assets/arm/openarm_v2.0/config: joint
origins, axes and limits, link masses and mass centres, the tip mounting point. Values copied as stated (numbers are
facts); nothing else is taken. Link 7 has no inertial in the source (an empty link the end effector mounts on).

@consumers polari-app.json (seedPairs), mech_pulleys.custom.arm_samples
"""
import json

from polariNoCode import graph_builder as gb

PROV = 'mpl-1'
OPENARM_SOURCE = {'repo': 'https://github.com/enactic/openarm_description',
                  'commit': '1717c4fa8948cb8156fb1eea48307f5634a269e2', 'commit_date': '2026-12-08',
                  'read': '2026-12-28', 'licence': 'Apache-2.0',
                  'files': 'assets/arm/openarm_v2.0/config/{joint/joint_origins, joint/joint_axes, joint/joint_limits, '
                           'struct/topology, struct/reference_points, inertials/nominal}.yaml'}

_OPENARM_JOINTS = [
    {'name': 'joint1', 'parent': 'base_link', 'child': 'link1', 'origin_m': [0.0, -0.0625, 0.0], 'rpy_rad': [0.0, 0.0, 0.0], 'axis': [0.0, -1.0, 0.0], 'lower_rad': -1.3963, 'upper_rad': 3.4907, 'effort_nm': 40, 'velocity_rad_s': 16.755},
    {'name': 'joint2', 'parent': 'link1', 'child': 'link2', 'origin_m': [0.0, -0.0600000000000001, 0.0], 'rpy_rad': [0.0, 0.0, 0.0], 'axis': [-1.0, 0.0, 0.0], 'lower_rad': -0.17453, 'upper_rad': 3.3161, 'effort_nm': 40, 'velocity_rad_s': 16.755},
    {'name': 'joint3', 'parent': 'link2', 'child': 'link3', 'origin_m': [0.0, 0.0, -0.0662500000000008], 'rpy_rad': [0.0, 0.0, 0.0], 'axis': [0.0, 0.0, -1.0], 'lower_rad': -1.5708, 'upper_rad': 1.5708, 'effort_nm': 27, 'velocity_rad_s': 5.4454},
    {'name': 'joint4', 'parent': 'link3', 'child': 'link4', 'origin_m': [0.0, 0.0, -0.15375], 'rpy_rad': [0.0, 0.0, 0.0], 'axis': [0.0, -1.0, 0.0], 'lower_rad': 0, 'upper_rad': 2.4435, 'effort_nm': 27, 'velocity_rad_s': 5.4454},
    {'name': 'joint5', 'parent': 'link4', 'child': 'link5', 'origin_m': [0.0, 0.0, -0.0955000000000005], 'rpy_rad': [0.0, 0.0, 0.0], 'axis': [0.0, 0.0, -1.0], 'lower_rad': -1.5708, 'upper_rad': 1.5708, 'effort_nm': 7, 'velocity_rad_s': 20.944},
    {'name': 'joint6', 'parent': 'link5', 'child': 'link6', 'origin_m': [0.0, 0.0, -0.120499999999998], 'rpy_rad': [0.0, 0.0, 0.0], 'axis': [0.0, 1.0, 0.0], 'lower_rad': -0.7854, 'upper_rad': 0.7854, 'effort_nm': 7, 'velocity_rad_s': 20.944},
    {'name': 'joint7', 'parent': 'link6', 'child': 'link7', 'origin_m': [0.0, 0.0, 0.0], 'rpy_rad': [0.0, 0.0, 0.0], 'axis': [1.0, 0.0, 0.0], 'lower_rad': -1.5708, 'upper_rad': 1.5708, 'effort_nm': 7, 'velocity_rad_s': 20.944},
]
_OPENARM_LINKS = [
    {'name': 'base_link', 'mass_kg': 1.1432284943239561, 'com_m': [0.00253123748061566, -0.0258185540330169, 2.70658291858903e-05]},
    {'name': 'link1', 'mass_kg': 1.1416684646202298, 'com_m': [0.000900350355624244, -0.0444659716892874, 2.88441021165683e-05]},
    {'name': 'link2', 'mass_kg': 0.2775092746011571, 'com_m': [-0.0247184924346635, 7.60578399428002e-08, -0.0312643102292087]},
    {'name': 'link3', 'mass_kg': 1.073863338202347, 'com_m': [-0.00300861804638783, -0.000514813312550808, -0.109368241429434]},
    {'name': 'link4', 'mass_kg': 0.6348534566833373, 'com_m': [-0.00310326243752606, -0.00136538979048502, -0.0574601379354351]},
    {'name': 'link5', 'mass_kg': 0.6156588026168502, 'com_m': [-0.000737188580130584, -0.000412406544351845, -0.047093829077211]},
    {'name': 'link6', 'mass_kg': 0.475202773187987, 'com_m': [2.27438423593244e-05, 0.00068649602098908, 5.44000494765995e-05]},
    {'name': 'link7', 'mass_kg': None, 'com_m': None},
]

SEED_ARMS = [dict(
    name='mecharm-openarm-v2', display_name='OpenArm 2.0, one arm (Enactic), skeleton for statics',
    description='Seven turning joints from the shoulder to the wrist: joints 1 and 2 at the shoulder, 3 the twist of '
                'the upper arm, 4 the elbow, 5 the twist of the forearm, 6 and 7 the wrist.',
    joints_json=json.dumps(_OPENARM_JOINTS), links_json=json.dumps(_OPENARM_LINKS),
    tip_json=json.dumps({'link': 'link7', 'at_m': [0.0205, 0.0, 0.0],
                         'basis': 'reference_points.yaml ee_mount_point: where the end effector mounts'}),
    gravity_json=json.dumps({'direction': [0.0, 0.0, -1.0], 'g_m_s2': 9.80665,
                             'basis': 'ASSUMED: down is -z of the base link, so the arm hangs along its own length at '
                                      'zero angles. How our base holds the arm is not decided; the source mounts its '
                                      'two arms turned on a body'}),
    payload_json=json.dumps({'kg': None, 'basis': 'not stated in the description repository; the end effector\'s own '
                                                  'mass is not in this row either'}),
    source_json=json.dumps(OPENARM_SOURCE), is_prior=True, provenance_id=PROV,
    notes='Statics only. The robot model (control, collision, dynamics) is the robotics side\'s (isle).')]

_HAND_SOURCE = {'model': 'enactic/openarm_mujoco v2/pedestal/pedestal.xml @ e7deade', 'licence': 'Apache-2.0',
                'read_by': 'isle (compiled MuJoCo model), 2026-12-29',
                'what': 'all bodies past joint7 lumped as a point mass: ee_base_link 0.5283 + inner finger 0.1260 + '
                        'outer finger 0.1137 kg, fingers at their reference position; NOT link7\'s own inertial, '
                        'and whether 0.5283 kg already holds the mechanical link7 is not known'}
SEED_ARMS.append(dict(
    SEED_ARMS[0], name='mecharm-openarm-v2-with-hand',
    display_name='OpenArm 2.0, one arm with its hand as a point mass, skeleton for statics',
    links_json=json.dumps([dict(l, mass_kg=0.768, com_m=[0.00510, 0.00606, -0.07000], basis=_HAND_SOURCE['what'])
                           if l['name'] == 'link7' else l for l in _OPENARM_LINKS]),
    tip_json=json.dumps({'link': 'link7', 'at_m': [-0.00942, -0.00001, -0.12333],
                         'basis': 'the centre between the two finger bodies of the MuJoCo v2 model, from joint7\'s '
                                  'anchor (isle 2026-12-29)'}),
    payload_json=json.dumps({'kg': None, 'basis': 'not stated; the hand\'s own mass is in this row as a point mass'}),
    source_json=json.dumps(dict(OPENARM_SOURCE, hand=_HAND_SOURCE)),
    notes='The first row with the hand of the MuJoCo v2 model added past joint 7. Statics only.'))


from mech_pulleys.mech_pulleys_joint_rules_seed import JOINT_RULES as _JOINT_RULES  # noqa: E402
from mech_pulleys.mech_pulleys_arms_seed import ARMS as _ARMS, PLAN_DRIVES as _PLAN_DRIVES  # noqa: E402

SEED_ARMS += [dict(name=a['name'], display_name=a['display_name'], description=a['description'],
                   joints_json=json.dumps(a['joints']), links_json=json.dumps(a['links']), tip_json=json.dumps(a['tip']),
                   gravity_json=json.dumps(a['gravity']), payload_json=json.dumps(a['payload']),
                   source_json=json.dumps(a['source']), is_prior=True, provenance_id='mpl-11',
                   notes=a['notes'] + ' Statics only.') for a in _ARMS]


def _published(plan, arm_ref, joints, armature, basis):
    """the joint limits a maker's model file states, as joint drive rows; what it does not state stays empty"""
    return [dict(name='majd-%s-%s' % (plan, j['name']), plan_ref=plan, arm_ref=arm_ref, joint_ref=j['name'],
                 mounting='in-link', units=1, hold_torque_nm=j['effort_nm'], speed_limit_rad_s=j.get('velocity_rad_s'),
                 reflected_inertia_kg_m2=(armature or {}).get(j['name']),
                 not_stated_json=json.dumps({'hold_torque_nm': 'the file gives one torque limit and does not say whether it is a '
                                                               'peak or can be held: taken as held, the high side',
                                             'mass_kg': 'in the link masses'}),
                 status='published', basis=basis, is_prior=True, provenance_id='mpl-11') for j in joints]


def _whole(d):
    """the plans kept here were found before units were weighed whole: the bare weight stays, the whole one by the rule of unit_adds_kg (0.62 kg + 0.33 a motor)"""
    return dict(d, bare_mass_kg=d['mass_kg'], mass_kg=round(d['mass_kg'] + 0.62 + 0.33 * d['motors_per_unit'], 4), is_prior=True, provenance_id='mpl-10', notes=((d.get('notes') or '') + ' found with bare weights on the arm unless its basis says WHOLE units').strip())


SEED_JOINT_DRIVES = [_whole(d) for d in _PLAN_DRIVES] + _published(
    'openarm-published', 'mecharm-openarm-v2-with-hand', _OPENARM_JOINTS, None,
    'joint limits of enactic/openarm_description (Apache-2.0)')
for _a in _ARMS:
    if all(j['effort_nm'] for j in _a['joints']):
        SEED_JOINT_DRIVES += _published(_a['name'][8:] + '-published', _a['name'], _a['joints'], _a['armature'],
                                        'force limits and rotor inertias of %s, %s (%s)' % (
                                            _a['source']['repo'], _a['source']['files'], _a['source']['licence']))


def _part(part, what, is_open, licence, basis):
    return dict(part=part, what=what, open=is_open, licence=licence, basis=basis)


def _own_parts():
    return [_part('structure', 'OpenArm 2.0 links and joints', 'yes', 'Apache-2.0 / CERN-OHL-S-2.0', 'OPENARM_SOURCE; the '
                  'maker\'s hardware repository'),
            _part('hand motor', 'Damiao DM4310, bought, in the maker\'s gripper', 'no', '', 'NOT ALLOWED (Dustin 2027-01-01: only our own fully open motors, nowhere a closed one): a unit of ours for the gripper is owed'),
            _part('motors', 'our axial reluctance motor srx6-srm-axial-torque-s1', 'yes', 'ours', 'motors module; SIMULATED, '
                  'none built'),
            _part('gears', 'planetary stages of mech_gearbox', 'yes', 'ours', 'teeth from rows; none made'),
            _part('encoder', 'where the sensor sits and which it is', 'unknown', '', 'not designed for these units'),
            _part('motor driver', 'the electronics that switch the windings', 'unknown', '', 'not designed'),
            _part('mounting', 'how a unit sits in OpenArm\'s links', 'unknown', '', 'not designed; room at joints 3, 5 and 7 '
                  'not checked')]


def _maker_parts(structure, licence, motor, motor_open, motor_basis, driver, driver_open, driver_basis):
    return [_part('structure', structure, 'yes', licence, 'the maker\'s repository'),
            _part('motors', motor, motor_open, '', motor_basis), _part('motor driver', driver, driver_open, '', driver_basis)]


_INSIDE = 'a bought servo: its inside is not published'
_SURVEY = 'suite plan ROBOT_ARM_STANDARDS (2026-12-12)'


def _w(what, link, at, kg):
    return dict(what=what, link=link, at_m=at, mass_kg=kg)


#: the bought motors in the maker's link masses, gone where our drives or plain parts stand (weights: their makers')
_NO_MOTORS = [_w('bought motor of joint 2, gone', 'link1', [0, -.06, 0], -.896), _w('bought motor of joint 3, gone', 'link2', [0, 0, -.066], -.362), _w('bought motor of joint 4, gone', 'link3', [0, 0, -.15], -.362),
              _w('bought motor of joint 5, gone', 'link4', [0, 0, -.07], -.3), _w('bought motor of joint 6, gone', 'link5', [0, 0, -.12], -.3), _w('bought motor of joint 7, gone', 'link6', [0, 0, 0], -.3)]
_ROD_ARM = _NO_MOTORS + [_w('our upper arm less the maker\'s pieces, with screws', 'link3', [0, 0, -.05], .83), _w('our forearm less the maker\'s pieces, with screws', 'link4', [0, 0, -.1], .335), _w('two rods and cranks', 'link4', [0, 0, -.155], .12),
                         _w('wrist block, shaft, bushes less the maker\'s joint 7 pieces', 'link5', [0, 0, -.12], .15)]


def _arm_build(name, display, purpose, arm_ref, drives_ref, kind, parts, basis, notes='', fixed=(), stated=None):
    return dict(name=name, display_name=display, purpose=purpose, arm_ref=arm_ref, drives_ref=drives_ref, drives_kind=kind,
                fixed_joints_json=json.dumps({j: 0.0 for j in fixed}), stated_json=json.dumps(stated or {}),
                swaps_json=json.dumps(_ROD_ARM if name == 'arm-openarm-a-rods' else _NO_MOTORS if kind == 'own' else []),
                open_parts_json=json.dumps(parts), basis=basis,
                is_prior=True, provenance_id='mpl-11', notes=notes)


_OA = 'mecharm-openarm-v2-with-hand'
SEED_ARM_BUILDS = [
    _arm_build('arm-openarm-a-general', 'OpenArm, own drives, four joints, general moves', 'every driven joint to 1.3 rad/s in '
               '1.5 s with 1 kg', _OA, 'openarm-a-general', 'own', _own_parts(), 'mech-arm-drive-plan, task mat-assembly-move',
               'Joints 3, 5 and 7 are rigid: a step that turns them needs another build.', ('joint3', 'joint5', 'joint7')),
    _arm_build('arm-openarm-a-rods', 'OpenArm, own drives, four joints, no long cords', 'every driven joint to 1.3 rad/s in 2.0 s with 1 kg', _OA, 'openarm-a-rods', 'own', _own_parts(), 'mech-arm-drive-plan, task '
               'mat-assembly-move-gentle; joint seats by mech-joint-seat, wrist by mech-rod-pair', 'The build being designed for making (2026-12-31): joint 1 behind its plate, joint 2 on the shoulder, joint 4 at the elbow, joint 6 on the '
               'back of the forearm. Joints 3, 5 and 7 are rigid, so its hand points straight down only in one plane: it wants a rail along joint 1\'s axis.', ('joint3', 'joint5', 'joint7')),
    _arm_build('arm-openarm-b-dock', 'OpenArm, own drives, four joints, docked screwdriving', 'the screwdriver task at the dock, '
               '1.5 s moves', _OA, 'openarm-b-dock', 'own', _own_parts(), 'mech-arm-drive-plan, task '
               'mat-openarm-driver-dock-1p5s-smooth', 'The lightest own-drive build; joints 3, 5 and 7 are rigid.',
               ('joint3', 'joint5', 'joint7')),
    _arm_build('arm-openarm-b7-dock', 'OpenArm, own drives, all seven joints, docked screwdriving', 'the screwdriver task at the '
               'dock, 1.5 s moves, any wrist direction', _OA, 'openarm-b7-dock', 'own', _own_parts(), 'mech-arm-drive-plan, '
               'task mat-openarm-driver-dock-1p5s-smooth'),
    _arm_build('arm-openarm-published', 'OpenArm 2.0 as its maker builds it', 'general two-handed work', _OA,
               'openarm-published', 'as-published', _maker_parts('OpenArm 2.0', 'Apache-2.0 / CERN-OHL-S-2.0', 'Damiao geared '
               'motors', 'no', _SURVEY + ': bought actuators', 'inside the actuators', 'no', _INSIDE), 'the maker\'s model files',
               stated=dict(payload_kg=4.1, payload_for_s=60, basis='docs.openarm.dev v2.0: nominal payload 4.1 kg, held for 1 '
                           'minute in the worst posture: not a continuous figure')),
    _arm_build('arm-parol6-published', 'PAROL6 as its maker builds it', 'desktop pick, place and light machine tending',
               'mecharm-parol6', 'parol6-published', 'as-published', _maker_parts('PAROL6', 'CERN-OHL-S-2.0', 'NEMA stepper '
               'motors with printed and bought reducers', 'no', _SURVEY + ': bought stepper motors', 'PAROL6 control board',
               'yes', 'firmware GPL-3.0, board under the hardware licence (repository README)'), 'the maker\'s model file',
               stated=dict(payload_kg=0.5, reach_m=0.408, basis='PAROL6-Desktop-robot-arm README: 0.5 to 1 kg, reach 408 mm; '
                           'the lower payload taken')),
    _arm_build('arm-so-arm-102-published', 'SO-ARM-102 as its maker builds it', 'light table-top handling, 300 g rated by its '
               'maker', 'mecharm-so-arm-102', 'so-arm-102-published', 'as-published', _maker_parts('SO-ARM-102',
               'CERN-OHL-P-2.0', 'Feetech STS servos', 'no', _INSIDE, 'inside the servos', 'no', _INSIDE), 'the maker\'s model '
               'file; rated payload from its README', stated=dict(payload_kg=0.3, reach_m=0.483, basis='README: rated payload 300 g, '
               'horizontal reach 483 mm')),
    _arm_build('arm-so-101-published', 'SO-101 as its maker builds it', 'light table-top handling and teaching',
               'mecharm-so-101', '', 'as-published', _maker_parts('SO-101', 'Apache-2.0', 'Feetech STS servos', 'no', _INSIDE,
               'inside the servos', 'no', _INSIDE), 'the maker\'s model file, which states no joint torque'),
    _arm_build('arm-openmanipulator-x-published', 'OpenMANIPULATOR-X as its maker builds it', 'light table-top handling, planar '
               'reach', 'mecharm-openmanipulator-x', '', 'as-published', _maker_parts('OpenMANIPULATOR-X (simulation meshes)',
               'Apache-2.0', 'Dynamixel XM430 servos', 'no', _INSIDE, 'inside the servos', 'no', _INSIDE), 'the maker\'s model '
               'file, which states no joint torque', stated=dict(payload_kg=0.5, reach_m=0.380, basis='ROBOTIS e-manual: payload '
               '500 g, reach 380 mm'))]


def _knob(default, meaning, basis):
    return {'default': default, 'meaning': meaning, 'basis': basis}


SEED_SAMPLINGS = [
    dict(name='mechsample-halton-corners', label='Even spread through the joint ranges, plus every corner',
         description='A low-discrepancy set of poses through the whole range of every joint, and every combination '
                     'of joint limits. Few enough poses to solve a cord path at each.',
         poses_ref='mech_pulleys.custom.arm_samples:poses_halton',
         parameters_json=json.dumps({
             'count': _knob(512, 'poses inside the ranges', 'KNOB: enough to find the worst weight torque of the '
                                                            'seeded arm within a few percent of the full grid'),
             'corners': _knob(True, 'add every combination of joint limits', 'loads and cord wraps are most extreme '
                                                                             'at the limits'),
             'bases': _knob([2, 3, 5, 7, 11, 13, 17, 19, 23, 29], 'one prime base per joint',
                            'the Halton sequence (J. H. Halton 1960); the first primes')}),
         is_default=True, basis='deterministic: the same arm and knobs give the same poses', is_prior=True,
         provenance_id=PROV),
    dict(name='mechsample-grid', label='Full grid between the limits',
         description='Every combination of evenly spaced angles per joint, limits included. Grows as levels to the '
                     'power of the joint count: 5 levels on 7 joints is 78125 poses.',
         poses_ref='mech_pulleys.custom.arm_samples:poses_grid',
         parameters_json=json.dumps({'levels': _knob(5, 'angles per joint', 'KNOB: limits, middle and quarter '
                                                                            'points')}),
         is_default=False, basis='deterministic', is_prior=True, provenance_id=PROV),
]

_RAD = 0.017453292519943295
SEED_ROUTINGS = [dict(
    name='mpr-full-turn', label='Eyelets through twists, a whole turn round an idler at bends',
    description="Walking from the base to the driven joint: at a joint whose axis lies along the arm (a twist) both "
                "cords pass close to the axis through an eyelet each side; at a joint whose axis lies across the arm "
                "(a bend) each cord goes a whole turn round its own idler on the joint's axis, one each way round, "
                "so bending lengthens one cord exactly as it shortens the other and neither can leave its idler. "
                "The driven joint carries a pulley with both cords fixed to its rim; one drum per cord on the base, "
                "on one shaft.",
    route_ref='mech_pulleys.custom.pulley_system:route_full_turn',
    parameters_json=json.dumps({
        'idler_radius_mm': _knob(15.0, 'radius of every idler on a bend joint',
                                 'KNOB: no cord bend-radius limit is held yet; to be set by the cord'),
        'idler_turns': _knob(1, 'whole turns each cord makes round an idler',
                             'one turn keeps the cord on over a bend of nearly half a turn each way'),
        'joint_pulley_radius_mm': _knob(25.0, "radius of the pulley on the driven joint: the cords' lever",
                                        'KNOB: larger lowers the cord tension and raises the drum turns'),
        'drum_radius_mm': _knob(20.0, 'radius of the drums at the base', 'KNOB'),
        'drum_setback_mm': _knob(60.0, 'how far before the first joint the drums sit', 'KNOB'),
        'cord_offset_mm': _knob(3.0, 'half the distance the two cords are held apart',
                                'KNOB: room for two cords and two idlers side by side'),
        'lane_offset_mm': _knob(0.0, 'how far this drive\'s pulleys are moved along the joint axes they sit on, so '
                                     'that two drives can share an axis side by side', 'KNOB: 0 = centred'),
        'pulley_width_mm': _knob(5.0, 'width of every idler, drum and joint pulley along its axis',
                                 'KNOB: under the 6 mm the two cords of a drive are held apart'),
        'guide_setback_mm': _knob(15.0, 'how far each eyelet sits from a twist joint', 'KNOB'),
        'twist_angle_deg': _knob(30.0, "a joint whose axis is within this of the arm's run is a twist", 'KNOB')}),
    limits_json=json.dumps({'wrap_min_rad': 30 * _RAD, 'wrap_max_rad': 690 * _RAD, 'fleet_max_rad': 2 * _RAD,
                            'basis': "KNOBS, provisional: at least 30 degrees of cord on an idler, under two full "
                                     "turns, and no more than 2 degrees out of a pulley's plane. No open source for a "
                                     "fleet angle limit of small cord pulleys is held yet"}),
    tensioner_json=json.dumps({'travel_mm': 4.0, 'pretension_n': 20.0,
                               'basis': 'KNOBS, provisional: a sprung idler with 4 mm of travel holding 20 N in the '
                                        'slack cord; neither is designed'}),
    search_json=json.dumps({
        'candidates': {'joint_pulley_radius_mm': [20.0, 25.0, 30.0, 40.0], 'idler_radius_mm': [9.0, 12.0, 15.0]},
        'rank': ['load_share_on_passed_joints', 'tension_at_peak_n', 'drum_turns'],
        'screen': {'count': 24, 'corners': True},
        'basis': 'KNOBS: the sizes tried and what is preferred among the valid ones, in order (smaller is better '
                 'for each). Every size tried is screened on fewer poses first; the valid ones are checked at all'}),
    driven_kind='bend',
    serves="a driven joint whose axis lies across the arm (a bend) and that is not the first joint; a driven twist "
           "is served by mpr-quarter-turn-twist",
    status='built', is_default=True,
    not_modelled_json=json.dumps(['cord thickness, stiffness and stretch', 'cord strength (our own tension tests)',
                                  'friction at eyelets and idlers',
                                  'cords touching links, each other or the idlers of other cord drives sharing a joint',
                                  'the eyelets as real parts (a point here)', 'the tensioner as a part',
                                  'motion: inertia and cord dynamics']),
    basis='mech_pulleys.custom.cord_path (taut path) and pulley_system (levers by small differences)',
    is_prior=True, provenance_id=PROV,
    _converge=('description', 'parameters_json', 'limits_json', 'tensioner_json', 'search_json', 'driven_kind',
               'serves', 'not_modelled_json'))]

_FULL = SEED_ROUTINGS[0]
SEED_ROUTINGS.append(dict(
    _FULL, name='mpr-quarter-turn-twist', label='A quarter turn onto the rim of a twist joint\'s pulley',
    description="For a driven joint whose axis lies along the arm (a twist): each cord, arriving along the arm, is "
                "turned a quarter turn by a redirect idler on the near link and runs onto the rim of the joint's "
                "pulley across the arm, one cord each way round. The redirect idler stands in the plane that touches "
                "the rim; an eyelet before it sits where that plane crosses the plane of the last bend idler. Up to "
                "the driven joint the cords pass as in mpr-full-turn.",
    route_ref='mech_pulleys.custom.pulley_system:route_quarter_turn_twist',
    parameters_json=json.dumps(dict(json.loads(_FULL['parameters_json']), **{
        'redirect_radius_mm': _knob(10.0, 'radius of the two redirect idlers', 'KNOB: no cord bend-radius limit is '
                                                                             'held yet'),
        'redirect_distance_mm': _knob(30.0, 'how far each redirect idler stands from where its cord meets the rim',
                                      'KNOB: room for the idler beside the pulley')})),
    search_json=json.dumps(dict(json.loads(_FULL['search_json']), candidates={
        'joint_pulley_radius_mm': [20.0, 25.0, 30.0], 'idler_radius_mm': [9.0, 12.0, 15.0]})),
    driven_kind='twist', serves='a driven joint whose axis lies along the arm (a twist) and that is not the first joint',
    is_default=False))

_D29W = 'Dustin 2026-12-29: "the loom itself should be able to be mounted on the gantry so we do not have weight and ' \
        'threaded over a pulley system I believe with the ability to cut the wire and strip it when needed"; "it ' \
        'should be a kind of arm attachement or series of arm attachements that get composed"'
SEED_ROUTINGS.append(dict(
    _FULL, name='mpr-feed-through', label='One wire fed through the arm from the gantry to its end',
    description="A wire paid out from a spool on the gantry and led along the arm to a guide at its end, for the "
                "attachments there to place, cut and strip: one line, through an eyelet pair at every twist passed "
                "and a whole turn round an idler at every bend passed. The arm carries the wire in transit and the "
                "guides, nothing else. As the arm moves the length of wire inside it changes: the gantry side takes "
                "that up and gives it back. The arm lays the wire wherever it can reach: round a bobbin, round a jig, "
                "round an assembly itself, or from one board to another at different places in an assembly; a "
                "machine that only winds in circles is another, specialised machine (Dustin 2026-12-29).",
    route_ref='mech_pulleys.custom.wire_feed:route_feed_through',
    parameters_json=json.dumps({
        'idler_radius_mm': _knob(15.0, 'radius of the idler at every bend passed',
                                 'KNOB: to be set by the least bend radius of the stiffest wire fed'),
        'idler_turns': _knob(1, 'whole turns of the wire round each idler', 'one turn keeps the wire on at every '
                                                                            'angle of the bend; more adds friction'),
        'cord_offset_mm': _knob(0.0, 'how far the line sits from its lane', 'one line: on the lane'),
        'lane_offset_mm': _knob(0.0, 'where the line sits across the arm, from the joint axes\' middle',
                                'KNOB: beside the cord drives\' lanes when both are fitted'),
        'pulley_width_mm': _knob(5.0, 'width of an idler', 'KNOB'),
        'guide_setback_mm': _knob(45.0, 'from a twist joint to each of its two eyelets, along the axis',
                                  'the value the cord drives of this arm were found valid with (mpl-2)'),
        'feed_setback_mm': _knob(60.0, 'from the first eyelet back to the guide on the gantry', 'KNOB'),
        'twist_angle_deg': _knob(30.0, "a joint whose axis is within this of the arm's run is a twist", 'KNOB')}),
    tensioner_json=json.dumps({'travel_mm': None, 'pretension_n': None,
                               'basis': 'the take-up on the gantry is not designed: the check gives what it must take'}),
    search_json=json.dumps({'stations': [
        dict(station='spool', place='gantry', status='not designed', note='the wire\'s weight stays off the arm'),
        dict(station='feed drive', place='gantry', status='not designed',
             note='pushes or pays out; a wire that cannot be pushed has to be drawn from the end'),
        dict(station='take-up', place='gantry', status='not designed',
             note='takes up and gives back the change of length in the arm (take_up_mm of the check)'),
        dict(station='end guide', place='end of arm', status='not designed', always=True, in_series=1,
             note='an attachment (robot_mounts head), ALWAYS fitted: leads the wire while it is laid'),
        dict(station='stripper', place='end of arm', status='not designed', always=False, in_series=2,
             note='an attachment in series after the guide; works briefly at the end of guiding; only for wire '
                  'with a cover (strip_json)'),
        dict(station='cutter', place='end of arm', status='not designed', always=False, in_series=3,
             note='an attachment in series after the stripper; cuts last; how depends on the wire kind (cut_json)')],
        'sequence': ['guide the wire along its path', 'at the end of guiding, strip briefly', 'then cut'],
        'sequence_basis': 'Dustin 2026-12-29: "guide should always be there and stripper and cutter should be in '
                          'series with it, generally you guide it and then at the end of guiding it gets strip '
                          'briefly and then cut". Whether the cut falls inside the stripped length (so the laid end '
                          'and the next start are both bare) is not ruled'}),
    driven_kind='feed', serves='a wire led past any number of joints from the base; it drives none', is_default=False,
    not_modelled_json=json.dumps(['friction round the idlers and through the eyelets (what pull the feed needs)',
                                  'stiffness of the wire (a stiff wire does not lie taut round an idler)',
                                  'the eyelets\' own radius', 'the line against the cord drives and the links',
                                  'the spool, feed drive, take-up, cutter and stripper themselves',
                                  'twisting of the wire as the twist joints turn']),
    basis=_D29W, provenance_id='mpl-7'))


def _wire(name, label, text, carries, core, cover, status, source, **kw):
    return dict(dict(name=name, label=label, description=text, carries_json=json.dumps(carries), core=core, cover=cover,
                     resistivity_ohm_m=None, density_kg_m3=None, min_bend_radius_per_diameter=None,
                     working_pull_n_per_mm2=None, max_twist_rad_per_m=None, friction_on_guide=None, cut_json='{}', strip_json=json.dumps({'needed': bool(cover)}),
                     source_json=json.dumps(source), status=status, is_prior=True, provenance_id='mpl-7'), **kw)


_NONE = {'what': 'no measured or cited figures held yet'}
_N4 = 'NASA-STD-8739.4A with Change 3 (2016), Crimping, Interconnecting Cables, Harnesses, and Wiring; a work of ' \
      'the US Government (public domain)'
_N5 = 'NASA-STD-8739.5A with Change 2 (2015), Fiber Optic Terminations, Cable Assemblies, and Installation; a work ' \
      'of the US Government (public domain)'
_EEE = 'EEE-INST-002 (NASA/TP-2003-212242), section W1 Wire and Cable; a work of the US Government (public domain)'
SEED_WIRE_KINDS = [
    _wire('mwk-copper-bare', 'Bare annealed copper wire', 'A solid round copper strand with no cover.',
          ['power', 'signal'], 'annealed copper', '', 'partly',
          {'resistivity_density': 'International Annealed Copper Standard (1913), 100 % IACS at 20 C',
           'not_stated': 'least bend radius, working pull'},
          resistivity_ohm_m=1.7241e-8, density_kg_m3=8890.0),
    _wire('mwk-copper-enamelled', 'Enamelled copper winding wire',
          'A solid copper strand with a thin enamel coat: the wire coils are wound from. The coat is the insulation '
          'and must not be scraped by a guide; ends are stripped to join.', ['power'], 'annealed copper', 'enamel',
          'partly',
          {'resistivity_density': 'IACS, the copper strand alone',
           'bend': {'document': _EEE, 'where': 'Table 2B, note 3 (elongation and mandrel test), AWG 14-30',
                    'statement': 'the coat must not crack wound in close turns on a mandrel of 3 x the wire\'s '
                                 'diameter after a sudden jerk to 20 % elongation: a bend RADIUS of 1.5 diameters',
                    'why_estimate': 'an acceptance test of the coat, bent once; not a limit for running over a '
                                    'guide again and again, and for AWG 14-30 only (AWG 10-13: mandrel 5 x)',
                    'replace_with': 'our own test of the wire we buy over the idlers it runs on'},
           'not_stated': 'working pull (winding tension), friction on a guide, how the coat is stripped'},
          resistivity_ohm_m=1.7241e-8, density_kg_m3=8890.0, min_bend_radius_per_diameter=1.5),
    _wire('mwk-copper-insulated', 'Copper wire in a plastic cover',
          'Hook-up wire: copper strands in a sleeve that is stripped at the ends.', ['power', 'signal'],
          'annealed copper, stranded or solid', 'plastic sleeve (kind not chosen)', 'partly',
          {'bend': {'document': _N4, 'where': 'Table 7-1, Bend Radii for Completed Interconnecting Cable or Harness',
                    'statement': 'overall harness with AWG 10 or smaller, no coaxial cable: minimum 3 x outside '
                                 'diameter, optimum 10 x; polyimide (Kapton) insulated: minimum 10 x, optimum 15 x',
                    'why_estimate': 'a limit for wire as INSTALLED, bent once and left; the row holds the minimum '
                                    'for wire that is not polyimide insulated', 'replace_with': 'a flex-life test '
                                    'of the wire we use over the idlers it runs on'},
           'strip': {'document': _N4, 'where': '6.2.3 a; 10.1.1 d, e; 10.1.3',
                     'statement': 'precision mechanical tools or thermal strippers; the conductor not nicked, cut '
                                  'or scraped to the point that base metal is exposed; insulation irregularity '
                                  'acceptable up to 1/4 of the wire\'s outside diameter'},
           'twist': {'document': _N4, 'where': '7.2.17', 'statement': 'winding shall prevent the introduction of '
                     'residual twist into individual conductors: no figure, so a swivel is needed where the arm\'s '
                     'twist joints would twist the wire'},
           'not_stated': 'working pull, friction on a guide, a twist figure'},
          min_bend_radius_per_diameter=3.0,
          strip_json=json.dumps({'needed': True, 'method': 'precision mechanical or thermal stripper',
                                 'limit': 'no base metal exposed by a nick, cut or scrape; insulation damage up to '
                                          '1/4 of the outside diameter'})),
    _wire('mwk-glass-fibre', 'Glass fibre', 'A glass strand or roving: carries light or tension, no current. Brittle '
          'in a tight bend.', ['light', 'tension'], 'glass', '', 'partly',
          {'bend': {'document': _N5, 'where': '12.2.4',
                    'statement': 'a bend radius of not less than 10 times the cable diameter is recommended for '
                                 'long term bend radius',
                    'why_estimate': 'stated for a fibre CABLE (fibre in its jacket), long term; a bare fibre or '
                                    'roving and the short-term radius are not stated',
                    'replace_with': 'the maker\'s figure for the fibre used, or our own bend test'},
           'not_stated': 'working pull, friction on a guide, twist, how it is cut'},
          min_bend_radius_per_diameter=10.0),
    _wire('mwk-cnt-rope', 'Carbon nanotube woven rope', 'A rope of carbon nanotube yarns: tension, and current if '
          'the yarn conducts.', ['tension', 'power'], 'carbon nanotube yarn', '', 'not-characterised',
          dict(_NONE, rule='capacity of a tension member only from our own tests (D-mas-20)',
               seen='electrical conductivity of CNT yarns by how they are spun, 462 to 70,659 S/cm (Watanabe et al., '
                    'Nanomaterials 12(4):593, 2022, CC BY 4.0, Table 1, as reported by a reader, not re-read): a '
                    '150-fold spread, so no one figure is held')),
]

SEED_WIRE_STATIONS = [
    dict(name='mws-spool-flanged', label='A flanged spool on the gantry', station='spool',
         description='The wire wound level on a core between two flanges, resting on the gantry: how much wire it '
                     'holds, what that weighs, and whether its core is wide enough for the wire.',
         model_ref='mech_pulleys.custom.wire_feed:spool_flanged',
         parameters_json=json.dumps({
             'core_d_mm': _knob(30.0, 'diameter of the core', 'KNOB, PROVISIONAL: a spool is not chosen'),
             'flange_d_mm': _knob(80.0, 'diameter of the flanges', 'KNOB, PROVISIONAL'),
             'width_mm': _knob(40.0, 'winding width between the flanges', 'KNOB, PROVISIONAL')}),
         status='built', is_default=True,
         not_modelled_json=json.dumps(['the spool\'s own mass and its brake', 'how the wire leaves the spool (over '
                                       'the flange or unrolled)', 'a wire wound closer than side by side']),
         basis=_D29W, is_prior=True, provenance_id='mpl-8'),
    dict(name='mws-take-up-dancer', label='A dancer between spool and arm', station='take-up',
         description='The wire runs to and fro between fixed pulleys and a moving block; the block rises and falls '
                     'as the arm takes wire in and gives it back, and its weight or spring holds the wire taut.',
         model_ref='mech_pulleys.custom.wire_feed:take_up_dancer',
         parameters_json=json.dumps({
             'falls': _knob(2, 'lengths of wire the moving block hangs in', 'KNOB: one moving pulley'),
             'travel_margin': _knob(1.2, 'travel provided over travel needed', 'KNOB, PROVISIONAL'),
             'pulley_radius_mm': _knob(15.0, 'radius of the dancer\'s pulleys', 'KNOB: as the idlers on the arm')}),
         status='built', is_default=True,
         not_modelled_json=json.dumps(['the tension it holds (weight or spring)', 'its speed against the arm\'s',
                                       'its frame']),
         basis=_D29W, is_prior=True, provenance_id='mpl-8'),
    dict(name='mws-feed-pinch', label='A pinch-roller feed drive', station='feed drive',
         description='Two rollers gripping the wire and paying it out. A limp wire cannot be pushed through the arm: '
                     'the feed lets wire go at the rate the end of the arm draws it, against the dancer.',
         model_ref='', parameters_json='{}', status='proposed', is_default=True,
         not_modelled_json=json.dumps(['all of it: needs the friction of each wire kind on the rollers and the '
                                       'pull at the end']),
         basis=_D29W, is_prior=True, provenance_id='mpl-8'),
]

SEED_BAY_LAYOUTS = [dict(
    name='mdb-shoulder-direct', label='Shoulder units direct, the rest by cord from behind the shoulder',
    description="For an arm whose first joint is a twist and second a bend. On the gantry behind the arm: the first "
                "joint's unit, lying along the joint's axis but above it, turning the joint through a final gear pair "
                "onto a hollow joint shaft, so the axis stays free for the cords; and the cord units, lying across "
                "the arm with their drums at the middle, one reaching out each side, or a cord drive as two equal "
                "units either side of its drums, one drive behind another. Riding on the first link: the "
                "second joint's drive as two equal units, one each side of the joint, balanced about the first "
                "joint's axis. Paired units are ONE part used twice: the second is the first turned end for end, "
                "running the other way, so a unit used in a pair must have a mounting that is the same seen from "
                "either side of its shaft; with two units on the first joint as well, one unit design serves both "
                "shoulder joints.",
    layout_ref='mech_pulleys.custom.drive_bay:bay_shoulder_direct',
    parameters_json=json.dumps({
        'box_clearance_mm': _knob(10.0, 'least gap between two units, and between a unit and the swept disc', 'KNOB'),
        'drum_to_box_mm': _knob(10.0, 'from the outer drum of a cord unit to the end of its box', 'KNOB: room for a '
                                                                                                'bearing on the stub'),
        'cord_to_shaft_mm': _knob(3.0, 'least gap between a cord and a shaft it passes', 'KNOB: the cord\'s own '
                                                                                         'thickness and its sway; no cord chosen yet'),
        'joint1_front_gap_mm': _knob(20.0, "from the first joint to the front of its unit", 'KNOB: the final gear '
                                                                                         'pair and a bearing; not designed'),
        'joint2_half_gap_mm': _knob(30.0, 'from the middle of the second joint to the shaft end of each half',
                                    'KNOB: half the width of the link, the cord idlers and a flange; not designed'),
        'twist_angle_deg': _knob(30.0, "a joint whose axis is within this of the arm's run is a twist", 'KNOB')}),
    status='built', is_default=True,
    not_modelled_json=json.dumps(['the gantry and the frames the units stand in', 'bearings, the hollow joint shaft and '
                                  'the final gear pair of the first joint', 'the joint structure between the two halves',
                                  'drivers and wiring (one driver per motor)', "the arm's own links against the units",
                                  'cooling of units standing near each other', 'the riding units\' inertia in the first '
                                  'joint\'s duty (statics only): reported, not judged']),
    basis='Dustin 2026-12-29: shoulder joints stay directly mounted; the second joint split into two balanced halves; '
          'everything else on one gantry assembly',
    is_prior=True, provenance_id='mpl-3')]


def _axis(name, label, text, level, values, drags, status, basis):
    return dict(name=name, label=label, description=text, level=level, values_json=json.dumps(values),
                drags_json=json.dumps([dict(redo=a, why=b) for a, b in drags]), status=status, basis=basis,
                is_prior=True, provenance_id='mpl-5')


_D29 = 'Dustin 2026-12-29: "By having paired and single-box variants and joint-mounted vs gantry-mounted-pulley ' \
       'variants, we can start trying to narrow down ways we can optimize our arms per scenario"'
_UNITS = ('motors-own-drive-unit-solve of every unit touched', 'each unit is sized for its own duty')
_BAY = ('mech-drive-bay', 'the units\' sizes and places change the room they take and what swings')
SEED_VARIATION_AXES = [
    _axis('mva-joint-mounting', 'Where a joint\'s drive sits',
          'On the base beside the joint, in the joint carried by the arm, or away from the arm with cords carrying '
          'the motion. In the joint the unit\'s weight loads every joint before it; by cord its weight is off the arm '
          'but its cords load the bends they pass and need a routing that stays valid at every pose.', 'joint',
          [dict(value='on-base', meaning='the joint rests on the base or gantry, which carries the unit',
                rides_on_arm=False, request_mounting='mdm-joint-on-base'),
           dict(value='on-joint', meaning='the unit is in the joint, riding on the link before it',
                rides_on_arm=True, request_mounting='mdm-joint-mounted'),
           dict(value='by-cord', meaning='the unit is on the gantry; two cords run to a pulley on the joint',
                rides_on_arm=False, request_mounting='mdm-cord-connected')],
          [('mech-arm-arrangement-loads', 'a unit in a joint adds weight to every joint before it'),
           ('mech-pulley-search, mech-pulley-route, mech-pulley-fit (by-cord joints)',
            'the cords need a layout valid at every pose, and a share of their joint\'s torque lands on each bend passed'),
           ('motors-own-drive-unit-solve, from the far end of the arm to the base, with carried_loads and '
            'passed_cord_loads', 'each unit\'s mass is needed before the units of the joints that carry it'), _BAY],
          'built', _D29),
    _axis('mva-units-on-joint', 'How many equal units share a joint',
          'One unit to one side of the joint, or two equal units one each side: balanced about the joint before, '
          'each solved for half the duty, and one part used twice turned end for end.', 'joint',
          [dict(value=1, meaning='one unit'), dict(value=2, meaning='two equal units, one each side')],
          [('motors-own-drive-unit-solve with units_on_joint', 'each unit carries its share of the duty'),
           ('mech-arm-arrangement-loads (units in a joint)', 'two halves balance; one unit hangs to a side'), _BAY],
          'built', _D29 + '; "Split into two balanced halves"'),
    _axis('mva-motors-per-unit', 'How many motors a unit gangs',
          'Identical motors on one shaft. More motors hold more torque and make the unit longer and heavier; end '
          'units of a gang cool better than middle ones, so two gangs of two hold more than one gang of four.', 'unit',
          dict(**{'from': 1, 'to': 12, 'unit': 'motors', 'basis': 'gangs simulated so far'}),
          [_UNITS, ('mech-arm-arrangement-loads (units in a joint)', 'the unit\'s mass changes'), _BAY],
          'built', 'Dustin 2026-12-17 (ganging as peer production), 2026-12-29 ("Instead of 5 motor 6 may be more '
                   'balancable?")'),
    _axis('mva-box-sharing', 'Which joints share one box design',
          'One unit design used on several joints, sized for the heaviest of them, instead of one design per joint: '
          'fewer different parts to make against some unused capacity. A cord-driven joint can be fitted to a shared '
          'box by its drum radius.', 'arm',
          [dict(value='per-joint', meaning='every joint its own design'),
           dict(value='shared', meaning='joints of like duty use one design')],
          [('motors-own-drive-unit-solve of the shared box at every joint it serves',
            'the box is sized by the heaviest duty and must still reach the speed of the fastest'),
           ('mech-pulley-route (by-cord joints, with the drum radius chosen)', 'the drum radius fits the joint to the box'),
           _BAY], 'built',
          'Dustin 2026-12-29: "use the same 2 6-sided motor boxes on both of those joints ... so we don\'t have to be '
          'making as many different variations"'),
    _axis('mva-drum-ratio', 'Drum turns per joint turn of a cord drive',
          'The joint pulley radius over the drum radius: the gear the cord itself gives. A larger drum asks more '
          'torque and less speed of the unit.', 'joint',
          dict(**{'from': 1.0, 'to': 2.0, 'unit': 'drum turns per joint turn', 'basis': 'values tried so far'}),
          [('mech-pulley-route', 'drum turns and the cord\'s path to its eyelet change'), _UNITS, _BAY], 'built',
          'mpl-4: the wrist fitted to the elbow\'s box by a 32 mm drum'),
    _axis('mva-payload', 'What the arm carries at its tip',
          'The load at the tip and the hand\'s own mass. A MechArmTask row turns it, with the joint speeds asked, '
          'into the duty of every joint; without a task a unit is solved for the fitted actuator\'s rating.', 'arm',
          dict(**{'from': 0.0, 'to': 2.0, 'unit': 'kg', 'basis': 'values sampled so far'}),
          [('mech-arm-samples', 'the weight torque on every joint'),
           ('mech-arm-task-duty, then motors-own-drive-unit-solve with duty',
            'a lighter or heavier task asks less or more of every unit')], 'built',
          'Dustin 2026-12-29: "modulating these arms in terms of size and motors and capability to suit particular needs"'),
    _axis('mva-attachment', 'What is fitted at the end of the arm',
          'The tool the arm works with: a gripper, a screwdriver, a low-power alignment laser, others assembly needs. '
          'Each counts by its WEIGHT (mass and where its mass centre sits), by the ELECTRICITY it needs (voltage, '
          'continuous and peak power, the conductors that must run the length of the arm) and by what it pushes '
          'back into the arm while working (a screwdriver\'s tightening torque and push).', 'arm',
          dict(**{'from': None, 'to': None, 'unit': 'attachment rows', 'basis': 'none held yet: who owns the rows '
                                                                               '(robot model or mech) is being agreed with isle'}),
          [('mech-arm-samples / an outside sample set with the attachment on the last link (NOT BUILT: the tip load '
            'is one mass at one point today)', 'its weight loads every joint'),
           ('reaction loads at working poses (NOT BUILT)', 'working tools push back'),
           ('a supply budget per arm: drive units plus attachment, and the harness through the arm (NOT BUILT)',
            'the gantry feeds both, and the conductors add mass and must pass the twist joints'),
           ('everything mva-payload drags', 'an attachment is a payload with a shape and a plug')], 'proposed',
          'Dustin 2026-12-29: "We should also be counting weight and power in electricity needed per attachment as '
          'well, since some will have screwdrivers, others may have low power alignment lasers attached, among other '
          'attachements needed for assembly, discuss this with isle"'),
    _axis('mva-arm-size', 'The arm\'s size: link lengths and reach',
          'The same chain of joints with longer or shorter links. Weight torques grow with length, link masses with '
          'it, and every cord route and bay follows.', 'arm',
          dict(**{'from': None, 'to': None, 'unit': 'scale of the link lengths', 'basis': 'not tried'}),
          [('a scaled MechArmDefinition (NOT BUILT: link mass against length needs a link model)', 'the arm itself'),
           ('everything above, in the order of mva-joint-mounting', 'every load and route follows the lengths')],
          'proposed',
          'Dustin 2026-12-29: "modulating these arms in terms of size and motors and capability to suit particular needs"'),
    _axis('mva-motor-and-supply', 'Which motor design and supply voltage the units use',
          'The motor the gangs are made of and the voltage step of our own driver. Each pair needs its own gang '
          'simulation before any unit can be solved from it.', 'arm',
          [dict(value='srx6-srm-axial-torque-s1 @ 36 V', meaning='the only pair simulated as a spaced gang so far')],
          [('the gang simulation of the motor at that voltage (over an hour)', 'the torque a gang holds comes from it'),
           ('everything above', 'every unit is made of it')], 'partly', 'the srx voltage ladder; 48 V not started'),
]


SEED_SUPPLY_RULES = [dict(
    name='msr-drives-attachment-harness', label='Drive units, attachment and the harness along the arm',
    description='Counts what an arm draws: every drive unit between the least it must draw at its rated point and the '
                'most its gang can take continuously, the attachment as its own row states it, and a supply pair '
                'along the arm to every unit that rides on it and to the attachment, each sized by current density '
                'and by voltage drop, whichever asks more copper.',
    model_ref='mech_pulleys.custom.arm_supply:count_supply',
    parameters_json=json.dumps({
        'supply_v': _knob(36.0, 'the supply the drive units run on', 'the voltage the units were solved at; no bus '
                                                                     'limit is stated on the control side (isle 2026-12-29)'),
        'current_density_a_mm2': _knob(4.0, 'most current per copper area in a harness conductor',
                                       'KNOB, PROVISIONAL. For scale: EEE-INST-002 (NASA/TP-2003-212242, public '
                                       'domain) Table 4A derates BUNDLED 200 C-rated wire in vacuum at 70 C ambient '
                                       'to 3.7 A for AWG 20 and 16.5 A for AWG 10, about 7 and 3 A/mm2; that lets '
                                       'the conductor run far hotter than our printed parts stand, so it is a '
                                       'ceiling, not our figure. Replace by a heat check of the bundled harness '
                                       'against the parts it lies on (thermal_schematics)'),
        'voltage_drop_share': _knob(0.02, 'share of the supply that may be lost along a pair, out and back',
                                    'KNOB, PROVISIONAL'),
        'harness_slack': _knob(1.3, 'harness length over the straight way along the arm', 'KNOB, PROVISIONAL: loops at the '
                                                                                    'joints; no harness is laid out'),
        'copper_resistivity_ohm_m': _knob(1.7241e-8, 'annealed copper at 20 C', 'the International Annealed Copper '
                                          'Standard (1913), 100 % IACS; replace by the conductor material row'),
        'copper_density_kg_m3': _knob(8890.0, 'annealed copper', 'the International Annealed Copper Standard: '
                                                                 '8.89 g/cm3; replace by the conductor material row')}),
    status='built', is_default=True,
    not_modelled_json=json.dumps(['peak draw of the drive units', 'driver loss and where the drivers sit (phase '
                                  'conductors instead of a supply pair if they are off the arm)', 'signal and sensor '
                                  'lines of the drive units', 'insulation and sleeve mass', 'heating of the bundled harness',
                                  'how the harness passes the twist joints', 'the harness\'s own weight in the pose samples',
                                  'recovered energy when a joint is driven back']),
    basis='Dustin 2026-12-29: "We should also be counting weight and power in electricity needed per attachment as '
          'well"; attachment rows are robot_mounts\' (isle), this counts the harness and the supply',
    is_prior=True, provenance_id='mpl-6')]


SEED_ARM_TASKS = [dict(
    name='mat-assembly-move', label='Assembly moves: carry a part, hold it anywhere, move joint by joint',
    description='The arm carries a part and whatever is fitted at its end, may be asked to hold it at any pose '
                'without end, and moves a joint up to a set speed, reaching it in a set time. Working forces are '
                'not in it: the jig takes them (the arm lets go while a tool works).',
    payload_kg=1.0, carried_json='[]', duty_ref='mech_pulleys.custom.arm_task:duty_hold_and_reach',
    parameters_json=json.dumps({
        'joint_speed_rad_s': _knob(1.3, 'the speed a joint is brought to',
                                   'PROVISIONAL: the fastest joint in isle\'s first timed task on the MuJoCo model '
                                   '(3 s straight-line joint moves, 2026-12-29: peak 1.26 rad/s), itself a selftest '
                                   'choice; replace by the timings of a named task'),
        'reach_time_s': _knob(1.5, 'time to reach that speed from rest',
                              'PROVISIONAL: half of a 3 s move (speed up for half, slow down for half)'),
        'peak_seconds': _knob(4.0, 'how long the peak torque is asked for',
                              'the maker\'s peak payload definition, 3 s move and 1 s hold (general.mdx), as the '
                              'drive requests hold it')}),
    status='built', is_default=True,
    not_modelled_json=json.dumps(['the links\' own turning inertia (the arm row holds masses and mass centres only)',
                                  'several joints speeding up at once and what one joint\'s motion puts on another',
                                  'friction in the joints', 'working forces at the tip', 'how often and how long: a '
                                  'heat duty needs the task\'s timed steps (the movement side\'s)']),
    basis='Dustin 2026-12-29: "modulating these arms in terms of size and motors and capability to suit particular '
          'needs"; payload 1 kg is the value the pose sets were made with',
    is_prior=True, provenance_id='mpl-9')]



def _gentler(reach_s):
    """the general task with more time to reach its speed: the arm without long cords, its brackets and joint ends weighed, keeps two motors a shoulder joint that way instead of three"""
    base = SEED_ARM_TASKS[0]
    K = json.loads(base['parameters_json'])
    K['reach_time_s'] = _knob(reach_s, 'time to reach that speed from rest', 'chosen 2026-12-31 so that two motors a shoulder joint hold every margin: a move of 1 rad takes about 2.5 s instead of 2.15')
    return dict(base, name='mat-assembly-move-gentle', label='Assembly moves, speeded up more gently (%g s)' % reach_s, parameters_json=json.dumps(K), is_default=False, provenance_id='oaf-4')


SEED_ARM_TASKS.append(_gentler(2.0))

def _measured_task(name, label, text, move_s, speeds, source):
    """a task as the movement side commands and measures it: every joint's own peak speed, reached in half a move"""
    base = SEED_ARM_TASKS[0]
    K = json.loads(base['parameters_json'])
    K['joint_speed_rad_s'] = _knob(max(speeds), 'the speed of a joint the task states none for',
                                   'the fastest joint of the task: ' + source)
    K['joint_speeds_rad_s'] = _knob({'joint%d' % (i + 1): v for i, v in enumerate(speeds)},
                                    'each joint\'s own peak speed over the task, rad/s',
                                    'MEASURED ON THE MODEL (MuJoCo, the maker\'s torque motors, not ours): ' + source)
    K['reach_time_s'] = _knob(move_s / 2.0, 'time to reach that speed from rest',
                              'a smooth move (speed zero at both ends, peak 1.5 x the average at mid-move): the peak '
                              'comes after half the move, %.3g s' % move_s)
    return dict(base, name=name, label=label, description=text, parameters_json=json.dumps(K), is_default=False,
                basis='isle 2026-12-29/30 (robot_mounts tool_task on the OpenArm v2 scene): ' + source,
                provenance_id='mpl-10')


SEED_ARM_TASKS += [
    _measured_task('mat-openarm-driver-dock-3s-smooth', 'Screwdriver task at the dock, 3 s smooth moves',
                   'Take the head from the rack, move to the dock, work with the arm let go, return; 1 kg payload '
                   'and a 0.31 kg driver; every move 3.0 s.', 3.0, [0.20, 0.12, 0.67, 0.12, 0.49, 0.06, 0.25],
                   'task openarm-driver-dock-3s-smooth, 12.08 s without lock and seat dwells (not stated)'),
    _measured_task('mat-openarm-driver-dock-1p5s-smooth', 'Screwdriver task at the dock, 1.5 s smooth moves',
                   'The same task with every move 1.5 s.', 1.5, [0.40, 0.24, 1.35, 0.18, 0.99, 0.13, 0.27],
                   'task openarm-driver-dock-1p5s-smooth, 7.80 s without lock and seat dwells (not stated)'),
    _measured_task('mat-openarm-long-reach-3s', 'Longest reaches of the shoulder, 3 s smooth moves',
                   'The envelope: joint 1 over its whole travel (4.89 rad) and joint 2 over its longest unloaded '
                   'travel (3.49 rad), each in 3.0 s; the other joints as in the 3 s dock task.', 3.0,
                   [2.50, 1.76, 0.67, 0.12, 0.49, 0.06, 0.25],
                   'long reaches of joints 1 and 2 (isle/work 235792e1 and the joint-2 runs); a corner pose pair, the '
                   'model applies no joint speed limit'),
    _measured_task('mat-openarm-long-reach-1p5s', 'Longest reaches of the shoulder, 1.5 s smooth moves',
                   'The same envelope with every move 1.5 s.', 1.5, [4.93, 3.52, 1.35, 0.18, 0.99, 0.13, 0.27],
                   'long reaches of joints 1 and 2 at 1.5 s; a corner pose pair, the model applies no joint speed '
                   'limit; the arm settled 0.003-0.005 rad off its target')]


def _worst_of(name, label, text, rows):
    """one task that covers several: per joint the fastest speed of any of them and the quickest speeding-up of any
    of them (which may come from different tasks), so the time to reach the speed is the one over the other"""
    base = SEED_ARM_TASKS[0]
    K = json.loads(base['parameters_json'])
    speeds, times = {}, {}
    for j in sorted({j for r in rows for j in json.loads(r['parameters_json'])['joint_speeds_rad_s']['default']}):
        each = [(json.loads(r['parameters_json'])['joint_speeds_rad_s']['default'][j],
                 json.loads(r['parameters_json'])['reach_time_s']['default']) for r in rows]
        speeds[j] = max(v for v, _t in each)
        times[j] = speeds[j] / max(v / t for v, t in each)
    names = ', '.join(r['name'] for r in rows)
    K['joint_speed_rad_s'] = _knob(max(speeds.values()), 'the speed of a joint the task states none for',
                                   'the fastest joint of: ' + names)
    K['joint_speeds_rad_s'] = _knob(speeds, 'each joint\'s fastest speed over the tasks covered, rad/s',
                                    'DERIVED from the task rows ' + names)
    K['joint_reach_times_s'] = _knob(times, 'each joint\'s time to reach its speed: its fastest speed over its '
                                            'quickest speeding-up in any of the tasks covered',
                                     'DERIVED from the task rows ' + names)
    K['reach_time_s'] = _knob(min(times.values()), 'time to reach the speed, for a joint none is stated for',
                              'the shortest of the joints\' own')
    return dict(base, name=name, label=label, description=text, parameters_json=json.dumps(K), is_default=False,
                basis='derived from the task rows ' + names + ': an arm sized for this row is sized for each of them',
                provenance_id='mpl-10')


SEED_ARM_TASKS += [_worst_of(
    'mat-openarm-named-tasks', 'Every named task that is within reach, as one',
    'Per joint the fastest speed and the quickest speeding-up of the dock task at 3 s and 1.5 s and of the long '
    'reaches at 3 s. The long reaches at 1.5 s are left out: no unit of up to 8 motors a joint meets them.',
    [r for r in SEED_ARM_TASKS if r['name'] in ('mat-openarm-driver-dock-3s-smooth',
                                                'mat-openarm-driver-dock-1p5s-smooth', 'mat-openarm-long-reach-3s')])]


SEED_DRIVE_PLAN_RULES = [dict(
    name='mdpr-own-srm-fewest-motors', label='Our own reluctance motor, the fewest motors that keep the margin',
    description='Every driven joint gets our own axial reluctance motor in a gang behind planetary stages. Motor '
                'counts are tried from the smallest; the first whose unit holds the asked margin at every duty '
                'point (held at rest, rated, peak) is taken. Gears are looked for in each space in turn.',
    plan_ref='mech_pulleys.custom.arm_drive_plan:plan_far_to_base',
    parameters_json=json.dumps({
        'motor_design': _knob('srx6-srm-axial-torque-s1', 'MotorDesignDefinition every unit uses',
                              'the axial torque leader of the srx-6 search (pure reluctance, no magnets); the one '
                              'the arm\'s units have been solved with'),
        'supply_v': _knob(36.0, 'supply of the drives, V', 'the voltage class the arm\'s units were simulated at'),
        'gang_cooling': _knob('mgc-spaced', 'MechanicalMotorGangCooling of a gang', 'units with an air gap between them'),
        'motor_counts': _knob([1, 2, 3, 4, 6, 8], 'motor counts tried, smallest first',
                              'KNOB: one motor up to the largest gang simulated (8)'),
        'least_margin': _knob(1.3, 'what a unit must hold over what is asked, at every duty point',
                              'PROVISIONAL: no figure of ours; the motor curve is simulated, not measured, and the '
                              'task\'s speeds are provisional. Replace when a unit has been measured'),
        'fatigue_margin': _knob(3.0, 'margin asked of gear teeth and shafts', 'as the arm\'s units were solved'),
        'gear_spaces': _knob(['mgs-planetary-small', 'mgs-planetary-small-three-stage'],
                             'MechanicalGearboxSpace rows looked in, in turn',
                             'two stages first (fewer parts), three where the reduction is past them'),
        'unit_adds_kg': _knob({'any': 0.62, 'each_motor': 0.33}, 'what a unit weighs beyond its magnetic parts, copper and gears: plates, rods, shaft, bearings, joint end, boards; kg, + kg for each motor',
                              'ESTIMATE through the four units of arm-openarm-a-rods as mech-joint-end weighs them (0.87 and 0.98 with one motor, 1.26 and 1.27 with two); no brake, no cables. Until 2026-12-31 nothing was added: earlier plans are too light'),
        'own_inertia_rounds': _knob(3, 'how many times a unit is solved again with the torque to speed up its own '
                                    'rotors and gears added to the peak', 'KNOB: the two agree within 2 % in two '
                                    'or three rounds; 0 leaves the unit\'s own inertia out'),
        'loop_peak_factor': _knob(1.3, 'what the peak torque of a move is multiplied by for the position loop, '
                                       'which asks more than the move followed exactly does',
                                  'MEASURED ON THE MODEL, PROVISIONAL: isle 2026-12-30 (isle/work e513a4cf, MuJoCo, '
                                  'the dock task at 1.5 s smooth): run peak over the peak of the move followed '
                                  'exactly, 1.06 to 1.30 over the joints of plans A, B, A7 and B7; the most seen on a '
                                  'planned drive taken. A property of the loop (one rule for every joint, poles at '
                                  '12 rad/s, 10 ms period, the move\'s acceleration not fed ahead), not of the '
                                  'drive: the movement side lowers it when the loop changes. 1 leaves it out'),
        'own_ratio_step_down': _knob(0.9, 'when the gear space makes no set at the reduction chosen with the unit\'s '
                                          'own inertia counted, the reduction is multiplied by this and tried again',
                                     'KNOB: finer than the 14 % steps the reduction was weighed in'),
        'own_ratio_steps_down': _knob(6, 'how many times', 'KNOB: down to about half the reduction chosen; 0 takes '
                                                           'the refusal as it is'),
        'own_inertia_ratio_steps': _knob(25, 'how many reductions, from the rule\'s own down to a twenty-fifth of '
                                         'it, are weighed for the most margin with the unit\'s own inertia counted',
                                         'KNOB: steps of about 14 %, finer than the gear sets found differ'),
        'gang_rotor_stagger': _knob('alike', 'how the rotors of a gang sit on the shaft: alike | spread',
                                    'alike asks nothing of how a gang is put together; spread (rotors set evenly '
                                    'over one stroke) holds more at rest and needs the rotors keyed apart'),
        'motor_runs': _knob(None, '{place: MechanicalMotorCandidate} kept motor runs used in place of simulating '
                                  '(alone | end | middle)',
                            'none named: every unit simulates its motors, which takes hours; name kept runs of the '
                            'same design and supply')}),
    requests_json=json.dumps({
        'joint1': {'on-base': 'mdr-own-arm-shoulder-on-base'},
        'joint2': {'on-joint': 'mdr-own-arm-shoulder-on-base', 'on-base': 'mdr-own-arm-shoulder-on-base'},
        # the elbow requests stand for OpenArm joints 3 and 4, the wrist requests for joints 5, 6 and 7 (their rows)
        'joint3': {'by-cord': 'mdr-own-arm-elbow-by-cord', 'on-joint': 'mdr-own-arm-elbow-on-joint'},
        'joint4': {'by-cord': 'mdr-own-arm-elbow-by-cord', 'on-joint': 'mdr-own-arm-elbow-on-joint'},
        'joint5': {'by-cord': 'mdr-own-arm-wrist-by-cord', 'on-joint': 'mdr-own-arm-wrist-on-joint'},
        'joint6': {'by-cord': 'mdr-own-arm-wrist-by-cord', 'on-joint': 'mdr-own-arm-wrist-on-joint'},
        'joint7': {'by-cord': 'mdr-own-arm-wrist-by-cord', 'on-joint': 'mdr-own-arm-wrist-on-joint'}}),
    status='built', is_default=True,
    not_modelled_json=json.dumps(['a cord route for the roll joints 3, 5 and 7 (none laid out: plan them on-joint)',
                                  'a different motor or supply per joint',
                                  'room for the unit at the joint (the envelope stays open)',
                                  'position sensing over the joint\'s range', 'a brake', 'cord strength and loss']),
    basis='Dustin 2026-12-29: ways of varying an arm per scenario; "making the capability for an overall assembly '
          'orchestrator more robust"',
    is_prior=True, provenance_id='mpl-10')]

_A = [
    ('mech-arm-samples', 'mech_pulleys.custom.arm_samples:arm_samples',
     {'arm': 'MechArmDefinition (default mecharm-openarm-v2)',
      'sampling': 'MechArmSampling (default the default row)',
      'payload_kg': "load carried at the tip, kg (default the arm row's; none = the arm's own weight only)",
      'write': "'yes' (default) keeps the summary as a MechArmSampleSet row"},
     'An arm placed at poses through all its joint ranges, and the torque weight puts on every joint at each: per '
     'joint the range, the worst pose, and the share of the joint\'s stated effort. STATICS, weight only.'),
    ('mech-arm-sample-set-load', 'mech_pulleys.custom.arm_samples:sample_set_load',
     {'arm': 'MechArmDefinition (default mecharm-openarm-v2)',
      'name': 'the name the set is kept under',
      'set_json': 'the set: {joints [{name, lower_rad, upper_rad}], poses [[rad]], torques [[N m]], payload_kg, '
                  'model {kind, ...}}'},
     'A pose-and-torque set made elsewhere (a physics model of the arm) kept as a MechArmSampleSet row, with how '
     'far it sits from the arm row\'s own statics at the same poses, joint by joint. The cord analyses take it by '
     'name in place of the static samples.'),
    ('mech-pulley-route', 'mech_pulleys.custom.pulley_system:pulley_route',
     {'arm': 'MechArmDefinition (default mecharm-openarm-v2)',
      'driven_joint': 'the joint the cords drive, e.g. joint4',
      'routing_name': 'MechPulleyRouting (default the default row)',
      'knobs': 'JSON of routing knobs to change, e.g. {"joint_pulley_radius_mm": 30}',
      'sampling': 'MechArmSampling the poses come from (default the default row)',
      'payload_kg': "load carried at the tip, kg (default the arm row's)",
      'sample_set': 'a kept outside MechArmSampleSet to use in place of the static poses and torques',
      'save_as': 'write the laid-out system as the MechPulleySystem row of this name'},
     "A cord drive laid out for one joint of an arm and checked at every sampled pose: valid or not and why, the "
     "tensioner travel it needs, the drum's turns and torque, the largest cord tension and the load the cords put "
     "on the joints they pass. MODEL: statics, weight only."),
    ('mech-pulley-search', 'mech_pulleys.custom.pulley_system:pulley_search',
     {'arm': 'MechArmDefinition (default mecharm-openarm-v2)',
      'driven_joint': 'the joint the cords drive, e.g. joint4',
      'routing_name': 'MechPulleyRouting (default the built row that drives this kind of joint)',
      'candidates': 'JSON {knob: [values]} to try (default the routing row\'s)',
      'knobs': 'JSON of routing knobs held fixed, e.g. {"lane_offset_mm": 8}',
      'joint_peak_nm': 'the largest torque the joint is asked for, N m (tension and loads are given at it)',
      'drum_turns_max': 'the most turns the drum may make (what the position sensing covers at the reduction)',
      'sampling': 'MechArmSampling of the full check (default the default row)',
      'payload_kg': "load carried at the tip, kg (default the arm row's)",
      'sample_set': 'a kept outside MechArmSampleSet for the full check, in place of the static one'},
     'Every combination of the candidate sizes laid out and checked: screened on fewer poses, the valid ones at '
     'every pose, then ranked by the routing row\'s order. Minutes. MODEL.'),
    ('mech-drive-bay', 'mech_pulleys.custom.drive_bay:drive_bay',
     {'arm': 'MechArmDefinition (default mecharm-openarm-v2)',
      'layout': 'MechDriveBayLayout (default the default row)',
      'units': 'JSON: {joint1 {name, length_mm, across_mm, mass_kg, count 1|2}, joint2_half {same}, cords [{name, joint, '
               'lane_mm, length_mm, across_mm, mass_kg, cord_offset_mm, pulley_width_mm, guide_setback_mm, '
               'drum_setback_mm, drum_radius_mm, count 1|2, shaft_d_mm (with count 2)}]}',
      'knobs': 'JSON of layout knobs to change',
      'save_as': 'write the placed bay as the MechDriveBay row of this name'},
     'The drive units of an arm placed round its shoulder: the room the gantry units take, what rides on the arm '
     'and the disc it sweeps, what that adds to the joint carrying it, clashes, and a drawing in three views.'),
    ('mech-arm-arrangement-loads', 'mech_pulleys.custom.arm_arrangement:arrangement_loads',
     {'arm': 'MechArmDefinition (default mecharm-openarm-v2)',
      'joints': 'JSON: the arrangement, [{joint, mounting (a value of mva-joint-mounting), units 1|2, box (design '
                'name), motors (per unit), mass_kg, length_mm, across_mm, shaft_end_from_joint_mm (unit in the joint)}]',
      'payload_kg': 'load at the tip, kg (default the arm row\'s)',
      'sampling': 'MechArmSampling (default the default row)',
      'carried': 'JSON: what else rides on the arm, an attachment\'s masses as robot_mounts tool_heads.carried gives '
                 'them ({on_link, loads [{what, mass_kg, on_link_m}]}) or [{what, link, at_m, mass_kg}]',
      'save_as': 'keep it as the MechArmDriveArrangement row of this name'},
     'One way of driving a whole arm, and what its riding units weigh on every joint before them: the arm sampled '
     'bare and with the units, per joint the worst weight torque of each and the most the units add (carried_nm, '
     'for the unit solve\'s carried_loads); motors, units and box designs counted. STATICS.'),
    ('mech-arm-supply', 'mech_pulleys.custom.arm_supply:arm_supply',
     {'arrangement': 'MechArmDriveArrangement row (its entries are used, and the count is kept on it)',
      'joints': 'JSON: arrangement entries instead of a row; each with rated_shaft_w and most_continuous_input_w '
                '(the electrical block of its unit solve)',
      'arm': 'MechArmDefinition (default the arrangement\'s)',
      'attachment': 'JSON: the electrical need of what is fitted at the end, as its row states it (robot_mounts '
                    'RoboticToolHead electrical_json: supply_v, continuous_w, peak_w, peak_s, duty, signals); a key '
                    'left out is not stated',
      'rule': 'MechArmSupplyRule (default the default row)',
      'knobs': 'JSON of rule knobs to change'},
     'The electricity one arm needs: the drive units between the least and the most they draw continuously, the '
     'attachment, the total and its current, and the supply pairs along the arm with their copper. MODEL.'),
    ('mech-wire-feed-route', 'mech_pulleys.custom.wire_feed:wire_feed_route',
     {'arm': 'MechArmDefinition (default mecharm-openarm-v2)',
      'past_joint': 'the last joint the wire passes (default the arm\'s last: the line ends at its tip)',
      'routing_name': 'a feed MechPulleyRouting (default mpr-feed-through)',
      'knobs': 'JSON of routing knobs to change',
      'wire': 'MechWireKind fed (optional: without it the bends are not judged)',
      'wire_diameter_mm': 'its diameter',
      'sampling': 'MechArmSampling (default the default row)', 'sample_set': 'a kept MechArmSampleSet instead',
      'save_as': 'keep it as the MechWireFeed row of this name'},
     'A wire led from the gantry along the arm to its end, checked at every sampled pose: whether it stays on its '
     'idlers, how much its length in the arm changes (what the gantry take-up must absorb), and whether every bend '
     'is wide enough for the wire. Lists the stations still to design. MODEL.'),
    ('mech-wire-feed-gantry', 'mech_pulleys.custom.wire_feed:wire_feed_gantry',
     {'feed': 'MechWireFeed row (its wire, diameter and change of length are used; the result is kept on it)',
      'wire': 'MechWireKind, if no feed row or another wire', 'wire_diameter_mm': 'its diameter',
      'take_up_mm': 'the change of wire length in the arm, if no feed row',
      'stations': 'MechWireStation rows, comma-separated (default the default rows)',
      'knobs': 'JSON {station row: {knob: value}}'},
     'The gantry side of a wire feed: the spool (wire held, its mass, core against the wire\'s bend), the take-up '
     '(travel for the change of length in the arm), the feed drive. Each by its own station row. MODEL.'),
    ('mech-arm-task-duty', 'mech_pulleys.custom.arm_task:arm_task_duty',
     {'arm': 'MechArmDefinition (default the arrangement\'s, else mecharm-openarm-v2)',
      'task': 'MechArmTask (default the default row)',
      'arrangement': 'MechArmDriveArrangement row: its units that ride on the arm are in the weight',
      'joints': 'JSON arrangement entries instead of a row',
      'carried': 'JSON: what is fitted at the end (robot_mounts carried() or [{what, link, at_m, mass_kg}]); '
                 'default the task row\'s',
      'payload_kg': 'the part carried, kg (default the task row\'s)',
      'sampling': 'MechArmSampling (default the default row)', 'knobs': 'JSON of task knobs to change'},
     'The duty of every joint from a task: rated = the most weight puts on it at any pose, at the task\'s joint '
     'speed; peak = that plus bringing the inertia it turns to that speed in the reach time. duty_for_solve[joint] '
     'goes to motors-own-drive-unit-solve as duty. STATICS + a point-mass inertia floor.'),
    ('mech-arm-drive-envelope', 'mech_pulleys.custom.arm_drive_plan:drive_envelope',
     {'rule': 'MechArmDrivePlanRule (default the default row)',
      'hold_torque_nm': 'what the joint must hold at rest and carry turning',
      'load_inertia_kg_m2': 'what the joint turns beyond its own drive',
      'speeds_rad_s': 'JSON list of top speeds to answer for', 'gear_efficiency': 'stated by the caller',
      'motor_runs': 'JSON {place: kept motor run}', 'knobs': 'JSON of rule knobs to change'},
     'What one joint\'s unit can do before any gear set is looked for: per motor count and top speed, the '
     'reduction that leaves the most speeding-up and that speeding-up, the rule\'s margin kept at rest, turning and '
     'speeding up, the unit\'s own rotors counted. Shows where more motors stop helping.'),
    ('mech-arm-plan-step-check', 'mech_pulleys.custom.arm_drive_plan:plan_step_check',
     {'plan': 'plan_ref of the MechArmJointDrive rows (save_as of mech-arm-drive-plan)',
      'steps': 'JSON [{step, seconds, joints: {joint: {angle_rad, load_torque_nm, load_inertia_kg_m2, '
               'end_hold_torque_nm, peak_speed_rad_s}}}]',
      'least_margin': 'margin on every torque (default the plan rule\'s)', 'rule': 'MechArmDrivePlanRule'},
     'A movement plan\'s steps against the drives planned for the arm: per step and joint whether it can hold what '
     'the step ends with, whether it can make the move in the step\'s time, and the least time it needs; joints '
     'with no drive or a missing figure are named, never passed.'),
    ('mech-arm-suite', 'mech_pulleys.custom.arm_suite:arm_suite',
     {'builds': 'MechArmBuild names, comma between (blank = all)', 'least_margin': 'margin on every joint\'s hold torque '
      '(default the plan rule\'s)', 'sampling': 'MechArmSampling (default: the default one)'},
     'Every arm of the suite side by side: the load it holds at every pose and the joint that sets it, how far its tool '
     'point gets, the drives it carries, and which of its parts are not open. STATICS; a build whose source states no joint '
     'torque has no load figure.'),
    ('mech-arm-suite-match', 'mech_pulleys.custom.arm_suite:arm_suite_match',
     {'steps': 'JSON {build: [{step: RoutingOperation name, seconds, load_kg, joints: as mech-arm-plan-step-check}]}: the '
               'figures of each arm doing each step, from the movement side',
      'builds': 'MechArmBuild names (blank = all)', 'operations': 'RoutingOperation names wanted (blank = those in steps)',
      'least_margin': 'margin on every torque (default the plan rule\'s)'},
     'Arms against process steps: which build can do which step, why another cannot, which steps nobody can do and which are '
     'open because no figures were given. Never passes what is not stated. Choosing the arm is the orchestrator\'s.'),
    ('mech-arm-joint-move-time', 'mech_pulleys.custom.arm_drive_plan:joint_move_time',
     {'drive': 'MechArmJointDrive row', 'angle_rad': 'how far the joint turns',
      'load_torque_nm': 'the most the load puts on the joint during the move',
      'load_inertia_kg_m2': 'what the joint turns beyond its own drive',
      'seconds_wanted': 'the time the plan gives the move (optional)'},
     'The least time a planned joint drive takes over an angle against a load: speeding up and slowing down at what '
     'its hold torque leaves after the load, its own rotors and gears counted, never above its speed limit; says '
     'whether a wanted time is met. The low side: continuous torque only.'),
    ('mech-arm-drive-plan', 'mech_pulleys.custom.arm_drive_plan:arm_drive_plan',
     {'arm': 'MechArmDefinition (default the arrangement\'s, else mecharm-openarm-v2)',
      'task': 'MechArmTask (default the default row)', 'rule': 'MechArmDrivePlanRule (default the default row)',
      'arrangement': 'MechArmDriveArrangement row: which joints are driven and how mounted',
      'joints': 'JSON arrangement entries instead of a row [{joint, mounting, units, ...}]; a by-cord entry may '
                'state drum_turns_per_joint_turn and drum_turns, any entry cords_passing [{joint, share}]',
      'payload_kg': 'the part carried, kg (default the task row\'s)',
      'carried': 'JSON: what is fitted at the end (robot_mounts carried())',
      'motor_runs': 'JSON {place: MechanicalMotorCandidate} kept motor runs (alone | end | middle)',
      'knobs': 'JSON of rule knobs to change', 'task_knobs': 'JSON of task knobs to change',
      'save_as': 'MechArmDriveArrangement row to write the planned arrangement as'},
     'Every drive unit of an arm for a task, far end to base: per joint the fewest motors that keep the margin, its '
     'reduction as whole numbers, size, mass, supply, the fastest the joint turns under its hold torque; totals. '
     'MODEL, SIMULATED motors.'),
    ('mech-pulley-fit', 'mech_pulleys.custom.pulley_system:pulley_fit',
     {'systems': 'MechPulleySystem rows, comma-separated: cord drives of one arm',
      'clearance_mm': 'least gap asked between two pulleys (default 1)'},
     'Whether cord drives of one arm fit beside each other: every pair of pulleys, drums and eyelets fixed to the '
     'same link is checked for overlap. Pulleys on different links and cords crossing are not checked.'),
    ('mech-joint-seat', 'mech_pulleys.custom.joint_seat:joint_seat',
     {'drive': 'MechArmJointDrive: the unit', 'brake': 'yes when a spring-closed brake sits behind the motors', 'side_n': 'push on the finger tips along the joint\'s axis (default: what the joint square to it can press)',
      'hung_kg': 'what hangs beyond the joint', 'hung_at_mm': 'how far along the axis its middle lies from the front bearing', 'knobs': 'JSON of knobs to change'},
     'The output end of one of our drive units at a joint of a maker\'s arm: a flange on the maker\'s own screw circle, the spindle, two bearings, the screws on both sides and the length it adds. '
     'Bearing loads ESTIMATED from ring sizes. MODEL, nothing made.'),
    ('mech-rod-pair', 'mech_pulleys.custom.rod_pair:rod_pair',
     {'torque_nm': 'the most the joint asks', 'apart_mm': 'between the two parallel axes', 'angle_deg': 'how far it turns to each side of the middle, at most 75', 'hub_mm': 'across the hub the rods must pass',
      'room_mm': 'how far from the axis anything may reach', 'reach_mm': 'axis to finger tips', 'knobs': 'JSON of knobs to change'},
     'A joint driven from further up its link by two parallel rods, one pulling while the other pushes: crank, rods, pins, play and give at the finger tips. For joints that turn less than 60 or so each way. MODEL.'),
    ('mech-joint-end', 'mech_pulleys.custom.joint_end:joint_end',
     {'end': 'a MechArmJointEnd, e.g. maje-openarm-a-rods-joint2', 'drive': 'or a MechArmJointDrive', 'stage': 'and JSON {sun_teeth, planet_teeth, planets, module_mm, face_width_mm} of its last gears', 'hung_kg': 'weight beyond the joint',
      'hung_at_mm': 'how far along the axis it hangs', 'knobs': 'JSON of knobs to change'},
     'The output end of a drive unit as pieces to make: flange, spindle and planet carrier in one, rear plate, housing with the unit\'s front plate, spacers, planet pins; solids, checks, order of assembly, and what the whole unit weighs. MODEL.'),
]


def _solution(name, params, desc):
    sol = name.replace('mech-', 'mech-run-', 1)
    graph = gb.solution(sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                        gb.node('Call', 'AnalysisCall', {'analysis': name, 'params': {p: gb.var_src(p) for p in params},
                                                         'resultVariable': 'result'}, outs=[['Return']]),
                        gb.ret('Return', 'result'))
    return dict(name=sol, function_name=sol.replace('-', '_'), target_runtime='python_backend',
                definition=json.dumps(graph), category='', _converge=('definition', 'contract_json'),
                contract_json=json.dumps({'description': desc,
                                          'inputs': [{'name': p, 'required': False, 'description': d}
                                                     for p, d in params.items()],
                                          'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                          'executionRights': 'invoker'}))


def _face(joint, bought, turn, body, size, reach, side, room, notes=''):
    return dict(name='majf-openarm-v2-%s' % joint, arm_ref='mecharm-openarm-v2', joint_ref=joint, bought=bought, turn_circle_mm=turn[0], turn_screws=turn[1], turn_thread_mm=turn[2], body_circle_mm=body[0], body_screws=body[1],
                body_thread_mm=body[2], bought_long_mm=size[0], bought_across_mm=size[1], reach_beyond_mm=reach, side_joint_ref=side, room_json=json.dumps(room),
                source='measured in OpenArm_2.0.STEP of enactic/openarm_hardware 2.0.0 (sha256 0f97a5fb308d5b09...) with FreeCAD, 2026-12-31; reach: to the end of the narrow finger tips of jgn-tray-tips, 212 mm beyond the wrist axis (the maker\'s own fingers end at 170 in the same CAD); until 2026-12-31 06:00 a figure of 98 stood here, too short', licence='CERN-OHL-S-2.0', is_prior=True,
                provenance_id='oaf-1', notes=notes)


#: how the OpenArm 2.0 takes hold of its drives at the joints plan A drives
SEED_JOINT_RULES = [dict(name=r['name'], rule_json=json.dumps(r['rule'], sort_keys=True), basis_json=json.dumps(r['basis'], sort_keys=True), is_prior=True, provenance_id='oaf-1') for r in _JOINT_RULES]
_HUNG = 'whole units as mech-joint-end weighs them, isle\'s brackets, the maker\'s hand, 2 kg held; how far out: by the layout (2026-12-31)'
SEED_JOINT_ENDS = [dict(name='maje-openarm-a-rods-' + j, drive_ref='majd-openarm-a-rods-' + j, stage_json=json.dumps(dict(sun_teeth=z[0], planet_teeth=z[1], planets=z[2], module_mm=z[3], face_width_mm=z[4])), stage_basis=how, hung_kg=kg, hung_at_mm=at,
                        hung_basis=_HUNG, turn_thread_mm=4.0 if j == 'joint4' else None, is_prior=True, provenance_id='oaf-5') for j, z, kg, at, how in (
    ('joint1', (25, 25, 4, 1.0, 6.4), 12.5, 95.0, 'teeth: the plan\'s; module and width: mech-gearbox-size at the unit\'s peak, bending margin 1.38'), ('joint2', (25, 25, 4, 1.0, 6.4), 8.2, 90.0, 'as joint 1'),
    ('joint4', (18, 18, 4, 1.0, 4.6), 4.5, 40.0, 'teeth: the plan\'s; module: mech-gearbox-size; width 1 mm more than it asked, for the planets\' bushes'), ('joint6', (10, 38, 3, 0.8, 3.0), 3.2, 30.0, 'teeth: the plan\'s; module and width: mech-gearbox-size, bending margin 1.19'))]
SEED_JOINT_FACES = [
    _face('joint1', 'DM-J8009P-2EC', (32.0, 6, 5.0), (90.0, 5, 4.0), (61.7, 98.0), 648.0, 'joint2', {'free behind the mounting plate': None, 'from the plate to the bracket it turns (the bought drive\'s length)': 61.7}, 'its body is screwed to a 12 mm plate; behind that plate the arm has nothing: the drive may stand there'),
    _face('joint2', 'DM-J8009P-2EC', (32.0, 6, 5.0), (90.0, 5, 4.0), (61.7, 98.0), 648.0, 'joint1', {'axis to the nearest part of the next link that lies beside the drive': 42.2, 'axis to the middle of the next motor': 94.5},
          'the drive hangs on the shoulder and swings with joint 1'),
    _face('joint4', 'DM-J4340-2EC', (27.0, 6, 3.0), (50.0, 6, 3.0), (53.2, 57.0), 428.0, 'joint2', {}, 'held on both sides: a second bearing FL6803ZZ opposite'),
    _face('joint6', 'DM-J4310-2EC V1.1', (27.0, 6, 3.0), (38.0, 4, 3.0), (46.0, 57.0), 212.0, 'joint2', {}, 'held on both sides')]


SEED_ANALYSES = [dict(name=n, domain='mech_pulleys', callable_ref=fn, description=d, params_json=json.dumps(p),
                      enabled=True, is_prior=True, provenance_id=PROV, notes='arc mpl',
                      _converge=('callable_ref', 'description', 'params_json')) for n, fn, p, d in _A]
SEED_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

#: seed rows by class, for the analyses when no manager holds them
SEEDS = {'MechArmDefinition': SEED_ARMS, 'MechArmSampling': SEED_SAMPLINGS, 'MechPulleyRouting': SEED_ROUTINGS,
         'MechDriveBayLayout': SEED_BAY_LAYOUTS, 'MechArmVariationAxis': SEED_VARIATION_AXES,
         'MechArmSupplyRule': SEED_SUPPLY_RULES, 'MechWireKind': SEED_WIRE_KINDS,
         'MechWireStation': SEED_WIRE_STATIONS, 'MechArmTask': SEED_ARM_TASKS, 'MechArmDrivePlanRule': SEED_DRIVE_PLAN_RULES,
         'MechArmJointDrive': SEED_JOINT_DRIVES, 'MechArmBuild': SEED_ARM_BUILDS, 'MechArmJointFace': SEED_JOINT_FACES, 'MechArmJointRule': SEED_JOINT_RULES, 'MechArmJointEnd': SEED_JOINT_ENDS}


def _all(rows):
    return [dict(r, _converge=tuple(k for k in r if k not in ('name', 'provenance_id', 'is_prior'))) for r in rows]


def _pairs():
    import mech_pulleys.mech_pulleys_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MechArmDefinition', b.MechArmDefinition, _all(SEED_ARMS)),
            ('MechArmSampling', b.MechArmSampling, _all(SEED_SAMPLINGS)),
            ('MechPulleyRouting', b.MechPulleyRouting, _all(SEED_ROUTINGS)),
            ('MechDriveBayLayout', b.MechDriveBayLayout, _all(SEED_BAY_LAYOUTS)),
            ('MechArmVariationAxis', b.MechArmVariationAxis, _all(SEED_VARIATION_AXES)),
            ('MechArmSupplyRule', b.MechArmSupplyRule, _all(SEED_SUPPLY_RULES)),
            ('MechArmTask', b.MechArmTask, _all(SEED_ARM_TASKS)),
            ('MechArmDrivePlanRule', b.MechArmDrivePlanRule, _all(SEED_DRIVE_PLAN_RULES)),
            ('MechArmJointDrive', b.MechArmJointDrive, _all(SEED_JOINT_DRIVES)),
            ('MechArmBuild', b.MechArmBuild, _all(SEED_ARM_BUILDS)),
            ('MechArmJointFace', b.MechArmJointFace, _all(SEED_JOINT_FACES)), ('MechArmJointRule', b.MechArmJointRule, _all(SEED_JOINT_RULES)),
            ('MechArmJointEnd', b.MechArmJointEnd, _all(SEED_JOINT_ENDS)),
            ('MechWireKind', b.MechWireKind, _all(SEED_WIRE_KINDS)),
            ('MechWireStation', b.MechWireStation, _all(SEED_WIRE_STATIONS)),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_SOLUTIONS)]


MECH_PULLEYS_SEED_PAIRS = _pairs()
