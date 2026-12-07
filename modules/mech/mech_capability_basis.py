"""
@module mech.mech_capability_basis

Manufacturing capabilities as object-tree rows (DATA_MODEL_ALIGNMENT_PLAN §1a, slice dma-3): a capability is what one
tool can do; each of its limits is one ManufacturingLimit row with a basis and a source (R-7).
"""
from mech.objects.manufacturing.ManufacturingCapability import ManufacturingCapability
from mech.objects.manufacturing.ManufacturingLimit import ManufacturingLimit
