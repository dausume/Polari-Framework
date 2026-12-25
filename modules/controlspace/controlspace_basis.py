"""
@module controlspace.controlspace_basis

The INDEX of controlspace rows (CONTROL_SPACE_PLAN cs-2).

@consumers controlspace.controlspace_seed, controlspace.custom.control_sim (reads the rows by table), polariServer
"""
from controlspace.objects.control import ControlDesign, ControlNode, ControlLoopState  # noqa: F401

CONTROLSPACE_CLASSES = [ControlDesign, ControlNode, ControlLoopState]
