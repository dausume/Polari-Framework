"""
@module robot_mounts.objects.mounts.RoboticArmState

Row class RoboticArmState of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class RoboticArmState(treeObject):
    """What it is: THE STATE OF ONE ARM'S JOINTS AND DRIVE UNITS AT ONE MOMENT: which joint each drive unit can be
    connected to, which joint it is connected to now, and which joints are locked. One row per arm (`name` is the
    arm's `arm_ref`), rewritten when something changes; written by robot_mounts.custom.arm_state.

    Fields: `joints_json` is a list, one entry per axis: `axis`, `mount`, `variant`, `directly_mounted` (true when
    the drive unit sits at the joint, a JointMechanicalDriveMount), `drive_unit` (the definition row), `unit` (the
    physical unit: its drive_unit_instance, or null when the mount has a unit to itself and names none),
    `selectable_by` (the units that can be switched onto this joint; empty for a joint whose unit is always
    connected), `loop`, `state` and `locked`. `state` is one of robot_mounts.custom.arm_state.STATES:
    `always-connected` (directly mounted or through a cable box: nothing to select), `selected` (the unit is on this
    joint, loaded, lock open: it takes commands), `locked` (held by its lock, the unit elsewhere or on no joint),
    `engaged-locked` (the unit is on it but its lock is closed), `changing` (a change of joint involving it is under
    way), `free` (lock reported open and no unit holding it: a hazard), `not-known`. `locked` is the lock's own
    report: true, false, or null when there is no report or no lock to report; never assumed.
    `units_json` is a list, one entry per physical unit: `unit`, `drive_unit`, `shared`, `can_select` (the axes it
    can be switched onto), `selected` (the axis taking commands, or ''), `engaged`, `phase` (steady / shifting /
    fault / not-known), `why`. `as_of` is when the live part was read, as the writer states it ('' = not stated).
    `live_source` says where the live part came from; '' means the row holds only what the mount rows say and every
    switched joint is `not-known`.

    Related concepts: RoboticJointMount, RoboticSwitchedJointMount; controlspace SharedUnit (the live part's origin).
    """

    @treeObjectInit
    def __init__(self, name: str = '', arm_ref: str = '', joints_json: str = '[]', units_json: str = '[]',
                 as_of: str = '', live_source: str = '', notes: str = '', manager=None):
        self.name = name
        self.arm_ref = arm_ref
        self.joints_json = joints_json
        self.units_json = units_json
        self.as_of = as_of
        self.live_source = live_source
        self.notes = notes
