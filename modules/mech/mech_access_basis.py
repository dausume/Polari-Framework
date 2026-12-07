"""
@module mech.mech_access_basis

Tool access per profile as object-tree rows (DATA_MODEL_ALIGNMENT_PLAN §1a, EMBEDDED_PLAN_SET_REVIEW_R1 R-9 / R-10,
slice dma-6): an AccessProfile is a named set of access with its held sign-offs; each ToolAccess row says how that
profile can use one ManufacturingCapability.
"""
from mech.objects.access.AccessProfile import AccessProfile
from mech.objects.access.ToolAccess import ToolAccess
