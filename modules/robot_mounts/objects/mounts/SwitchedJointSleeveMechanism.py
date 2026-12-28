"""
@module robot_mounts.objects.mounts.SwitchedJointSleeveMechanism

Row class SwitchedJointSleeveMechanism of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class SwitchedJointSleeveMechanism(treeObject):
    """What it is: THE PHYSICAL MEANS BY WHICH ONE SWITCHED JOINT IS LOCKED AND CONNECTED (Dustin 2026-12-28): a
    THREE-POSITION SLIDING DOG SLEEVE. The sleeve rides on a spline on the joint's input shaft (it turns with that
    shaft and slides along it; the mount's `ratio` stage lies between this shaft and the axis). It has face dogs at
    both ends. At one end a GROUND RING fixed to the link the box sits on: sleeve in it = the joint is LOCKED. At the
    other a DRIVE RING turned by the shared drive unit: sleeve in it = the joint is CONNECTED. A spring pushes the
    sleeve toward the ground ring; an actuator pushes it toward the drive ring. Three places along its travel:

        x = 0        in the ground ring only            locked, not connected   (where the spring leaves it)
        x = middle   in BOTH rings                      locked and connected: the unit's shaft is tied to the link
        x = stroke   in the drive ring only             connected, lock open

    Because the two engagements together are longer than the stroke (`ground_engagement_m + drive_engagement_m >
    stroke_m`), there is no place where the sleeve is in neither ring: the joint cannot be free.

    Fields (SI; None = not stated, refused, never 0 by default): `mount_ref` is the switched RoboticJointMount.
    `sleeve_material_ref`, `ring_material_ref` and `material_condition` name materials of the material model, where
    strength and friction are read. `dog_mean_radius_m` and `dog_radial_width_m` are common to both dog sets. Per
    set (`ground_`, `drive_`): `dog_count`, `engagement_m` (axial depth when fully in), `tooth_thickness_m`
    (along the circle at the mean radius, the same for sleeve and ring; the clearance is what the pitch leaves) and
    `flank_angle_deg` (0 = straight; above 0 the flanks open and torque pushes the sleeve out; below 0 they are
    undercut and torque pulls it in). `stroke_m` is the travel from x = 0 to fully in the drive ring.
    `spring_preload_n` (at x = 0) and `spring_rate_n_per_m`. `actuator_kind` in words, `actuator_force_n` (what it
    can push with over the whole travel), `actuator_stroke_m`, `actuator_travel_time_s` (for the whole stroke).
    `load_sharing_fraction` is the share of the dogs taken as carrying load at once (above 0, at most 1) and
    `safety_factor` divides the yield strength; both are design decisions and are stated with their `source`.

    Not here: the sleeve's spline, the shafts, how the rings are fixed, what keeps two sleeves of one unit from
    being pushed at once (the controller's SharedUnit does; a mechanical exclusion would be a row of its own).

    Related concepts: RoboticSwitchedJointMount (selector_kind dog-clutch and lock_kind dog-lock are this sleeve's
    two ends); robot_mounts.custom.sleeve_mechanism (the checks and the twin's selector).
    """

    @treeObjectInit
    def __init__(self, name: str = '', mount_ref: str = '', sleeve_material_ref: str = '', ring_material_ref: str = '',
                 material_condition: str = '', dog_mean_radius_m: float = None, dog_radial_width_m: float = None,
                 ground_dog_count: int = 0, ground_engagement_m: float = None, ground_tooth_thickness_m: float = None,
                 ground_flank_angle_deg: float = None,
                 drive_dog_count: int = 0, drive_engagement_m: float = None, drive_tooth_thickness_m: float = None,
                 drive_flank_angle_deg: float = None,
                 stroke_m: float = None, spring_preload_n: float = None, spring_rate_n_per_m: float = None,
                 actuator_kind: str = '', actuator_force_n: float = None, actuator_stroke_m: float = None,
                 actuator_travel_time_s: float = None, load_sharing_fraction: float = None, safety_factor: float = None,
                 source: str = '', notes: str = '', is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.mount_ref = mount_ref
        self.sleeve_material_ref = sleeve_material_ref
        self.ring_material_ref = ring_material_ref
        self.material_condition = material_condition
        self.dog_mean_radius_m = dog_mean_radius_m
        self.dog_radial_width_m = dog_radial_width_m
        self.ground_dog_count = ground_dog_count
        self.ground_engagement_m = ground_engagement_m
        self.ground_tooth_thickness_m = ground_tooth_thickness_m
        self.ground_flank_angle_deg = ground_flank_angle_deg
        self.drive_dog_count = drive_dog_count
        self.drive_engagement_m = drive_engagement_m
        self.drive_tooth_thickness_m = drive_tooth_thickness_m
        self.drive_flank_angle_deg = drive_flank_angle_deg
        self.stroke_m = stroke_m
        self.spring_preload_n = spring_preload_n
        self.spring_rate_n_per_m = spring_rate_n_per_m
        self.actuator_kind = actuator_kind
        self.actuator_force_n = actuator_force_n
        self.actuator_stroke_m = actuator_stroke_m
        self.actuator_travel_time_s = actuator_travel_time_s
        self.load_sharing_fraction = load_sharing_fraction
        self.safety_factor = safety_factor
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
