"""
@module resources.objects.inventory.TrainingPlanOption

Row class TrainingPlanOption of the resources module, one class per file (aic-9). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TrainingPlanOption(treeObject):
    """ONE POINT ON A PLAN'S TIME-COST TRADE-OFF: the same job (the plan's model, tokens, link and sync) on one
    offer at 1, 2 or 4 copies, with its buffered time and cost and its own practical verdict. frontier: no other
    option is both faster and no dearer, or cheaper and no slower; frontier_to_own: the same among bought options
    only (a rental is priced for the one job and leaves nothing; a bought card stays). The plan itself is a point
    too (kind 'asked'). Written by `resources-training-plan-evaluate` for plans that are not plainly practical;
    is_current False = from an earlier evaluation of the plan that this one did not repeat. Derived."""

    @treeObjectInit
    def __init__(self, name: str = '', plan_name: str = '', option: str = '', kind: str = '', hours: float = 0.0,
                 days: float = 0.0, time_text: str = '', usd: float = 0.0, practical: str = '',
                 frontier: bool = False, frontier_to_own: bool = False, weighed_usd: float = 0.0,
                 is_current: bool = True, evaluated_at: str = '', manager=None):
        #: '<plan>|<option>' (unique a plan and option).
        self.name = name
        self.plan_name = plan_name
        #: The offer and copies, e.g. 'buy-radeon-ai-pro-r9700 x4'.
        self.option = option
        #: buy | rent_hourly | rent_monthly | asked (the plan itself)
        self.kind = kind
        self.hours = hours
        self.days = days
        self.time_text = time_text
        self.usd = usd
        #: Its own verdict: practical | practical-slow | impractical | over-limit (asked: the plan's).
        self.practical = practical
        self.frontier = frontier
        self.frontier_to_own = frontier_to_own
        #: cost + days x the plan's usd_per_day (0 when usd_per_day is not set).
        self.weighed_usd = weighed_usd
        self.is_current = is_current
        self.evaluated_at = evaluated_at
