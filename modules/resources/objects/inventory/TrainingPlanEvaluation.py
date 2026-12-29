"""
@module resources.objects.inventory.TrainingPlanEvaluation

Row class TrainingPlanEvaluation of the resources module, one class per file (aic-9). The class docstring below is
the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TrainingPlanEvaluation(treeObject):
    """WHAT ONE TRAINING PLAN CAME TO, the last time it was evaluated (`resources-training-plan-evaluate`): its
    three verdicts (train from scratch, fine-tune, run), each feasible / practical, with the time, the cost and the
    reason; and, when it is not plainly practical, the trade-off in words (what beats it, the cheapest practical
    option, the cheapest rental). One row per plan (named as the plan); evaluating again replaces it. Its points
    on the time-cost trade-off are TrainingPlanOption rows. Derived: delete it and evaluate again to have it back."""

    @treeObjectInit
    def __init__(self, name: str = '', plan_name: str = '', params: str = '', substrate: str = '',
                 train_feasible: str = '', train_practical: str = '', train_time: str = '', train_usd: float = 0.0,
                 train_why: str = '', finetune_feasible: str = '', finetune_practical: str = '',
                 finetune_time: str = '', run_feasible: str = '', run_practical: str = '', run_tokens_per_s: float = 0.0,
                 trade_off: str = '', cheapest_practical: str = '', cheapest_rented: str = '', best_weighed: str = '',
                 cost_note: str = '', evaluated_at: str = '', manager=None):
        #: The TrainingPlan's name (one evaluation a plan).
        self.name = name
        self.plan_name = plan_name
        #: The job as read: model size, and the substrate it trains on.
        self.params = params
        self.substrate = substrate
        #: Training from scratch: feasible | infeasible | unknown, then practical | practical-slow | impractical |
        #: over-limit | n/a; the buffered time in words, the buffered cost in USD (0 = not priced), and why.
        self.train_feasible = train_feasible
        self.train_practical = train_practical
        self.train_time = train_time
        self.train_usd = train_usd
        self.train_why = train_why
        #: Fine-tuning a pretrained model of that size (QLoRA, AFTU).
        self.finetune_feasible = finetune_feasible
        self.finetune_practical = finetune_practical
        self.finetune_time = finetune_time
        #: Running it (AIU) where it is meant to run.
        self.run_feasible = run_feasible
        self.run_practical = run_practical
        self.run_tokens_per_s = run_tokens_per_s
        #: The trade-off in words (blank when the plan is plainly practical).
        self.trade_off = trade_off
        self.cheapest_practical = cheapest_practical
        self.cheapest_rented = cheapest_rented
        #: With the plan's usd_per_day: the option with the least cost + days x it.
        self.best_weighed = best_weighed
        #: What the cost leaves out (an unpriced host, cables) and the network it priced.
        self.cost_note = cost_note
        self.evaluated_at = evaluated_at
