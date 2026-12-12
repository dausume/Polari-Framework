"""
@module thermal_schematics.objects.thermal.ThermalEnvironment

Row class ThermalEnvironment of the thermal_schematics module (arc tsc, AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalEnvironment(treeObject):
    """What it is:
    THE SURROUNDINGS A SCHEMATIC RUNS IN: the ambient temperature range (both ends are solved), cited or stated.
    `given` says which ends are given (0 C is a real temperature)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', ambient_min_C: float = 0.0,
                 ambient_max_C: float = 0.0, given: str = '', source: str = '', basis_note: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thermal-env:<key>'
        self.display_name = display_name
        self.ambient_min_C = ambient_min_C
        self.ambient_max_C = ambient_max_C
        self.given = given  #: 'min,max' | 'min' | 'max'
        self.source = source  #: citation or stated-by
        self.basis_note = basis_note
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
