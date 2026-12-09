"""Search/duty contract; numeric engineering policy is always explicit."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBeltSearchSpec(treeObject):
    """Inputs for bounded geometry search with an optional single finite-envelope duty.

    MechLoadCase already owns inertia/loss data. Duty entries reference those
    rows and specify speed targets, continuous/peak torque, acceleration,
    reversals, temperature, hours/cycles and allowed position loss in SI,
    with sources/conditions. An omitted quantity means unknown, never zero.
    The execution adapter must validate/freeze these fields before searching.
    """

    @treeObjectInit
    def __init__(self, name='', revision='', definition_ref='', duty_cases_json='[]',
                 candidate_domains_json='{}', score_concept_ref='', score_revision='',
                 required_checks_json='[]', budget=0, policy_provenance='',
                 notes='', metric_bindings_json='{}', manager=None):
        self.name = name
        self.revision = revision
        self.definition_ref = definition_ref
        self.duty_cases_json = duty_cases_json
        # Explicit lists of driver/driven/belt variant names and adjustment
        # alternatives; no implicit Cartesian-domain truncation permitted.
        self.candidate_domains_json = candidate_domains_json
        self.score_concept_ref = score_concept_ref
        self.score_revision = score_revision
        # Named mandatory checks with explicit limits and policy/source basis.
        # Missing required evidence is provisional; a known failure is failed.
        self.required_checks_json = required_checks_json
        self.budget = budget
        self.policy_provenance = policy_provenance
        # Map each ScoreTerm name to {metric, transform: identity|absolute-error,
        # target (absolute-error only)}. Units come from the metric registry.
        # One finite-envelope-case duty may provide output speed/tracking error
        # and phase-current metrics; multi-duty aggregation is not inferred.
        self.metric_bindings_json = metric_bindings_json
        self.notes = notes
