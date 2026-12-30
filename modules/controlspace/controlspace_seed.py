"""
@module controlspace.controlspace_seed

cs-2: the classes register with NO seeded designs. A seeded design would carry gains, limits and a period, and none of
those has a source yet: they come from a control-plant on a bench (cs-4) or from tuning (cs-5), never from a guess.
"""
import json

from controlspace.controlspace_basis import ControlDesign, ControlNode, ControlLoopState, ControlPlant, ControlRun, ControlBinding, ControlProgramPart, ControlTimingProfile
from controlspace.custom.control_state import ENUMS

SEED_CONTROL_DESIGNS = []
SEED_CONTROL_NODES = []
SEED_CONTROL_LOOP_STATES = []

# The two word fields of ControlLoopState travel as one byte each. That mapping is a row of the gRPC bridge module's
# own class (EnumMapping), seeded here because the class it describes is ours; with that module absent there is no
# wire to map, and the labels stay in control_state.ENUMS.
_ENUM_NOTES = {
    'status': 'cs-3b: idle (loop off) | active (driving) | saturated (output at a limit) | fault (no valid '
              'measurement; output 0). Wire: 1 byte (0 = unknown).',
    'last_command_result': 'cs-3b: how the device answered the command named by last_command_id -- applied, '
                           'rejected-invalid (malformed, a report field set, or a setpoint outside the design\'s '
                           'limits) or rejected-busy (in a fault). Wire: 1 byte (0 = unknown, i.e. no command '
                           'answered since the device started).',
}
SEED_CONTROL_ENUM_MAPPINGS = [
    {'name': 'ControlLoopState.%s' % f, 'object_class': 'ControlLoopState', 'field': f,
     'labels_json': json.dumps(labels), 'unknown_label': 'unknown', 'wire_type': 'u8', 'origin': 'seeded',
     'notes': _ENUM_NOTES[f]}
    for f, labels in sorted(ENUMS.items())]
# cs-12: the word fields of ControlProgramPart, the same way
from controlspace.custom.control_vm import PART_ENUMS as _PART_ENUMS  # noqa: E402
_PART_NOTES = {
    'step': 'cs-12: begin (the program\'s whole length follows) | data (bytes at an offset) | commit (run it, if '
            'complete, checked and the loop is off). cs-12c, the kept library: keep (store it in a slot) | select '
            '(run what a slot holds) | slot (what does it hold?). cs-12d: use-core | use-program (which controller '
            'the loop runs: the one compiled into the firmware, or the program). Wire: 1 byte (0 = unknown).',
    'result': 'cs-12: a device\'s answer to one part, by its command number: the loader\'s results in their order '
              '(controlspace.custom.control_vm.RESULTS), then malformed (a part without what its step needs), then '
              'the kept library\'s (cs-12c): storing, store-busy, no-slot, empty, damaged, store-failed, name-too-long; then '
              '(cs-12d) faulted, no-program. '
              'Wire: 1 byte (0 = unknown).',
    'reason': 'cs-12: with result program, why the device cannot run the program: none, then the interpreter\'s '
              'checks in their order (control_vm.ERRORS), then the loop\'s own (its shape, its fraction bits, its '
              'period against this board\'s tick). Wire: 1 byte (0 = unknown).',
}
SEED_CONTROL_ENUM_MAPPINGS += [
    {'name': 'ControlProgramPart.%s' % f, 'object_class': 'ControlProgramPart', 'field': f,
     'labels_json': json.dumps(labels), 'unknown_label': 'unknown', 'wire_type': 'u8', 'origin': 'seeded',
     'notes': _PART_NOTES[f]}
    for f, labels in sorted(_PART_ENUMS.items())]

CONTROLSPACE_SEED_PAIRS = [
    ('ControlDesign', ControlDesign, SEED_CONTROL_DESIGNS),
    ('ControlNode', ControlNode, SEED_CONTROL_NODES),
    ('ControlLoopState', ControlLoopState, SEED_CONTROL_LOOP_STATES),
    # cs-4a: no control-plant is seeded (its numbers need a source) and no run (runs are made by trials)
    ('ControlPlant', ControlPlant, []),
    ('ControlRun', ControlRun, []),
    # cs-4b: no binding is seeded (a pot's travel and a drive's full scale are facts of one bench)
    ('ControlBinding', ControlBinding, []),
    ('ControlProgramPart', ControlProgramPart, []),
    # cs-13: no timing profile is seeded (a profile is a measurement of one build; see custom/timing_profiles)
    ('ControlTimingProfile', ControlTimingProfile, []),
]

# The firmware compiler registers through the core's graph-compiler seam: a row of the core's own class.
from polariNoCode.graph_compilers import GraphCompilerDefinition
from controlspace.control_compile_seed import SEED_CONTROLSPACE_COMPILER
CONTROLSPACE_SEED_PAIRS.append(('GraphCompilerDefinition', GraphCompilerDefinition, [SEED_CONTROLSPACE_COMPILER]))

from controlspace.control_analysis_seed import analysis_pairs
CONTROLSPACE_SEED_PAIRS += analysis_pairs()

try:
    from grpcbridge.mapping_basis import EnumMapping
    CONTROLSPACE_SEED_PAIRS.append(('EnumMapping', EnumMapping, SEED_CONTROL_ENUM_MAPPINGS))
except ImportError:      # the gRPC bridge module is not in this checkout
    pass


# cs-4c: the firmware of a control loop is a VARIANT of the board module's UNO template (app control_loop). The row is
# board's FirmwareVariant, seeded only with board present. It names no design: a loop's own variant row (or
# `pol board gen --knob`) states control_design and control_binding, and gen refuses without them.
SEED_CONTROL_VARIANTS = []
try:
    from board.board_basis import FirmwareVariant
    from board.custom.variants import _v as _variant
    SEED_CONTROL_VARIANTS = [dict(_variant(
        'uno-control-loop', 'Control loop: a no-code design on a potentiometer and a PWM drive',
        'One control loop designed in the control space (ControlDesign), in fixed point, bound to a sensor and a drive '
        '(ControlBinding). The board runs the loop every period, answers each command by its number and reports the '
        'setpoint, measurement, output, error and status as a ControlLoopState.',
        'control_loop', ['ControlLoopState'], {'led': False, 'pwm': True, 'adc': True, 'commands': True},
        {'rig_name': 'uno-loop', 'telemetry_hz': 10},
        'Enable the loop with a setpoint: the measurement moves to it, status reads active (saturated at the output\'s '
        'limit); last_command_id echoes the command\'s number with applied or rejected-invalid. Pull the sensor\'s '
        'wire to an end: the reading goes to that end of its travel.', {},
        notes='made from rows: state the knobs control_design and control_binding (a ControlDesign and a ControlBinding '
              'name). telemetry_hz is not used: the design\'s report_every sets the report rate. RX_RING=128 so a '
              'command (~40 B) is never dropped while a report (~110 B, 9.5 ms) is being sent'),
        build_flags_json='["RX_RING=128"]', origin='seeded by controlspace')]
    CONTROLSPACE_SEED_PAIRS.append(('FirmwareVariant', FirmwareVariant, SEED_CONTROL_VARIANTS))
except ImportError:   # board is not on this instance: no firmware variant
    pass
