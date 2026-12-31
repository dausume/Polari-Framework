"""
@module experiment_optimization.objects.experiment.Study

Row class Study of the experiment_optimization module, one class per file. Arc std (Dustin 2026-12-31: "structure our studies and their approaches as data").
"""
from objectTreeDecorators import treeObject, treeObjectInit


class Study(treeObject):
    """ONE QUESTION ASKED BY TRYING: what is asked and what it serves, the approach, what is run with which inputs, by what it is judged. Its attempts are StudyTry rows, what was concluded StudyFinding rows."""

    @treeObjectInit
    def __init__(self, name='', question='', kind='', serves='', subject_refs_json='[]', approach_ref='', analysis_ref='', fixed_json='{}', cases_json='[]', axes_json='[]', measure_refs_json='[]', passes_json='{}', reason_path='', follows_ref='', state='open', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.question = question
        #: boundary: how far does it go | optimum | comparison | sensitivity | check: another model on the same case
        self.kind = kind
        #: the decision or product it is for
        self.serves = serves
        #: JSON [names of rows it is about]
        self.subject_refs_json = subject_refs_json
        #: StudyApproach
        self.approach_ref = approach_ref
        #: AnalysisDefinition a try runs; empty = tries come from elsewhere
        self.analysis_ref = analysis_ref
        #: JSON inputs the same in every try
        self.fixed_json = fixed_json
        #: approach cases: JSON [{label, params}]
        self.cases_json = cases_json
        #: approach grid: JSON [{param, values}]; approach edge: one {param, low, high, step}, passing at low
        self.axes_json = axes_json
        #: JSON [StudyMeasure], the first is the one that ranks
        self.measure_refs_json = measure_refs_json
        #: JSON {path, is: [..] | least: x | most: x}: when a try counts as passed; empty = every answer passes
        self.passes_json = passes_json
        #: where in a failed answer the reasons stand
        self.reason_path = reason_path
        #: the Study this one came out of
        self.follows_ref = follows_ref
        #: open | running | done | dropped
        self.state = state
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
