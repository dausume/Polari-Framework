"""
@module mech_axis_specs.objects.axis.MechRouteFit

Row class MechRouteFit of the mech_axis_specs module (arcs mas-6 / mas-10), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechRouteFit(treeObject):
    """What it is:
    ONE LIFT ROUTE CHECKED AGAINST ONE MOTION SPEC at a given continuous shaft power, written by mas-route-plan.
    verdict suited | not-suited | deferred; rank orders the suited routes for that spec (1 = best). numbers_json
    holds the derived values: chain efficiency, work and time up and down, stroke time against the duty's time
    budget, the shaft power the duty needs, whether it holds with no power, the limiter damping and the catch
    energy. reasons_json says why it is or is not suited; gaps_json what is assumed (knobs) or not held."""

    @treeObjectInit
    def __init__(self, name: str = '', spec_ref: str = '', route_ref: str = '', shaft_power_W: float = 0.0,
                 verdict: str = '', rank: int = 0, numbers_json: str = '{}', reasons_json: str = '[]',
                 gaps_json: str = '[]', provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.spec_ref = spec_ref
        self.route_ref = route_ref
        self.shaft_power_W = shaft_power_W
        self.verdict = verdict
        self.rank = rank
        self.numbers_json = numbers_json
        self.reasons_json = reasons_json
        self.gaps_json = gaps_json
        self.provenance_id = provenance_id
        self.notes = notes
