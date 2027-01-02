"""
@module robot_grippers.objects.grippers.GripperHand

Row class GripperHand of the robot_grippers module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from robot_grippers.objects.grippers._shared import DRIVE_PLACES, YES_NO, one_of


class GripperHand(treeObject):
    """What it is: the part of a gripper that moves the fingers, without them. force_n a finger, opens_mm between them. finger_mount '' means its fingers are fixed: then fixed_finger_ref names them.
    drive_place 'in-arm': its power comes through the wrist, so the hand cannot be taken off quickly, whatever coupling there is. open_motor 'no': a bought closed motor; such a hand is kept to compare, never chosen (Dustin 2027-01-01: only our own open motors).
    holds_without_power 'no' until a test shows it."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', force_n: float = None, opens_mm: float = None, holds_without_power: str = 'no', finger_mount: str = '', fixed_finger_ref: str = '', drive_place: str = 'in-hand', coupling: str = '',
                 open_motor: str = 'no', mass_kg: float = None, change_s: float = None, source: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.title = title
        self.force_n = force_n
        self.opens_mm = opens_mm
        self.holds_without_power = one_of('holds_without_power', holds_without_power, YES_NO)
        self.finger_mount = finger_mount
        self.fixed_finger_ref = fixed_finger_ref
        self.drive_place = one_of('drive_place', drive_place, DRIVE_PLACES)
        self.coupling = coupling
        self.open_motor = one_of('open_motor', open_motor, YES_NO)
        self.mass_kg = mass_kg
        self.change_s = change_s
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
