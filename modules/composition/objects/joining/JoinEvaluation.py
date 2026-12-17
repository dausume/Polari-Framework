"""
@module composition.objects.joining.JoinEvaluation

Row class JoinEvaluation of the composition module (arc join).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JoinEvaluation(treeObject):
    """What it is: ONE RUN of the check for one joint and one process. `run_status` says whether the run finished;
    `results_json` says, per criterion, whether the DESIGN meets it. A design that fails is a COMPLETED run: its margins
    are kept so failures can be mapped into the design space. The same inputs give the same row; changed inputs, a new one."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 requirement_ref: str = '',
                 process_ref: str = '',
                 run_status: str = '',
                 run_note: str = '',
                 governing_verdict: str = '',
                 by_source_json: str = '{}',
                 results_json: str = '[]',
                 design_point_json: str = '{}',
                 failure_mode_refs_json: str = '[]',
                 evidence: str = 'derived',
                 input_version: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.requirement_ref = requirement_ref
        self.process_ref = process_ref
        self.run_status = run_status  #: RUN_STATUSES: completed | refused | error
        self.run_note = run_note
        self.governing_verdict = governing_verdict  #: VERDICTS over the joint's governing standards only; '' = none named
        self.by_source_json = by_source_json  #: {JoinSource: verdict}, never blended
        self.results_json = results_json  #: [{criterion, source, quantity, value, limit, unit, margin, verdict, why, failure_mode}]
        self.design_point_json = design_point_json  #: the numbers it ran at, for fitting
        self.failure_mode_refs_json = failure_mode_refs_json  #: FailureModeDefinition names of the failed criteria
        self.evidence = evidence  #: derived | simulated | measured
        self.input_version = input_version  #: hash of inputs and criteria
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
