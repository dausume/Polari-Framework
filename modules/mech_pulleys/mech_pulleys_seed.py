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
                "that up and gives it back.",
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
                     working_pull_n_per_mm2=None, max_twist_rad_per_m=None, cut_json='{}', strip_json=json.dumps({'needed': bool(cover)}),
                     source_json=json.dumps(source), status=status, is_prior=True, provenance_id='mpl-7'), **kw)


_NONE = {'what': 'no measured or cited figures held yet'}
SEED_WIRE_KINDS = [
    _wire('mwk-copper-bare', 'Bare annealed copper wire', 'A solid round copper strand with no cover.',
          ['power', 'signal'], 'annealed copper', '', 'partly',
          {'resistivity_density': 'International Annealed Copper Standard (1913), 100 % IACS at 20 C',
           'not_stated': 'least bend radius, working pull'},
          resistivity_ohm_m=1.7241e-8, density_kg_m3=8890.0),
    _wire('mwk-copper-enamelled', 'Enamelled copper winding wire',
          'A solid copper strand with a thin enamel coat: the wire coils are wound from. The coat is the insulation '
          'and must not be scraped by a guide; ends are stripped to join.', ['power'], 'annealed copper', 'enamel',
          'partly', {'resistivity_density': 'IACS, the copper strand alone', 'not_stated': 'least bend radius over a '
                     'guide without harming the coat, working pull, how the coat is stripped'},
          resistivity_ohm_m=1.7241e-8, density_kg_m3=8890.0),
    _wire('mwk-copper-insulated', 'Copper wire in a plastic cover',
          'Hook-up wire: copper strands in a sleeve that is stripped at the ends.', ['power', 'signal'],
          'annealed copper, stranded or solid', 'plastic sleeve (kind not chosen)', 'not-characterised', _NONE),
    _wire('mwk-glass-fibre', 'Glass fibre', 'A glass strand or roving: carries light or tension, no current. Brittle '
          'in a tight bend.', ['light', 'tension'], 'glass', '', 'not-characterised', _NONE),
    _wire('mwk-cnt-rope', 'Carbon nanotube woven rope', 'A rope of carbon nanotube yarns: tension, and current if '
          'the yarn conducts.', ['tension', 'power'], 'carbon nanotube yarn', '', 'not-characterised',
          dict(_NONE, rule='capacity of a tension member only from our own tests (D-mas-20)')),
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
          'The load at the tip and the hand\'s own mass. The duty of every joint so far is the fitted actuator\'s '
          'rating, not derived from the payload: the payload only enters the weight samples.', 'arm',
          dict(**{'from': 0.0, 'to': 2.0, 'unit': 'kg', 'basis': 'values sampled so far'}),
          [('mech-arm-samples', 'the weight torque on every joint'),
           ('a duty per joint derived from the samples (NOT BUILT: requests hold the fitted actuator\'s rating)',
            'a lighter or heavier task should ask less or more of every unit')], 'partly',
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
                                       'KNOB, PROVISIONAL, not from a source: to be replaced by a heat check of the '
                                       'bundled harness (thermal_schematics) or a cited public-domain derating table'),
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
    ('mech-pulley-fit', 'mech_pulleys.custom.pulley_system:pulley_fit',
     {'systems': 'MechPulleySystem rows, comma-separated: cord drives of one arm',
      'clearance_mm': 'least gap asked between two pulleys (default 1)'},
     'Whether cord drives of one arm fit beside each other: every pair of pulleys, drums and eyelets fixed to the '
     'same link is checked for overlap. Pulleys on different links and cords crossing are not checked.'),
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


SEED_ANALYSES = [dict(name=n, domain='mech_pulleys', callable_ref=fn, description=d, params_json=json.dumps(p),
                      enabled=True, is_prior=True, provenance_id=PROV, notes='arc mpl',
                      _converge=('callable_ref', 'description', 'params_json')) for n, fn, p, d in _A]
SEED_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

#: seed rows by class, for the analyses when no manager holds them
SEEDS = {'MechArmDefinition': SEED_ARMS, 'MechArmSampling': SEED_SAMPLINGS, 'MechPulleyRouting': SEED_ROUTINGS,
         'MechDriveBayLayout': SEED_BAY_LAYOUTS, 'MechArmVariationAxis': SEED_VARIATION_AXES,
         'MechArmSupplyRule': SEED_SUPPLY_RULES, 'MechWireKind': SEED_WIRE_KINDS}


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
            ('MechWireKind', b.MechWireKind, _all(SEED_WIRE_KINDS)),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_SOLUTIONS)]


MECH_PULLEYS_SEED_PAIRS = _pairs()
