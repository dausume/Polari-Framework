"""
@module mech_axis_specs.objects.axis.MechCandidateMatch

Row class MechCandidateMatch of the mech_axis_specs module (arc mas-1), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechCandidateMatch(treeObject):
    """What it is:
    ONE CANDIDATE FOR ONE CONCEPT ELEMENT: an open reference row (MechBeltReference / MechRailReference) checked
    against the element's load envelope. status is the worst of its parts: fails (our math or geometry says no),
    unknown (no open capacity model or value: it needs a proof test), derived-ok (our own math clears the safety
    factor, not yet tested), proven (a passed proof test is recorded in proof_ref). geometry_json holds what fits;
    capacity_json each capacity check with its margin, or why it is unknown; proof_test_json the test that would
    prove it (a static overload and a continuous run of at least one week at the spec's duty)."""

    @treeObjectInit
    def __init__(self, name: str = '', concept_ref: str = '', element_ref: str = '', role: str = '',
                 candidate_class: str = '', candidate_ref: str = '', status: str = 'unknown',
                 geometry_json: str = '{}', capacity_json: str = '[]', gaps_json: str = '[]',
                 proof_test_json: str = '{}', proof_ref: str = '', order: int = 0, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name
        self.concept_ref = concept_ref
        self.element_ref = element_ref
        self.role = role
        self.candidate_class = candidate_class
        self.candidate_ref = candidate_ref
        self.status = status
        self.geometry_json = geometry_json
        self.capacity_json = capacity_json
        self.gaps_json = gaps_json
        self.proof_test_json = proof_test_json
        self.proof_ref = proof_ref
        self.order = order
        self.provenance_id = provenance_id
        self.notes = notes
