"""
@module mech_gearbox.mech_gearbox_basis

The INDEX of mech_gearbox rows: classes live one-per-file under objects/gearbox/; this file re-exports them.
"""
from mech_gearbox.objects.gearbox import (MechanicalGearboxDefinition, MechanicalGearboxSpace,  # noqa: F401
                                          MechanicalGearboxCandidate, MechanicalGearDrawing,
                                          MechanicalGearToothGenerator)

MECH_GEARBOX_CLASSES = [MechanicalGearboxDefinition, MechanicalGearboxSpace, MechanicalGearboxCandidate,
                        MechanicalGearDrawing, MechanicalGearToothGenerator]
