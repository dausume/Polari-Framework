"""
@module mech_axis_specs.objects.axis.MechRollingPair

Row class MechRollingPair of the mech_axis_specs module (arc mas-9), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechRollingPair(treeObject):
    """What it is:
    ONE WHEEL-ON-SURFACE PAIR AND ITS ROLLING RESISTANCE, from an open source only (D-mas-18): the dimensionless
    coefficient as a range (crr_min / crr_max, F = C_rr N) and, where the source gives it, the length coefficient
    b_mm (F = N b / r). Planning uses crr_max. A pair with no open value keeps -1 and the planner says unknown and
    asks for a pull test."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', wheel: str = '', surface: str = '',
                 crr_min: float = -1.0, crr_max: float = -1.0, b_mm: float = -1.0, source: str = '',
                 licence: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.wheel = wheel
        self.surface = surface
        self.crr_min = crr_min
        self.crr_max = crr_max
        self.b_mm = b_mm
        self.source = source
        self.licence = licence
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
