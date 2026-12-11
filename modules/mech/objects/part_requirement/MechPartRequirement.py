"""
@module mech.objects.part_requirement.MechPartRequirement

Row class MechPartRequirement of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPartRequirement(treeObject):
    """What it is: WHAT A GROUP OF PARTS MUST DO TO SUCCEED, and what is still missing to show it (Codex's
    part-success contract, 2026-12-09, as rows 2026-12-10). One row per part role in one design or study: the parts,
    the role, the classification axes kept separate (magnetic order / electrical / structural), the material
    properties needed, how demand is derived, the success criterion, the engines that can answer it, and the missing
    evidence. `status` stays 'unknown' until MechPartRequirementResult rows decide it."""

    @treeObjectInit
    def __init__(self, name='', subject_ref='', role='', part_refs_json='[]', classification_json='{}',
                 required_properties_json='[]', demand_derivation='', success_criterion='', engine_refs_json='[]',
                 missing_evidence_json='[]', status='unknown', tolerance_bounds_json='', uncertainty_bounds_json='',
                 material_condition='', order=0, source='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.subject_ref = subject_ref                      #: the design / study the parts belong to
        self.role = role
        self.part_refs_json = part_refs_json
        self.classification_json = classification_json
        self.required_properties_json = required_properties_json   #: canonical property keys (VOCAB) where they exist
        self.demand_derivation = demand_derivation
        self.success_criterion = success_criterion
        self.engine_refs_json = engine_refs_json
        self.missing_evidence_json = missing_evidence_json
        self.status = status                                #: pass | fail | unknown | not-applicable
        self.tolerance_bounds_json = tolerance_bounds_json  #: bounded, from route/grade rows ('' = not set)
        self.uncertainty_bounds_json = uncertainty_bounds_json   #: reducible, may be unbounded; never mixed with tolerance
        self.material_condition = material_condition
        self.order = order
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
