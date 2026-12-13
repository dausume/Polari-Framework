"""
@module mech_axis_specs.objects.axis.MechLiftSequence

Row class MechLiftSequence of the mech_axis_specs module (arc mas-8), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLiftSequence(treeObject):
    """What it is:
    LIFT, LOCK, TRANSFER AS ONE CHECKED SEQUENCE (D-mas-8..12, D-mas-17): the lift (spec + MechLiftRoute), the lock
    that takes the load off the lift drive (MechLockDesign), the passive speed limiter when the lift route cannot
    hold by itself (MechSpeedLimiter, D-mas-14), and the sideways move (spec + MechTransferRoute), all on one
    continuous shaft power. mas-sequence-check runs each part's own analysis, enforces the order (D-mas-17: move
    sideways only with the load on its lock and the lift drive unloaded), and writes the steps with their times and
    energy, the status (the worst part) and result_json."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', lift_spec_ref: str = '', lift_route_ref: str = '',
                 lock_ref: str = '', limiter_ref: str = '', transfer_spec_ref: str = '', transfer_route_ref: str = '',
                 shaft_power_W: float = 0.0, steps_json: str = '[]', status: str = 'unchecked',
                 result_json: str = '{}', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name
        self.display_name = display_name
        self.lift_spec_ref = lift_spec_ref
        self.lift_route_ref = lift_route_ref
        self.lock_ref = lock_ref
        self.limiter_ref = limiter_ref
        self.transfer_spec_ref = transfer_spec_ref
        self.transfer_route_ref = transfer_route_ref
        self.shaft_power_W = shaft_power_W
        self.steps_json = steps_json
        self.status = status
        self.result_json = result_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
