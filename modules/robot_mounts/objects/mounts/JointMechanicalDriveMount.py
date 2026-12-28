"""
@module robot_mounts.objects.mounts.JointMechanicalDriveMount

Row class JointMechanicalDriveMount of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JointMechanicalDriveMount(treeObject):
    """What it is: the variant of a RoboticJointMount where THE DRIVE UNIT SITS AT THE JOINT: its output shaft is
    the axis, one turn of the shaft is one turn of the joint, and the unit's body is carried by the arm.

    Fields: `mount_ref` is the RoboticJointMount this completes. `body_on` is the link (or `base`) the unit's body
    is fixed to; `output_on` the link its output shaft turns: the unit's mass rides on `body_on`, so every joint
    before it carries that mass. `carries_link_load` says whether the unit's own output bearing takes the link's
    bending and axial load (`yes`), or a separate joint bearing does (`no`); empty = not stated. `coupling` is how
    the shaft is joined to the link in words (flange, clamp, key). `source` as on every row.

    Nothing is transmitted between shaft and axis, so there is no ratio, stiffness or efficiency here: those of the
    gearbox belong to the drive unit.

    Related concepts: RoboticJointMount; RoboticCableBoxJointMount (the other variant).
    """

    @treeObjectInit
    def __init__(self, name: str = '', mount_ref: str = '', body_on: str = '', output_on: str = '',
                 carries_link_load: str = '', coupling: str = '', source: str = '', notes: str = '',
                 is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.mount_ref = mount_ref
        self.body_on = body_on
        self.output_on = output_on
        self.carries_link_load = carries_link_load
        self.coupling = coupling
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
