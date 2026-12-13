"""
@module mech_axis_specs.objects.axis.MechSpeedLimiter

Row class MechSpeedLimiter of the mech_axis_specs module (arc mas-10), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechSpeedLimiter(treeObject):
    """What it is:
    ONE PASSIVE SPEED LIMITER FOR ONE LIFT ROUTE (D-mas-14): it brakes harder the faster the load falls, with no
    power. kind 'shorted-winding' (the drive motor's phases shorted by a normally-closed relay; motor_ref names a
    MotorCatalogEntry, commercial motors allowed by D-mbl-7) or 'eddy-disc' (permanent magnets either side of a
    conducting disc; magnet_material / disc_material name MagneticMaterialOption rows). drive_json says how the
    load reaches the limiter: pulley pitch radius, motor (or disc) turns per pulley turn, mechanical advantage of
    the rope or belt. target_speed_mm_s is the fastest the load may fall. mas-limiter-check writes the terminal
    speed, a runaway check (a shorted stepper's braking torque peaks and then falls), the catch energy at that
    speed, status and result_json."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = '', spec_ref: str = '',
                 route_ref: str = '', motor_ref: str = '', geometry_json: str = '{}', drive_json: str = '{}',
                 target_speed_mm_s: float = 50.0, safety_factor: float = 2.0, status: str = 'unchecked',
                 result_json: str = '{}', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name
        self.display_name = display_name
        self.kind = kind
        self.spec_ref = spec_ref
        self.route_ref = route_ref
        self.motor_ref = motor_ref
        self.geometry_json = geometry_json
        self.drive_json = drive_json
        self.target_speed_mm_s = target_speed_mm_s
        self.safety_factor = safety_factor
        self.status = status
        self.result_json = result_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
