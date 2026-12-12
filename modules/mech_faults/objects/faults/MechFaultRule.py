"""
@module mech_faults.objects.faults.MechFaultRule

Row class MechFaultRule of the mech_faults module (arc mfd).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFaultRule(treeObject):
    """What it is:
    ONE WAY A MECHANICAL SCHEMATIC CAN FAIL, AS DATA: which schematic things it applies to (a subject kind, and for
    network elements the element kinds), the failure mode it raises (composition FailureModeDefinition), the existing
    check that decides it (`detector`, a key of mech_faults.custom.fault_derivation.DETECTORS, each wrapping an existing
    analysis), the operating variable its threshold is stated in, what the fault looks like on a running machine, and
    the guards and revisions that can contain or remove it. A new rule over an existing detector needs no code."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', subject_kind: str = '', applies_to_json: str = '[]',
                 detector: str = '', failure_mode_ref: str = '', condition_var: str = '', condition_unit: str = '',
                 observable: str = '', detection_json: str = '[]', firmware_techniques_json: str = '[]',
                 guard_kinds_json: str = '[]', revision_kinds_json: str = '[]', consequence: str = '',
                 evaluated_by: str = '', basis_note: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name  #: 'mfd-rule:<kebab>'
        self.display_name = display_name
        self.subject_kind = subject_kind  #: SUBJECT_KINDS
        self.applies_to_json = applies_to_json  #: element kind names for network-element rules ([] = any)
        self.detector = detector  #: DETECTORS key
        self.failure_mode_ref = failure_mode_ref  #: FailureModeDefinition
        self.condition_var = condition_var  #: the operating variable the threshold is stated in (force, speed ...)
        self.condition_unit = condition_unit
        self.observable = observable  #: what a running machine shows when it happens
        self.detection_json = detection_json  #: sensing channels that can see it (mfd-2 turns them into suggestions)
        self.firmware_techniques_json = firmware_techniques_json  #: firmwarefaults Technique names it leans on
        self.guard_kinds_json = guard_kinds_json  #: MechFaultGuardKind names that can contain it
        self.revision_kinds_json = revision_kinds_json  #: REVISION_KINDS that can remove it
        self.consequence = consequence  #: CONSEQUENCES
        self.evaluated_by = evaluated_by  #: the AnalysisDefinition the detector wraps
        self.basis_note = basis_note
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
