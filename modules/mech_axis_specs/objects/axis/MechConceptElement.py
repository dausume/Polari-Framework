"""
@module mech_axis_specs.objects.axis.MechConceptElement

Row class MechConceptElement of the mech_axis_specs module (arc mas-1), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechConceptElement(treeObject):
    """What it is:
    ONE ELEMENT OF AN AXIS CONCEPT AND THE LOADS IT MUST CARRY, derived by mas-derive from the spec ranges through
    equation rows (never typed in). role belt | drive-pulley | idler | guide. envelope_json holds the worst-case
    values over every corner of the spec ranges: for the belt the drive force range, pretension and the tight and
    slack strand tensions; for a pulley the hub load and the torque per metre of pitch diameter; for the guide the
    load per block and the pitch and roll moments; for all, the strokes and travel over the life. basis_json names
    the equation rows used; gaps_json what the spec did not give."""

    @treeObjectInit
    def __init__(self, name: str = '', concept_ref: str = '', role: str = '', envelope_json: str = '{}',
                 basis_json: str = '[]', gaps_json: str = '[]', order: int = 0, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name
        self.concept_ref = concept_ref
        self.role = role
        self.envelope_json = envelope_json
        self.basis_json = basis_json
        self.gaps_json = gaps_json
        self.order = order
        self.provenance_id = provenance_id
        self.notes = notes
