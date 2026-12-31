"""
@module robot_mounts.robot_mounts_seed

The classes register with NO seeded mounts: a mount's pulley radii, cable and direction are facts of one built arm,
and none has a source yet. The doors are AnalysisDefinition rows, each with a one-call SolutionDefinition.
"""
import json

from robot_mounts.robot_mounts_basis import (RoboticJointMount, JointMechanicalDriveMount, RoboticCableBoxJointMount,
                                             RoboticSwitchedJointMount, RoboticArmState,
                                             SwitchedJointSleeveMechanism, RoboticArmController,
                                             RoboticToolCoupling, RoboticToolHead, RoboticToolStation)

PROV = 'rm-1'
_A = (
    ('robot-mounts-check', 'mount_check',
     {'mount_name': 'a RoboticJointMount name',
      'rated_torque_nm': 'optional: the drive unit\'s rated torque at its output shaft, N m',
      'max_speed_rad_s': 'optional: the drive unit\'s speed at its output shaft, rad/s'},
     'What lies between a drive unit\'s output shaft and the arm axis it moves: the ratio, the coupling to axes its '
     'cable crosses, the cable\'s stiffness at the axis, the torque up to which both cable runs stay taut, where the '
     'unit\'s mass rides, and what is not known or not modelled. With the unit\'s torque and speed, those at the axis.'),
    ('robot-mounts-arm', 'arm_mounts',
     {'arm_ref': 'the arm whose mounts are read together',
      'axes': 'optional JSON object {axis: angle in rad}: gives the shaft angles',
      'shafts': 'optional JSON object {mount: shaft angle in rad}: gives the axis angles'},
     'Every mount of one arm together: the matrix from axis angles to drive-unit shaft angles (cables that cross an '
     'axis couple it), and the angles on the other side of it for the ones given.'),
    ('robot-mounts-shared-unit', 'shared_unit',
     {'arm_ref': 'the arm', 'drive_unit_instance': 'the one physical drive unit several switched mounts share',
      'moves': 'optional JSON list, in order: [{"axis": ..., "by_rad": ...}], the joints to move one after another',
      'engaged': 'optional: the axis the unit is connected to at the start',
      'max_speed_rad_s': 'optional: the drive unit\'s speed at its output shaft, rad/s',
      'loads': 'optional JSON object {axis: the torque its lock must hold, N m}'},
     'One drive unit shared by several joints through a selector: which joints, how each is held while the unit is '
     'elsewhere, what is unsafe about it (a joint with no lock, a lock that lets go without power, a lock weaker than '
     'its load), where a toothed clutch or lock can rest, and, for a list of moves, the steps in their safe order '
     '(lock, confirm, unload, disengage, align, engage, confirm, hold with the unit, release) with the time they take.'),
    ('robot-mounts-arm-state', 'arm_state:arm_state_now',
     {'arm_ref': 'the arm'},
     'The state of one arm\'s joints and drive units: which joints each drive unit can be switched onto, which joint '
     'it is on now, which joints are locked, and which are directly mounted (the unit at the joint, nothing to '
     'select). The kept RoboticArmState row where a controller keeps one; otherwise what the mount rows alone say, '
     'with every switched joint not-known.'),
    ('robot-mounts-sleeve-check', 'sleeve_mechanism:sleeve_check',
     {'mount_name': 'a switched RoboticJointMount that has a SwitchedJointSleeveMechanism row',
      'hold_torque_at_axis_nm': 'optional: the torque the lock must hold at the axis, N m',
      'drive_torque_at_axis_nm': 'optional: the torque the connection must carry at the axis, N m',
      'unit_position_error_rad': 'optional: how closely the drive unit positions its shaft, rad',
      'joint_rest_error_at_axis_rad': 'optional: how closely the joint comes to rest, rad at the axis'},
     'Is the physical lock-and-connect mechanism of one switched joint (a three-position sliding dog sleeve between a '
     'ground ring and a drive ring) mechanically sound: can the joint ever be free, what torque the lock holds with no '
     'power and the connection carries (dog shear, bearing and bending from the material model\'s yield strength; '
     'spring and actuator against the flanks\' push with its friction), up to what load the lock can be released, in '
     'what window the joint must rest for the lock to enter, the play of a locked joint, how far a joint can move if '
     'power is lost, and whether the mount row claims more than the mechanism gives.'),
    ('robot-mounts-arm-controllers', 'arm_controllers:controllers_of',
     {'arm_ref': 'the arm'},
     'The controllers an arm can be switched between (RoboticArmController rows): for each, the axes it commands, the '
     'loop design on each, its rates, the actions it offers (each a stated linear map from its parameters to changes '
     'of the axes\' desired places, with the range where it holds) and the state that is its own; whether it is a '
     'whole-arm controller. A row that does not hold together is listed with the reason.'),
    ('robot-mounts-tool-head', 'tool_heads:tool_head_check',
     {'head_name': 'a RoboticToolHead name',
      'station_name': 'optional: the RoboticToolStation (a jig\'s dock) the head works in',
      'unit_mass_kg': 'optional: the mass of the head\'s drive unit, kg (an engine in the head rides on the arm)',
      'unit_torque_nm': 'optional: the torque at the output shaft of the drive unit that turns the spindle, N m',
      'unit_speed_rad_s': 'optional: that drive unit\'s speed at its output shaft, rad/s',
      'arm_about_axis_nm': 'optional: the torque the arm holds about the spindle axis at the working pose, N m'},
     'One swappable head of an arm (a screwdriver, a drill): what the arm carries with it on and with none, each '
     'mass and where; what turns its bit (a drive unit in the head, or one fixed to the jig\'s dock) and the torque '
     'and speed that gives at the bit against what the work asks; who takes the running spindle\'s torque (the '
     'dock, or the coupling and the arm) and whether it can; and what is unsafe or not stated about the coupling, '
     'its heads and its stations (a coupling that lets go without power, a station with no lock, a head the arm '
     'cannot let go of while it runs).'),
)
SEED_ROBOT_MOUNT_ANALYSES = [dict(name=n, domain='robot_mounts', callable_ref='robot_mounts.custom.' + (fn if ':' in fn else 'mount_map:' + fn),
                                  description=d, params_json=json.dumps(p), enabled=True, is_prior=True,
                                  provenance_id=PROV, notes='robot_mounts rm-1') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    """The no-code solution that runs one analysis: the way to ask over the API."""
    from polariNoCode import graph_builder as gb
    name = analysis_name.replace('robot-mounts-', 'robot-mounts-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({'description': description,
                                         'inputs': [{'name': p, 'required': not m.startswith('optional'), 'description': m}
                                                    for p, m in params.items()],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict (ok, ...)'}],
                                         'executionRights': 'invoker'}),
            'category': ''}


SEED_ROBOT_MOUNT_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

ROBOT_MOUNTS_SEED_PAIRS = [
    ('RoboticJointMount', RoboticJointMount, []),
    ('JointMechanicalDriveMount', JointMechanicalDriveMount, []),
    ('RoboticCableBoxJointMount', RoboticCableBoxJointMount, []),
    ('RoboticSwitchedJointMount', RoboticSwitchedJointMount, []),
    ('RoboticArmState', RoboticArmState, []),
    ('SwitchedJointSleeveMechanism', SwitchedJointSleeveMechanism, []),
    ('RoboticArmController', RoboticArmController, []),
    ('RoboticToolCoupling', RoboticToolCoupling, []),
    ('RoboticToolHead', RoboticToolHead, []),
    ('RoboticToolStation', RoboticToolStation, []),
]


def analysis_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_ROBOT_MOUNT_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition, [dict(r, _converge=('definition', 'contract_json')) for r in SEED_ROBOT_MOUNT_SOLUTIONS])]


ROBOT_MOUNTS_SEED_PAIRS += analysis_pairs()
