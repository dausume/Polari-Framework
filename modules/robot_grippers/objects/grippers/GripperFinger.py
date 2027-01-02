"""
@module robot_grippers.objects.grippers.GripperFinger

Row class GripperFinger of the robot_grippers module.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class GripperFinger(treeObject):
    """What it is: one variant of what touches the part: a pair of fingers (pads, vee, tips, hook, inside) or a head of its own kind (suction, magnet). kind and params_json are what custom.gripper_fingers.finger takes.
    finger_mount: the mount it screws or clicks on; a hand takes it only if it has the same one. '' for a head of its own kind, which is its own hand.
    mass_kg and change_s: None where not known; never 0. designed: False while only its numbers exist."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', kind: str = '', params_json: str = '{}', finger_mount: str = '', mass_kg: float = None, change_s: float = None, designed: bool = False, source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.title = title
        self.kind = kind
        self.params_json = params_json
        self.finger_mount = finger_mount
        self.mass_kg = mass_kg
        self.change_s = change_s
        self.designed = designed
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
