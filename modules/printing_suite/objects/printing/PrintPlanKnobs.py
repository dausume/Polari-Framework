"""
@module printing_suite.objects.printing.PrintPlanKnobs

PrintPlanKnobs — the choices of the print planner that are not measurements.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PrintPlanKnobs(treeObject):
    """What it is: one named set of the planner's dials: how strongly few prints lean on the level above, the certainty asked for, the gap between parts.
    Related concepts: `PrintPartOutcome` (what is learned), `PrintPartTime`.
    How it is derived: chosen, not measured; edit the row to choose otherwise.
    """

    @treeObjectInit
    def __init__(self, name: str = '', knobs_json: str = '{}', basis: str = '', is_prior: bool = True, notes: str = ''):
        self.name = name
        self.knobs_json = knobs_json
        self.basis = basis
        self.is_prior = is_prior
        self.notes = notes
