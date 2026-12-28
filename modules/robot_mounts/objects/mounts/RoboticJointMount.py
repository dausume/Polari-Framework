"""
@module robot_mounts.objects.mounts.RoboticJointMount

Row class RoboticJointMount of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class RoboticJointMount(treeObject):
    """What it is: ONE REVOLUTE AXIS OF A ROBOT ARM AND THE MECHANICAL DRIVE UNIT THAT MOVES IT. The drive unit
    (engine, gearbox, encoder, its input shaft and its exposed output shaft) is a row of its own and serves gantries
    and printers as well; this row is the arm's side only: which axis, which unit, which way round.

    Fields: `arm_ref` names the arm (mounts of one arm are read together, because cables couple axes).
    `axis_ref` is the axis: a mech.MechJoint name where one exists, else the axis's own name. `drive_unit_ref`
    is the MechanicalDriveUnitDefinition. `variant` says HOW the unit reaches the axis and so which row holds the
    rest (robot_mounts.custom.mount_map.VARIANTS): `drive-at-joint` -> a JointMechanicalDriveMount row,
    `cable-box` -> a RoboticCableBoxJointMount row, `switched` -> a RoboticSwitchedJointMount row; that row's
    `mount_ref` is this row's name. `drive_unit_instance` names the one physical unit where several mounts share it
    (`switched`); empty means this mount has a unit to itself. `direction` is +1
    or -1: the sign of the axis's motion for a positive turn of the unit's output shaft (0 = not stated, refused).
    `zero_offset_rad` is the axis angle at which the unit's output reads 0 (None = not known; never taken as 0).
    `binding_ref` is the controlspace ControlBinding that commands the unit, where there is one. `source` says where
    the facts came from; a mount with no source is refused.

    Not here: a linear axis. A gantry or printer axis driven through a belt or screw is mech.MechAxisDriveTrain.

    Related concepts: JointMechanicalDriveMount, RoboticCableBoxJointMount (the variants); controlspace.ControlBinding.
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', arm_ref: str = '', axis_ref: str = '',
                 drive_unit_ref: str = '', drive_unit_instance: str = '', variant: str = '', direction: int = 0, zero_offset_rad: float = None,
                 binding_ref: str = '', source: str = '', notes: str = '',
                 is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.arm_ref = arm_ref
        self.axis_ref = axis_ref
        self.drive_unit_ref = drive_unit_ref
        self.drive_unit_instance = drive_unit_instance
        self.variant = variant
        self.direction = direction
        self.zero_offset_rad = zero_offset_rad
        self.binding_ref = binding_ref
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
