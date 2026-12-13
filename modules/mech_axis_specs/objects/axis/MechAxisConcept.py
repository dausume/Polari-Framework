"""
@module mech_axis_specs.objects.axis.MechAxisConcept

Row class MechAxisConcept of the mech_axis_specs module (arc mas-1), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechAxisConcept(treeObject):
    """What it is:
    AN ABSTRACT AXIS SCHEMATIC FOR ONE SPEC: the kinds of guide and drive and how they are arranged, with no part
    chosen. guide_kind is a mech guide kind (mech-guide:profile-rail | mech-guide:round-rod-bushing), with rails
    (or rods), carriages_per_rail (or bushings per rod) and the spacings that turn moments into block loads.
    drive_kind is mech-drive:belt-linear in layout open-ends-clamped: the belt's two ends clamp to the carriage, one
    drive pulley at one end, one idler at the other, with the stated wrap angles. pretension_factor k sets the
    belt pretension T0 = k F / 2, so the slack strand never goes slack while k >= 1 (our rule). static_safety_factor
    is the margin a derived capacity must clear. mas-derive writes one MechConceptElement per element with its load
    envelope; mas-match writes the MechCandidateMatch rows and the summary in derived_json."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', spec_ref: str = '', guide_kind: str = '',
                 rails: int = 1, carriages_per_rail: int = 1, carriage_spacing_mm: float = 0.0,
                 rail_spacing_mm: float = 0.0, drive_kind: str = 'mech-drive:belt-linear',
                 belt_layout: str = 'open-ends-clamped', drive_wrap_deg: float = 180.0,
                 idler_wrap_deg: float = 180.0, pretension_factor: float = 1.25, static_safety_factor: float = 2.0,
                 status: str = 'unsolved', derived_json: str = '{}', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.spec_ref = spec_ref
        self.guide_kind = guide_kind
        self.rails = rails
        self.carriages_per_rail = carriages_per_rail
        self.carriage_spacing_mm = carriage_spacing_mm
        self.rail_spacing_mm = rail_spacing_mm
        self.drive_kind = drive_kind
        self.belt_layout = belt_layout
        self.drive_wrap_deg = drive_wrap_deg
        self.idler_wrap_deg = idler_wrap_deg
        self.pretension_factor = pretension_factor
        self.static_safety_factor = static_safety_factor
        self.status = status
        self.derived_json = derived_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
