"""
@module mech.mech_extrusion_basis

Configurable extrusion profiles as object-tree rows (custom/extrusion_rows over custom/families/extrusion_lattice):
systems, side kinds and support kinds are the choices; a profile's cells, sides and boundaries are elements whose
kind is one of those choices; parameters are its numeric controls; slots are the interface features it exposes.
"""
from mech.objects.extrusion.MechExtrusionSystem import MechExtrusionSystem
from mech.objects.extrusion.MechExtrusionSideKind import MechExtrusionSideKind
from mech.objects.extrusion.MechExtrusionSupportKind import MechExtrusionSupportKind
from mech.objects.extrusion.MechExtrusionProfile import MechExtrusionProfile
from mech.objects.extrusion.MechExtrusionElement import MechExtrusionElement
from mech.objects.extrusion.MechExtrusionParameter import MechExtrusionParameter
from mech.objects.extrusion.MechExtrusionSlot import MechExtrusionSlot
from mech.objects.extrusion.MechExtrusionBeam import MechExtrusionBeam
from mech.objects.extrusion.MechExtrusionSegment import MechExtrusionSegment
from mech.objects.extrusion.MechExtrusionTransition import MechExtrusionTransition
from mech.objects.extrusion.MechExtrusionSlotRun import MechExtrusionSlotRun
from mech.objects.extrusion.MechExtrusionSegmentCell import MechExtrusionSegmentCell
from mech.objects.extrusion.MechExtrusionFitting import MechExtrusionFitting
