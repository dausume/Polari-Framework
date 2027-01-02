"""
@module robot_grippers.objects.grippers.ArmHandSeat

Row class ArmHandSeat of the robot_grippers module.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ArmHandSeat(treeObject):
    """What it is: what the end of ONE ARM takes. Either it is DEDICATED to one hand (hand_ref, no coupling) or it has a coupling, and every hand with the same coupling fits.
    carries_kg: the heaviest part it is meant to carry, its own hand already counted. why_fixed: what stops a dedicated hand from being changed. An arm dedicated to a hand may still change FINGERS if that hand has a finger mount."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', arm_ref: str = '', hand_ref: str = '', coupling: str = '', why_fixed: str = '', carries_kg: float = None, source: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        if bool(hand_ref) == bool(coupling):
            raise ValueError("ArmHandSeat '%s': name either the one hand it is dedicated to or the coupling it has" % name)
        if hand_ref and not why_fixed:
            raise ValueError("ArmHandSeat '%s': say why its hand cannot be changed" % name)
        self.name = name
        self.title = title
        self.arm_ref = arm_ref
        self.hand_ref = hand_ref
        self.coupling = coupling
        self.why_fixed = why_fixed
        self.carries_kg = carries_kg
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
