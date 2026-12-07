"""
@module mech.objects.access

The tool-access rows of mech, one class per file: AccessProfile (a named set of access, R-9, with its held
sign-offs, R-10) and ToolAccess (one profile's access to one capability). DATA_MODEL_ALIGNMENT_PLAN §1a, slice dma-6.
"""
from mech.objects.access.AccessProfile import AccessProfile  # noqa: F401
from mech.objects.access.ToolAccess import ToolAccess  # noqa: F401
