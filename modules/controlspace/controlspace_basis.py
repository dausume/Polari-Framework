"""
@module controlspace.controlspace_basis

The INDEX of controlspace rows (CONTROL_SPACE_PLAN cs-2).

@consumers controlspace.controlspace_seed, controlspace.custom.control_sim (reads the rows by table), polariServer
"""
from controlspace.objects.control import (ControlDesign, ControlNode, ControlLoopState, ControlPlant,  # noqa: F401
                                          ControlRun, ControlBinding, ControlProgramPart, ControlTimingProfile)

CONTROLSPACE_CLASSES = [ControlDesign, ControlNode, ControlLoopState, ControlPlant, ControlRun, ControlBinding, ControlProgramPart,
                        ControlTimingProfile]
