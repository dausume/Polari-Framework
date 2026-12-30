"""
@module robot_mounts.objects.mounts.RoboticCableBoxJointMount

Row class RoboticCableBoxJointMount of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class RoboticCableBoxJointMount(treeObject):
    """What it is: the variant of a RoboticJointMount where THE DRIVE UNIT SITS IN A CABLE ACTUATION BOX and moves
    the joint at a distance: a cable from a pulley on the unit's output shaft to a pulley on the joint, over
    whatever lies between.

    Fields: `mount_ref` is the RoboticJointMount this completes. `box_on` is where the box is fixed (`base`, or a
    link): the unit's mass rides there, not on the links after it. `drive_pulley_radius_m` and
    `joint_pulley_radius_m` are the two pulleys' radii to the cable's centre line. `cable_runs` is 1 (one cable
    pulls, something else returns the joint) or 2 (two cables pulling against each other, pretensioned).
    `cable_length_m` is the free length of one run from pulley to pulley. `cable_stiffness_n` is the cable's
    axial stiffness E A in newtons (force per unit strain), or the words `not modelled`. `pretension_n` is the
    tension both runs are set to at rest (2 runs), or the words `not stated`. `passes_json` lists the axes the cable
    crosses on its way, each `{"axis_ref": ..., "radius_m": ..., "sign": +1|-1}`: turning that axis winds (+1) or
    unwinds (-1) this cable on a pulley of that radius, so the two axes are coupled. `routing_pulleys` is how many
    idlers the cable turns on and `efficiency_per_pulley` what each passes on (a number, or `not modelled`).
    Every number is stated with its `source`; none has a default.

    What follows from them (robot_mounts.custom.mount_map): the ratio joint_pulley / drive_pulley, the stiffness of
    the cable seen at the axis, the torque up to which both runs stay taut, and the coupling to the crossed axes.

    Related concepts: RoboticJointMount; JointMechanicalDriveMount (the other variant).
    """

    @treeObjectInit
    def __init__(self, name: str = '', mount_ref: str = '', box_on: str = '', drive_pulley_radius_m: float = None,
                 joint_pulley_radius_m: float = None, cable_runs: int = 0, cable_length_m: float = None,
                 cable_stiffness_n: str = '', pretension_n: str = '', passes_json: str = '[]',
                 routing_pulleys: int = None, efficiency_per_pulley: str = '', source: str = '', notes: str = '',
                 is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.mount_ref = mount_ref
        self.box_on = box_on
        self.drive_pulley_radius_m = drive_pulley_radius_m
        self.joint_pulley_radius_m = joint_pulley_radius_m
        self.cable_runs = cable_runs
        self.cable_length_m = cable_length_m
        self.cable_stiffness_n = cable_stiffness_n
        self.pretension_n = pretension_n
        self.passes_json = passes_json
        self.routing_pulleys = routing_pulleys
        self.efficiency_per_pulley = efficiency_per_pulley
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
