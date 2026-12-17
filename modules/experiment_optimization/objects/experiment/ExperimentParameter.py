"""
@module experiment_optimization.objects.experiment.ExperimentParameter

Row class ExperimentParameter (arc exo): a BayBE parameter (NumericalContinuousParameter, NumericalDiscreteParameter,
CategoricalParameter) as a row.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ExperimentParameter(treeObject):
    """What it is: ONE KNOB OF A CAMPAIGN - continuous (low..high), discrete (values) or categorical (values), with
    where its bounds came from and which source field fills it in measurements pulled from a measurement source."""

    @treeObjectInit
    def __init__(self, name: str = '', campaign_ref: str = '', param: str = '', kind: str = 'numerical-continuous',
                 low: float = 0.0, high: float = 0.0, values_json: str = '[]', unit: str = '', source_field: str = '',
                 bounds_basis: str = '', order: int = 0, role: str = 'design', levels_json: str = '[]', is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                    #: 'exp-param:<campaign>:<param>'
        self.campaign_ref = campaign_ref    #: ExperimentCampaign
        self.param = param                  #: the parameter's name inside the campaign
        self.kind = kind                    #: PARAMETER_KINDS
        self.low = low                      #: continuous bounds
        self.high = high
        self.values_json = values_json      #: discrete / categorical values
        self.unit = unit
        self.source_field = source_field    #: e.g. 'run:pressure_max_MPa', 'layup:feedstock' (measurement source)
        self.bounds_basis = bounds_basis    #: where low / high / values came from
        self.order = order
        #: PARAMETER_ROLES: design (an optimiser choice) | condition (workload / as-built corner, run for every
        #: candidate) | numeric (solver setting, a convergence axis). Default design keeps exo-1 campaigns unchanged.
        self.role = role
        #: deterministic levels of a CONTINUOUS design parameter for the bounded generator (default low, mid, high)
        self.levels_json = levels_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
