"""
@module robot_grippers.robot_grippers_basis

The INDEX of robot_grippers rows: classes live one per file under objects/grippers/.
"""
from robot_grippers.objects.grippers.ArmHandSeat import ArmHandSeat  # noqa: F401
from robot_grippers.objects.grippers.GripperFinger import GripperFinger  # noqa: F401
from robot_grippers.objects.grippers.GripperHand import GripperHand  # noqa: F401

ROBOT_GRIPPERS_CLASSES = [GripperHand, GripperFinger, ArmHandSeat]
