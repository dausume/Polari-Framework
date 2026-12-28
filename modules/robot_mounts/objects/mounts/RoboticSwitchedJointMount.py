"""
@module robot_mounts.objects.mounts.RoboticSwitchedJointMount

Row class RoboticSwitchedJointMount of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class RoboticSwitchedJointMount(treeObject):
    """What it is: the variant of a RoboticJointMount where ONE DRIVE UNIT IS SHARED BY SEVERAL JOINTS (Dustin
    2026-12-28): a selector connects the unit to one joint at a time, and every joint it is not connected to is
    held by a lock of its own. The mounts that share a unit state the same `drive_unit_instance` on their
    RoboticJointMount rows.

    Fields: `mount_ref` is the RoboticJointMount this completes. `box_on` is where the unit and its selector are
    fixed. `selector_kind` is one of robot_mounts.custom.mount_map.SELECTORS: `dog-clutch` (teeth: engages only at
    `engage_positions` places per turn of the unit's shaft), `friction-clutch` (engages anywhere, can slip), or
    `differential-brake` (a differential with a brake on each output: releasing this joint's brake sends the motion
    here, so the lock IS the selector). `output` is this joint's place on the selector (1, 2, ...). `ratio` is how
    many turns the unit's shaft makes per turn of this axis through this output. `efficiency` is what this path
    passes on (a number, or the words `not modelled`).
    The lock: `lock_kind` is one of mount_map.LOCKS: `non-backdrivable` (a worm or screw the load cannot turn),
    `spring-brake` (held by a spring, released by power), `dog-lock` (a tooth into a fixed ring: holds only at
    `lock_positions` places per turn of the AXIS), `ratchet` (holds one way only) or `none`.
    `lock_holds_without_power` is `yes` or `no`. `lock_holding_torque_nm` is the torque at the axis the lock holds
    (a number, or `not stated`). `shift_time_s` is the time one change of joint takes, lock to release (a number, or
    `not stated`). Every number is stated with its `source`; none has a default.

    Related concepts: RoboticJointMount; JointMechanicalDriveMount, RoboticCableBoxJointMount (the other variants).
    """

    @treeObjectInit
    def __init__(self, name: str = '', mount_ref: str = '', box_on: str = '', selector_kind: str = '',
                 output: int = 0, ratio: float = None, engage_positions: int = None, efficiency: str = '',
                 lock_kind: str = '', lock_positions: int = None, lock_holds_without_power: str = '',
                 lock_holding_torque_nm: str = '', shift_time_s: str = '', source: str = '', notes: str = '',
                 is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.mount_ref = mount_ref
        self.box_on = box_on
        self.selector_kind = selector_kind
        self.output = output
        self.ratio = ratio
        self.engage_positions = engage_positions
        self.efficiency = efficiency
        self.lock_kind = lock_kind
        self.lock_positions = lock_positions
        self.lock_holds_without_power = lock_holds_without_power
        self.lock_holding_torque_nm = lock_holding_torque_nm
        self.shift_time_s = shift_time_s
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
