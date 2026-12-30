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
    it costs, and two separate verdicts. FEASIBLE (at all, given any time): a model the substrate cannot hold is
    infeasible at any time. PRACTICAL (worth doing as asked): one that fits but takes longer than `practical_days` of
    continuous running is feasible but impractical; one past max_days or max_usd is feasible but over its limit.
    The same two verdicts a third time for FINE-TUNING a pretrained model of that size (QLoRA, finetune_tokens). RUNNING it is a separate verdict (AIU): on run_substrate (default: the training one), the
    highest precision that holds the model and decodes at least min_tokens_per_s.

    substrate_kind / substrate: 'offer' + a ComputeOffer name, 'node' + a NodeComputeReading node name, or 'isle'
    (every recorded node together, sharded over the network at ai-capacity's efficiency). count > 1 makes an
    offer or node a cluster of that many over link_gbps. 'benchmark' + a node: its MEASURED rates. 'cluster' +
    members ('offer:a*2, offer:b, benchmark:box'): different cards together over link_gbps (data parallel when every
    member holds the model, else equal shards; across GPU vendors the collectives go over gloo)."""

    @treeObjectInit
    def __init__(self, name: str = '', model_name: str = '', params: float = 0.0, tokens: float = 0.0,
                 tokens_per_param: float = 20.0, substrate_kind: str = 'offer', substrate: str = '',
                 stack: str = 'tuned', buffer: float = 1.2, headroom: float = 0.7, max_days: float = 0.0,
                 max_usd: float = 0.0, practical_days: float = 14.0, kwh_price: float = 0.15,
                 usd_per_eur: float = 1.10, run_substrate_kind: str = '', run_substrate: str = '',
                 min_tokens_per_s: float = 5.0, finetune_tokens: float = 1e8, count: float = 1.0,
                 link_gbps: float = 1.0, step_tokens: float = 524288.0, micro_tokens: float = 16384.0, sync_every: float = 1.0, link_efficiency: float = 0.9,
                 slow_factor: float = 2.0, usd_per_day: float = 0.0,
                 is_prior: bool = False,
                 notes: str = '', manager=None):
        self.name = name
        #: What is being trained (free text: an architecture, a task).
        self.model_name = model_name
        #: Parameters to train.
        self.params = params
        #: Tokens to train on (0 = tokens_per_param x params).
        self.tokens = tokens
        #: 20 = compute-optimal (Hoffmann et al. 2022).
        self.tokens_per_param = tokens_per_param
        #: offer | node | isle | benchmark | cluster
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
        #: Longer than this many days of continuous running is impractical (still feasible). Default 14.
        self.practical_days = practical_days
        self.kwh_price = kwh_price
        self.usd_per_eur = usd_per_eur
        #: Where the trained model RUNS ('' = where it trains): offer | node | isle, and its name. Running is judged
        #: apart from training (AIU, not ATU): it may run on a machine that could never train it.
        self.run_substrate_kind = run_substrate_kind
        self.run_substrate = run_substrate
        #: The slowest acceptable decoding, tokens a second (a control loop: decisions a second x tokens a decision).
        self.min_tokens_per_s = min_tokens_per_s
        #: FINE-TUNING (the third verdict): tokens to fine-tune a pretrained model of `params` on, QLoRA, on the
        #: training substrate. Default 100M.
        self.finetune_tokens = finetune_tokens
        #: A CLUSTER of `count` copies of the offer or node, joined by a `link_gbps` network (default 1 Gb/s,
        #: home Ethernet). A model one copy holds trains data-parallel (gradients synced once per step of
        #: step_tokens, default 0.5M); a larger one trains sharded (ZeRO-3 / FSDP: weights gathered every
        #: micro-batch of micro_tokens a member). The network's share of each step is paid out of the rate.
        self.count = count
        self.link_gbps = link_gbps
        self.step_tokens = step_tokens
        self.micro_tokens = micro_tokens
        #: Data parallel syncs every step (1); > 1 is LOCAL SGD: a sync every that many steps, the network cost
        #: divided by it, convergence somewhat slower per token (not priced: keep the buffer).
        self.sync_every = sync_every
        #: The share of the link a collective gets (0.9 by rule; the worker's /collective measures it).
        self.link_efficiency = link_efficiency
        #: Practical-slow up to slow_factor x practical_days (2; 1 = a hard line).
        self.slow_factor = slow_factor
        #: What a day sooner is worth, USD: weighs cost against time in the trade-off (0 = not weighed).
        self.usd_per_day = usd_per_day
        self.is_prior = is_prior
        self.notes = notes
