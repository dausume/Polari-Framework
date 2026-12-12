"""
@module mech_faults.objects.faults.MechFaultScore

Row class MechFaultScore of the mech_faults module (arc mfd).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFaultScore(treeObject):
    """What it is:
    A PERSON'S STATED FMEA SCORES for one rule on one subject (D-mfd-3: the RPN is an optional view): severity,
    occurrence and detection, each 1-10, who stated them and why. They are judgement inputs, never derived; a candidate
    with no score row (or a 0 = not stated) has no RPN."""

    @treeObjectInit
    def __init__(self, name: str = '', rule_ref: str = '', subject_ref: str = '', severity: int = 0,
                 occurrence: int = 0, detection: int = 0, stated_by: str = '', basis_note: str = '',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'mfd-score:<rule>|<subject>'
        self.rule_ref = rule_ref
        self.subject_ref = subject_ref
        self.severity = severity
        self.occurrence = occurrence
        self.detection = detection
        self.stated_by = stated_by
        self.basis_note = basis_note
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
