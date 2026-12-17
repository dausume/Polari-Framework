"""
@module experiment_optimization.objects.experiment.ExperimentCandidate

Row class ExperimentCandidate (task 2026-12-15): one generated build of a campaign - its design choices, the gates it
passed or the reasons it was rejected, what was derived from it before any solve, and what the solves gave at each
condition corner. Written by custom/design_space.generate_candidates / evaluate.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ExperimentCandidate(treeObject):
    """What it is: ONE CANDIDATE BUILD - design choices only (workload / as-built corners and solver settings are
    kept apart), whether it can be built at all (feasibility gates with reasons), and its screened / refined results
    per condition corner, with the input version that produced them. Simulated, never measured: a measurement of a
    built candidate is an ExperimentMeasurement naming it."""

    @treeObjectInit
    def __init__(self, name: str = '', campaign_ref: str = '', adapter: str = '', key: str = '',
                 design_json: str = '{}', fixed_json: str = '{}', status: str = 'feasible',
                 gates_json: str = '[]', rejection_json: str = '[]', derived_json: str = '{}',
                 corners_json: str = '[]', results_json: str = '{}', fidelity: str = 'gate', score: float = 0.0,
                 limits_json: str = '[]', input_version: str = '', adapter_version: str = '',
                 evidence: str = 'simulated', order: int = 0, run_status: str = '', design_verdict: str = '',
                 margins_json: str = '{}', is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                    #: 'exp-cand:<campaign>:<key>'
        self.campaign_ref = campaign_ref
        self.adapter = adapter
        self.key = key                      #: stable short key of the design choices
        self.design_json = design_json      #: {design param: value} - the only optimiser-visible inputs
        self.fixed_json = fixed_json        #: the campaign's held-fixed inputs at generation time
        self.status = status                #: CANDIDATE_STATUSES
        self.gates_json = gates_json        #: [{gate, ok, why}] every gate, passed or not
        self.rejection_json = rejection_json  #: [{gate, why}] the failed ones (empty unless rejected)
        self.derived_json = derived_json    #: winding fit, turns, resistance, mass ... derived before any solve
        self.corners_json = corners_json    #: [{corner: {condition: value}, result: {...}}] per workload corner
        self.results_json = results_json    #: summary over corners (worst corner, margins)
        self.fidelity = fidelity            #: FIDELITIES: gate | screen | refined | finalist
        self.score = score                  #: the campaign target at the WORST corner (0 when not solved)
        self.limits_json = limits_json      #: what limits it (thermal, saturation, voltage headroom ...)
        self.input_version = input_version  #: hash of design + fixed + numeric settings + adapter version
        self.adapter_version = adapter_version
        self.evidence = evidence            #: always 'simulated' or 'derived' here
        self.order = order
        self.run_status = run_status        #: RUN_STATUSES; '' = written before this field: run the campaign again
        self.design_verdict = design_verdict  #: DESIGN_VERDICTS: a failing design is still a completed run
        #: {margin name: worst corner}, signed, 0 = on the limit, negative = fails. Only margins that were computed
        self.margins_json = margins_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
