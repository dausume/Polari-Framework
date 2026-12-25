"""
@module controlspace.controlspace_seed

cs-2: the classes register with NO seeded designs. A seeded design would carry gains, limits and a period, and none of
those has a source yet: they come from a plant on a bench (cs-4) or from tuning (cs-5), never from a guess.
"""
import json

from controlspace.controlspace_basis import ControlDesign, ControlNode, ControlLoopState, ControlPlant, ControlRun, ControlBinding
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

CONTROLSPACE_SEED_PAIRS = [
    ('ControlDesign', ControlDesign, SEED_CONTROL_DESIGNS),
    ('ControlNode', ControlNode, SEED_CONTROL_NODES),
    ('ControlLoopState', ControlLoopState, SEED_CONTROL_LOOP_STATES),
    # cs-4a: no plant is seeded (its numbers need a source) and no run (runs are made by trials)
    ('ControlPlant', ControlPlant, []),
    ('ControlRun', ControlRun, []),
    # cs-4b: no binding is seeded (a pot's travel and a drive's full scale are facts of one bench)
    ('ControlBinding', ControlBinding, []),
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
