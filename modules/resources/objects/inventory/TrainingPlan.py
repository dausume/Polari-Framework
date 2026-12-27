"""
@module resources.objects.inventory.TrainingPlan

Row class TrainingPlan of the resources module, one class per file (aic-6). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TrainingPlan(treeObject):
    """A PLAN TO TRAIN ONE MODEL ON ONE SUBSTRATE, made without code (a row: fill it in the UI, or `pol resources
    train-plan ... --save`). resources-training-plan estimates it in AI units on the substrate chosen: the job's ATU
    (parameters x tokens / 1e18), with a safety buffer (default 1.2x the bare minimum), the time it takes there, what
    it costs, and whether it is feasible AT ALL: a model the substrate cannot hold is infeasible at any time, one
    that takes longer than `practical_months` of continuous running is impractical, one past max_days or max_usd
    misses its limit.

    substrate_kind / substrate: 'offer' + a ComputeOffer name, 'node' + a NodeComputeReading node name, or 'isle'
    (every recorded node together, sharded over the network at ai-capacity's efficiency)."""

    @treeObjectInit
    def __init__(self, name: str = '', model_name: str = '', params: float = 0.0, tokens: float = 0.0,
                 tokens_per_param: float = 20.0, substrate_kind: str = 'offer', substrate: str = '',
                 stack: str = 'tuned', buffer: float = 1.2, headroom: float = 0.7, max_days: float = 0.0,
                 max_usd: float = 0.0, practical_months: float = 12.0, kwh_price: float = 0.15,
                 usd_per_eur: float = 1.10, is_prior: bool = False, notes: str = '', manager=None):
        self.name = name
        #: What is being trained (free text: an architecture, a task).
        self.model_name = model_name
        #: Parameters to train.
        self.params = params
        #: Tokens to train on (0 = tokens_per_param x params).
        self.tokens = tokens
        #: 20 = compute-optimal (Hoffmann et al. 2022).
        self.tokens_per_param = tokens_per_param
        #: offer | node | isle
        self.substrate_kind = substrate_kind
        #: The ComputeOffer name or node name ('' for isle).
        self.substrate = substrate
        #: tuned (best published efficiency) | stock (untuned public PyTorch)
        self.stack = stack
        #: Multiplier on the bare-minimum estimate (default 1.2: restarts, evaluation, checkpoints, slack).
        self.buffer = buffer
        self.headroom = headroom
        #: Deadline in days (0 = none).
        self.max_days = max_days
        #: Money limit in USD (0 = none).
        self.max_usd = max_usd
        #: Longer than this many months of continuous running is called impractical.
        self.practical_months = practical_months
        self.kwh_price = kwh_price
        self.usd_per_eur = usd_per_eur
        self.is_prior = is_prior
        self.notes = notes
