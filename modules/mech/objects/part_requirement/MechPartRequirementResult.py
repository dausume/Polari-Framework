"""
@module mech.objects.part_requirement.MechPartRequirementResult

Row class MechPartRequirementResult of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPartRequirementResult(treeObject):
    """What it is: ONE FAILURE MODE OF ONE PART CHECKED UNDER ONE LOAD CASE: demand against allowable in one canonical
    unit, the margin, and the status. A pass needs bounded values AND established evidence applicability (Codex's
    rule: unknown or assumed applicability never becomes pass). A change of geometry, material state, cure or
    temperature invalidates it (geometry_hash / material_state_ref record what it was decided on)."""

    @treeObjectInit
    def __init__(self, name='', requirement_ref='', part_ref='', failure_mode='', load_case_ref='',
                 geometry_hash='', material_state_ref='', demand=None, allowable=None, margin=None, unit='',
                 evidence_applicable=False, status='unknown', reason='', assumptions_json='[]',
                 missing_inputs_json='[]', evidence_refs_json='[]', solver_ref='', is_prior=True, provenance_id='',
                 notes='', manager=None):
        self.name = name
        self.requirement_ref = requirement_ref
        self.part_ref = part_ref
        self.failure_mode = failure_mode
        self.load_case_ref = load_case_ref
        self.geometry_hash = geometry_hash
        self.material_state_ref = material_state_ref
        self.demand = demand                    #: worst-case (upper) demand, canonical unit
        self.allowable = allowable              #: worst-case (lower) allowable, same unit
        self.margin = margin
        self.unit = unit
        self.evidence_applicable = evidence_applicable
        self.status = status                    #: pass | fail | unknown | not-applicable
        self.reason = reason
        self.assumptions_json = assumptions_json
        self.missing_inputs_json = missing_inputs_json
        self.evidence_refs_json = evidence_refs_json
        self.solver_ref = solver_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
