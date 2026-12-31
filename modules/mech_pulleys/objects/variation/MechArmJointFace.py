"""
@module mech_pulleys.objects.variation.MechArmJointFace

Row class MechArmJointFace of the mech_pulleys module, one class per file. Arc oaf (OpenArm with our own drives). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmJointFace(treeObject):
    """HOW A MAKER'S ARM TAKES HOLD OF THE DRIVE AT ONE JOINT: the circle of screws the joint turns with, the circle the drive's body is held by, how long and wide the bought drive is, and how far the arm
    reaches beyond the joint. A drive of ours that copies the turning circle takes the maker's bracket unchanged. Measured in the maker's CAD; what the CAD does not show is null."""

    @treeObjectInit
    def __init__(self, name='', arm_ref='', joint_ref='', bought='', turn_circle_mm=None, turn_screws=0, turn_thread_mm=None, body_circle_mm=None, body_screws=0, body_thread_mm=None, bought_long_mm=None,
                 bought_across_mm=None, reach_beyond_mm=None, side_joint_ref='', room_json='{}', source='', licence='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.arm_ref = arm_ref
        self.joint_ref = joint_ref
        #: the drive that sits there in the maker's arm
        self.bought = bought
        #: the screws that hold the turning side: circle, how many, thread
        self.turn_circle_mm = turn_circle_mm
        self.turn_screws = turn_screws
        self.turn_thread_mm = turn_thread_mm
        #: the screws that hold the drive's body
        self.body_circle_mm = body_circle_mm
        self.body_screws = body_screws
        self.body_thread_mm = body_thread_mm
        self.bought_long_mm = bought_long_mm
        self.bought_across_mm = bought_across_mm
        #: from this joint's axis to the finger tips, the arm stretched out
        self.reach_beyond_mm = reach_beyond_mm
        #: the joint whose drive can push the hand sideways to this joint, so that this seat is tilted
        self.side_joint_ref = side_joint_ref
        #: JSON {what: mm}: what stands near
        self.room_json = room_json
        self.source = source
        self.licence = licence
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
