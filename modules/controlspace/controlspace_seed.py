"""
@module controlspace.controlspace_seed

cs-2: the classes register with NO seeded rows. A seeded design would carry gains, limits and a period, and none of
those has a source yet: they come from a plant on a bench (cs-4) or from tuning (cs-5), never from a guess.
"""
from controlspace.controlspace_basis import ControlDesign, ControlNode, ControlLoopState

SEED_CONTROL_DESIGNS = []
SEED_CONTROL_NODES = []
SEED_CONTROL_LOOP_STATES = []

CONTROLSPACE_SEED_PAIRS = [
    ('ControlDesign', ControlDesign, SEED_CONTROL_DESIGNS),
    ('ControlNode', ControlNode, SEED_CONTROL_NODES),
    ('ControlLoopState', ControlLoopState, SEED_CONTROL_LOOP_STATES),
]
