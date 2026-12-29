"""
@module robot_mounts.objects.mounts.RoboticToolCoupling

Row class RoboticToolCoupling of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class RoboticToolCoupling(treeObject):
    """What it is: THE PLACE ON AN ARM WHERE A TOOL HEAD IS TAKEN AND LET GO (Dustin 2026-12-29: swap the head of an
    arm for a compact screwdriver or drill, docked into a jig). One half stays on the arm, the other half is on every
    head that fits it. Ruling D-mfc-8 names the seat: a kinematic coupling (balls on grooves), heads swapped whole
    from a rack.

    Fields: `arm_ref` the arm. `on_link` the link the arm's half is fixed to, and `face_json` where its face is on
    that link: {"at_m": [x, y, z], "axis": [x, y, z]} in the link's frame (the axis points out of the arm; a head's
    own places are measured from this face along it). `arm_half_mass_kg` rides on the arm with or without a head;
    `head_half_mass_kg` rides on each head. `seat` says what locates the head (words). `lock_kind` is one of
    robot_mounts.custom.tool_heads.COUPLING_LOCKS. `lock_holds_without_power` is `yes` or `no`: a `no` means a head
    falls when power is lost. `lock_torque_nm` (about the axis), `lock_axial_n` (pulling the head off) and
    `lock_moment_nm` (bending across the face) are what the locked coupling holds, each a number or the words
    `not stated`. `repeat_m` is how closely a head comes back to the same place (a number or `not stated`).
    `lines_json` lists what passes through the coupling to the head: [{"name", "kind": "power"|"signal",
    "rating": ...}], or a way through for a wire that is fed to the head: {"name", "kind": "passage", "bore_m",
    "lip_radius_m"}; an empty list means a head on this coupling gets nothing from the arm, so an engine in the head
    cannot be fed through it. Every number is stated with its `source`; none has a default.

    Related concepts: RoboticToolHead (what is taken), RoboticToolStation (where a head waits or works);
    robot_mounts.custom.tool_heads.
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', arm_ref: str = '', on_link: str = '',
                 face_json: str = '{}', arm_half_mass_kg: float = None, head_half_mass_kg: float = None,
                 seat: str = '', lock_kind: str = '', lock_holds_without_power: str = '', lock_torque_nm: str = '',
                 lock_axial_n: str = '', lock_moment_nm: str = '', repeat_m: str = '', lines_json: str = '[]',
                 source: str = '', notes: str = '', is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.arm_ref = arm_ref
        self.on_link = on_link
        self.face_json = face_json
        self.arm_half_mass_kg = arm_half_mass_kg
        self.head_half_mass_kg = head_half_mass_kg
        self.seat = seat
        self.lock_kind = lock_kind
        self.lock_holds_without_power = lock_holds_without_power
        self.lock_torque_nm = lock_torque_nm
        self.lock_axial_n = lock_axial_n
        self.lock_moment_nm = lock_moment_nm
        self.repeat_m = repeat_m
        self.lines_json = lines_json
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
