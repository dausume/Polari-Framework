"""
@module mech_protection.mech_protection_basis

The INDEX of mech_protection rows (arc mpr): classes live one-per-file under objects/protection/.
"""
from mech_protection.objects.protection._shared import DETECTIONS, GUARD_STATES, RESETS, TRIPS_ON  # noqa: F401
from mech_protection.objects.protection.MechFaultGuardKind import MechFaultGuardKind  # noqa: F401
from mech_protection.objects.protection.MechFaultGuard import MechFaultGuard  # noqa: F401

MECH_PROTECTION_CLASSES = [MechFaultGuardKind, MechFaultGuard]
