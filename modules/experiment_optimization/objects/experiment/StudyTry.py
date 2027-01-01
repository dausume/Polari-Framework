"""
@module experiment_optimization.objects.experiment.StudyTry

Row class StudyTry of the experiment_optimization module, one class per file. Arc std (Dustin 2026-12-31: "structure our studies and their approaches as data").
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StudyTry(treeObject):
    """ONE ATTEMPT OF A STUDY, kept whatever came of it: a failure with its reasons is a result. Found wrong later it is marked void with the reason and no longer counts; it is never deleted."""

    @treeObjectInit
    def __init__(self, name='', study_ref='', label='', analysis_ref='', params_json='{}', inputs_key='', status='', reasons_json='{}', measures_json='{}', evidence='simulated', version='', result_ref='', seconds=0.0, ran_at='', void=False, void_reason='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: Study
        self.study_ref = study_ref
        self.label = label
        self.analysis_ref = analysis_ref
        self.params_json = params_json
        #: fingerprint of analysis and inputs
        self.inputs_key = inputs_key
        #: passes | fails | error
        self.status = status
        #: why it failed
        self.reasons_json = reasons_json
        #: JSON {StudyMeasure: value}
        self.measures_json = measures_json
        #: measured | simulated | derived
        self.evidence = evidence
        #: what the analysis says of its own version
        self.version = version
        #: row or file with the whole answer, where one is kept
        self.result_ref = result_ref
        self.seconds = seconds
        self.ran_at = ran_at
        self.void = void
        self.void_reason = void_reason
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
