"""
@module experiment_optimization.objects.experiment.ExperimentMeasurement

Row class ExperimentMeasurement (arc exo): one row of a BayBE measurements table.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ExperimentMeasurement(treeObject):
    """What it is: ONE EXPERIMENT DONE - the parameter values it ran at and the target values it gave, entered by
    hand (measurements pulled from a measurement source are read live, not copied here)."""

    @treeObjectInit
    def __init__(self, name: str = '', campaign_ref: str = '', params_json: str = '{}', targets_json: str = '{}',
                 source_ref: str = '', measured_on: str = '', evidence: str = 'measured', input_version: str = '',
                 units_json: str = '{}', candidate_ref: str = '', operator_ref: str = '', is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                    #: 'exp-meas:<campaign>:<n>'
        self.campaign_ref = campaign_ref
        self.params_json = params_json      #: {param: value}
        self.targets_json = targets_json    #: {target: value}
        self.source_ref = source_ref        #: lab sheet / run the values came from
        self.measured_on = measured_on
        self.evidence = evidence            #: EVIDENCE: measured | simulated | derived (never shown as measured)
        self.input_version = input_version  #: hash of the inputs it ran at (design_space.input_version)
        self.units_json = units_json        #: {param or target: unit}
        self.candidate_ref = candidate_ref  #: ExperimentCandidate it measured, if generated
        self.operator_ref = operator_ref    #: who / which build (repeatability campaigns)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
