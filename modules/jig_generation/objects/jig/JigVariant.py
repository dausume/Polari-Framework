"""
@module jig_generation.objects.jig.JigVariant

Row class JigVariant of the jig_generation module (arc jgn).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JigVariant(treeObject):
    """What it is: ONE WAY ONE JIG DESIGN IS DRIVEN (D-plw-12): by hand (lever length, the force a person applies) or
    by a machine (motor / screw press mount, the torque or force it must supply). Same design, two drives."""

    @treeObjectInit
    def __init__(self, name: str = '', design_ref: str = '', strategy_ref: str = '', route: str = '', drive_json: str = '{}', demand_json: str = '{}', within_limit: str = '', capability_ref: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.design_ref = design_ref
        self.strategy_ref = strategy_ref
        self.route = route  #: ROUTES
        self.drive_json = drive_json
        self.demand_json = demand_json  #: force / torque the drive must supply
        self.within_limit = within_limit  #: 'yes' / 'no' / 'unknown'
        self.capability_ref = capability_ref  #: ManufacturingCapability for the machine
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
