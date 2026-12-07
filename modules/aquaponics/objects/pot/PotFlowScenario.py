"""Saved tier plantings, source schedule, routing and candidate designs for a pot-flow study."""

from objectTreeDecorators import treeObject, treeObjectInit


class PotFlowScenario(treeObject):
    @treeObjectInit
    def __init__(
        self,
        name="",
        display_name="",
        scenario_json="{}",
        candidates_json="[]",
        objective="worst_nutrient",
        manager=None,
    ):
        self.name = name
        self.display_name = display_name
        self.scenario_json = scenario_json
        self.candidates_json = candidates_json
        self.objective = objective
