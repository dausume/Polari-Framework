"""
@module mech_axis_specs.objects.axis.MechLiftRoute

Row class MechLiftRoute of the mech_axis_specs module (arcs mas-6 / mas-10), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLiftRoute(treeObject):
    """What it is:
    ONE WAY TO LIFT, HOLD, LOWER AND CATCH A LOAD (Dustin 2026-12-12: "devise multiple routes so we can leverage them
    appropriately per scenario they are suited to"). components_json names the parts of the route: lift mechanism,
    hold (a MechLockKind or the mechanism itself), normal lowering (powered or speed-controlled, D-mas-13), passive
    speed limiter (D-mas-14) and catch absorber (D-mas-15). drive_json holds what the planner needs: the efficiency
    model (a screw from its thread and material pair, sheave passes, a counterweight share, a reduction), whether
    it holds with no power, its height limits. suited_json is the envelope we judge it suited to (mass, height,
    strokes per hour; D-mas-16: a judgement, refined as capacity math lands). strengths / weaknesses say when to
    pick it. state 'ready' or 'deferred' (hydraulics, until open seal and cylinder designs are held)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', components_json: str = '{}', drive_json: str = '{}',
                 suited_json: str = '{}', strengths_json: str = '[]', weaknesses_json: str = '[]',
                 wear_items_json: str = '[]', state: str = 'ready', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.components_json = components_json
        self.drive_json = drive_json
        self.suited_json = suited_json
        self.strengths_json = strengths_json
        self.weaknesses_json = weaknesses_json
        self.wear_items_json = wear_items_json
        self.state = state
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
