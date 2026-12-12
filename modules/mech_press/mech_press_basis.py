"""
@module mech_press.mech_press_basis

The INDEX of mech_press rows (arc mfd, mfd-4): classes live one-per-file under objects/press/.
"""
from mech_press.objects.press._shared import COMPONENT_KINDS, COOLING, DRIVES, KNOBS, LIMITS  # noqa: F401
from mech_press.objects.press.MechPressComponent import MechPressComponent  # noqa: F401
from mech_press.objects.press.MechPressDesign import MechPressDesign  # noqa: F401

MECH_PRESS_CLASSES = [MechPressComponent, MechPressDesign]
