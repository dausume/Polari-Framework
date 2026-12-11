"""
@module experiment_optimization.objects.experiment.ExperimentTarget

Row class ExperimentTarget (arc exo): a BayBE NumericalTarget as a row.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ExperimentTarget(treeObject):
    """What it is: ONE MEASURED OUTCOME A CAMPAIGN OPTIMISES - maximised, minimised or matched, with the bounds a
    desirability objective scales it over (required there) and its weight."""

    @treeObjectInit
    def __init__(self, name: str = '', campaign_ref: str = '', target: str = '', mode: str = 'MAX', low: float = 0.0,
                 high: float = 0.0, weight: float = 1.0, unit: str = '', source_field: str = '', bounds_basis: str = '',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: 'exp-target:<campaign>:<target>'
        self.campaign_ref = campaign_ref
        self.target = target
        self.mode = mode                    #: TARGET_MODES
        self.low = low                      #: desirability bounds (0, 0 = none)
        self.high = high
        self.weight = weight
        self.unit = unit
        self.source_field = source_field    #: e.g. 'result:mor' (a PlantCompositeTestResult prop)
        self.bounds_basis = bounds_basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
