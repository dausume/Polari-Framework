"""
@module mech_faults.objects.faults.MechFaultCandidate

Row class MechFaultCandidate of the mech_faults module (arc mfd).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFaultCandidate(treeObject):
    """What it is:
    ONE POTENTIAL FAULT DERIVED FROM A SCHEMATIC: a rule applied to one subject, with the condition under which it
    happens stated in the rule's operating variable (the threshold), the stated duty it was compared with, the margin
    (threshold / duty, > 1 = room left), its status and the gaps that kept it from being evaluated. margin -1 = not
    known."""

    @treeObjectInit
    def __init__(self, name: str = '', derivation_ref: str = '', rule_ref: str = '', failure_mode_ref: str = '',
                 subject_kind: str = '', subject_ref: str = '', status: str = 'unknown', condition: str = '',
                 threshold: float = -1.0, duty: float = -1.0, unit: str = '', margin: float = -1.0,
                 consequence: str = '', rank: int = 0, gaps_json: str = '[]', detail_json: str = '{}',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<derivation>|<rule>|<subject>'
        self.derivation_ref = derivation_ref
        self.rule_ref = rule_ref
        self.failure_mode_ref = failure_mode_ref
        self.subject_kind = subject_kind
        self.subject_ref = subject_ref
        self.status = status  #: STATUSES
        self.condition = condition  #: 'stalls when the axis needs more than 412 N at low speed'
        self.threshold = threshold
        self.duty = duty
        self.unit = unit
        self.margin = margin
        self.consequence = consequence
        self.rank = rank  #: 1 = most urgent in its run (status, consequence, margin)
        self.gaps_json = gaps_json
        self.detail_json = detail_json  #: the detector's evidence (cited analysis + its numbers)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
