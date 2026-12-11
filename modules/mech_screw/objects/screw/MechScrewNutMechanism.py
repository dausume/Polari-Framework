"""
@module mech_screw.objects.screw.MechScrewNutMechanism

Row class MechScrewNutMechanism of the mech_screw module (arc msr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechScrewNutMechanism(treeObject):
    """What it is: ONE WAY A NUT RETURNS ITS BALLS, TAKES UP BACKLASH OR IS PRELOADED: external tube, internal insert,
    through the screw, axial deflector, end cap; double nut, offset lead, deformed nut, resin-set; spring split nut.
    Each row cites the expired patent (or open text) that discloses it, so our own nuts can be designed from it
    (D-msr-4)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', category: str = '', description: str = '', design_notes_json: str = '{}', basis_kind: str = '', basis_ref: str = '', basis_status: str = 'allowed', basis_note: str = '', status_checked_on: str = '', uspto_confirmed: bool = False, licence: str = '', source: str = '', source_label: str = 'V', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'nut-mech:return-external-tube', ...
        self.display_name = display_name
        self.category = category  #: MECHANISM_CATEGORIES
        self.description = description
        self.design_notes_json = design_notes_json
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
