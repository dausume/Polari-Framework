"""
@module simulations.design_space_run

DesignSpaceRun (mpe-18): one exploration of a DesignSpaceDefinition. Advanced in bounded batches by
simulations.design_space_runner.step_run: each batch replays the definition's plan with a fixed RNG seed, answering
already-evaluated points from this run's DesignSpacePoint rows (memo) and evaluating new ones until the batch budget
is spent; every new point and this row's counters are saved as they happen. A killed process therefore loses at most
the batch in flight, and the next step resumes from the stored points (deterministic replay). On completion the
LimitStateSurface rows are written (design_space_ref = this run), the report stored, and points pruned per the policy.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class DesignSpaceRun(treeObject):
    """One run of a design space: state, counters, policy, report."""

    @treeObjectInit
    def __init__(self, name='', definition_ref='', state='pending', rng_seed=0, evaluated=0, viable=0,
                 stored_points=0, batches=0, last_batch_new=0, phase='', started_at='', updated_at='',
                 finished_at='', error='', persist_policy_json='{}', storage_estimate_json='{}', report_json='{}',
                 surfaces_json='[]', pruned_points=0, provenance='', manager=None):
        self.name = name
        self.definition_ref = definition_ref
        #: pending | running | complete | failed | canceled
        self.state = state
        #: the Explorer's RNG seed: replay is deterministic given it and the stored evaluations
        self.rng_seed = rng_seed
        #: points evaluated so far (all, stored or not) and of those, viable (every mode passes)
        self.evaluated = evaluated
        self.viable = viable
        #: DesignSpacePoint rows currently stored for this run
        self.stored_points = stored_points
        self.batches = batches
        self.last_batch_new = last_batch_new
        #: the plan op the last batch stopped in (e.g. '2:expand w_p_mm +1')
        self.phase = phase
        self.started_at = started_at
        self.updated_at = updated_at
        self.finished_at = finished_at
        self.error = error
        #: the resolved keep policy (definition default + run override)
        self.persist_policy_json = persist_policy_json
        #: {bytesPerPoint, plannedEvaluations, estimatedBytes, basis} before / during the run
        self.storage_estimate_json = storage_estimate_json
        #: Explorer.report(): counts by first failure, largest viable, boundaries, sensitivities, expansions
        self.report_json = report_json
        #: names of the LimitStateSurface rows this run wrote
        self.surfaces_json = surfaces_json
        self.pruned_points = pruned_points
        self.provenance = provenance
