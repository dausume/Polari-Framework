"""
@module mech_axis_specs.objects.axis.MechDriveOption

Row class MechDriveOption of the mech_axis_specs module (arc mas-11), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDriveOption(treeObject):
    """What it is:
    ONE WAY TO DRIVE ONE LIFT ROUTE FOR ONE SPEC, written by mas-drive-size (D-mas-19): which catalogue motor,
    how many ganged on one shaft (motors_ganged), how many lift units share the load (units, each with its own
    motors, lock and limiter), the gear ratio, and what that gives: fastest safe speed from the motor's pull-out
    curve, stroke time against the duty, and (for routes that cannot hold themselves) the shorted-winding limiter's
    runaway margin and terminal speed through the same ratio. rank 1 = fewest motors, then the smallest, that meet
    the duty."""

    @treeObjectInit
    def __init__(self, name: str = '', spec_ref: str = '', route_ref: str = '', motor_ref: str = '',
                 motors_ganged: int = 1, units: int = 1, gear_ratio: float = 1.0, speed_mm_s: float = 0.0,
                 stroke_s: float = 0.0, meets_duty: bool = False, status: str = '', rank: int = 0,
                 numbers_json: str = '{}', gaps_json: str = '[]', provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name
        self.spec_ref = spec_ref
        self.route_ref = route_ref
        self.motor_ref = motor_ref
        self.motors_ganged = motors_ganged
        self.units = units
        self.gear_ratio = gear_ratio
        self.speed_mm_s = speed_mm_s
        self.stroke_s = stroke_s
        self.meets_duty = meets_duty
        self.status = status
        self.rank = rank
        self.numbers_json = numbers_json
        self.gaps_json = gaps_json
        self.provenance_id = provenance_id
        self.notes = notes
