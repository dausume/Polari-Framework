"""
@module mech_screw.objects.screw.MechScrewNut

Row class MechScrewNut of the mech_screw module (arc msr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechScrewNut(treeObject):
    """What it is: ONE NUT for a screw: plain metal, polymer, printed, spring split anti-backlash, or a ball nut with
    its ball-return and preload mechanisms (MechScrewNutMechanism rows). Engagement (turns, depth) feeds the bearing
    pressure check; ratings (PV, C, C0, accuracy) live in MechScrewPartRating rows scoped to this nut (D-msr-2)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', thread_size_ref: str = '', nut_kind: str = '', material_ref: str = '', engaged_turns: float = 0.0, engaged_depth_mm: float = 0.0, return_mechanism_ref: str = '', preload_mechanism_ref: str = '', ball_dia_mm: float = 0.0, circuits: int = 0, dims_json: str = '{}', catalog_ref: str = '', design_status: str = 'bought', basis_kind: str = '', basis_ref: str = '', basis_status: str = 'allowed', basis_note: str = '', status_checked_on: str = '', uspto_confirmed: bool = False, licence: str = '', source: str = '', source_label: str = 'V', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.thread_size_ref = thread_size_ref
        self.nut_kind = nut_kind  #: NUT_KINDS
        self.material_ref = material_ref
        self.engaged_turns = engaged_turns  #: threads in engagement; 0 = not known
        self.engaged_depth_mm = engaged_depth_mm  #: 0 = basic depth of the form
        self.return_mechanism_ref = return_mechanism_ref  #: ball nuts
        self.preload_mechanism_ref = preload_mechanism_ref
        self.ball_dia_mm = ball_dia_mm  #: 0 = not known (gap)
        self.circuits = circuits
        self.dims_json = dims_json  #: outline / flange data
        self.catalog_ref = catalog_ref
        self.design_status = design_status  #: 'bought' / 'own-design' / 'not-designed'
        self.basis_kind = basis_kind  #: BASIS_KINDS
        self.basis_ref = basis_ref
        self.basis_status = basis_status  #: BASIS_STATUSES
        self.basis_note = basis_note  #: priority / expiry / why excluded
        self.status_checked_on = status_checked_on
        self.uspto_confirmed = uspto_confirmed  #: D-msj-1: one-time USPTO check owed before commercial use
        self.licence = licence
        self.source = source  #: URL
        self.source_label = source_label  #: SOURCE_LABELS
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
