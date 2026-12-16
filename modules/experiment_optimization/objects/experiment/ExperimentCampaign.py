"""
@module experiment_optimization.objects.experiment.ExperimentCampaign

Row class ExperimentCampaign (arc exo): baybe.Campaign as a row (its parameters, targets and measurements are rows
that name it).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ExperimentCampaign(treeObject):
    """What it is: ONE EXPERIMENT CAMPAIGN - the knobs being tuned (ExperimentParameter), what is optimised
    (ExperimentTarget) and the results so far (ExperimentMeasurement, plus any pulled from a measurement source), from
    which the next batch of experiments is recommended (BayBE, optional engine)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', domain: str = '', objective: str = 'single',
                 batch_size: int = 3, measurement_source: str = '', scope_ref: str = '', adapter: str = '',
                 max_candidates: int = 0, fixed_json: str = '{}', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                            #: 'exp:<kebab>'
        self.display_name = display_name
        self.domain = domain                        #: the module the campaign serves, e.g. plant_composites
        self.objective = objective                  #: OBJECTIVES: single (one target) or desirability (several)
        self.batch_size = batch_size                #: experiments recommended per round (default)
        self.measurement_source = measurement_source  #: '' (rows only) or 'plant_composites.press-runs'
        self.scope_ref = scope_ref                  #: what the source is narrowed to (e.g. a feedstock family)
        #: 'module.path:ADAPTER' (design_space): the domain's feasibility gates + solver for generated candidates.
        #: '' = an exo-1 campaign (measurements only, BayBE over the parameter product as before)
        self.adapter = adapter
        self.max_candidates = max_candidates        #: cap on the generated block (0 = MAX_BLOCK); over it is refused
        #: held fixed for every candidate (topology, driver, load, voltage, cooling, allowable winding T ...)
        self.fixed_json = fixed_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
