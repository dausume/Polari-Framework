"""
@module robot_mounts.objects.mounts.RoboticToolHead

Row class RoboticToolHead of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class RoboticToolHead(treeObject):
    """What it is: ONE HEAD AN ARM CAN TAKE IN PLACE OF ANOTHER (Dustin 2026-12-29): a compact screwdriver, a drill, a
    gripper. Ruling D-mfc-8: a light locking head (driver, bit, depth stop, locking nose) that the arm seats in a
    jig's dock; the arm carries no process force.

    Fields: `coupling_ref` the RoboticToolCoupling it fits. `kind` is one of
    robot_mounts.custom.tool_heads.HEAD_KINDS. `mass_kg` is the head without its coupling half and without its drive
    unit. `com_json` [x, y, z] m is its centre of mass and `tool_point_json` [x, y, z] m the
    point that does the work, both from the coupling's face in the coupling's frame (z out of the arm).
    `spindle_axis_json` [x, y, z] is the axis the bit turns about, in the same frame (empty for a head that turns
    nothing).
    `engine_place` is one of tool_heads.ENGINE_PLACES: `in-head` (the drive unit rides on the arm with the head and is
    fed through the coupling's lines, or through the station's while seated), `at-station` (the head is a spindle
    with a standard input; the drive unit is fixed to the dock and couples when the head is seated, so the arm never
    carries it) or `none`. `drive_unit_ref` names the mechanical drive unit of an `in-head` engine (a row of its own:
    its mass, torque and speed are its figures, not this row's) and `engine_at_json` [x, y, z] m says where that
    unit's centre of mass sits, in the coupling's frame. `spindle_ratio` is how many turns the drive unit's output
    shaft makes per turn of the spindle (through whatever the head holds between its input and the bit) and
    `spindle_efficiency` what that passes on (a number, or `not stated`).
    Heads in series (a wire feed: guide, then stripper, then cutter): `stacks_on_ref` names the head this one is fitted
    onto (empty: it sits on the coupling itself), and its own places are then measured from THAT head's
    `stack_face_json` {"at_m", "axis", "x_axis"} (given in that head's frame: where the next head's face is).
    `always_fitted` is `yes` or `no` (empty = no): a head that is never put down (the guide of a wire feed).
    `operation` is what it does to what passes through it, one of tool_heads.OPERATIONS or empty.
    `passage_json` {"bore_m", "lip_radius_m", "swivel": true/false} is the way through the head for a wire (empty: it
    has none); `swivel` says whether the wire can turn freely in it, which a wire twisted by the arm's joints needs.
    `electrical_json` is what the head needs fed to it while it works: {"supply_v", "continuous_w", "peak_w",
    "peak_s", "duty", "signals": [...]}; a key left out is not stated, never 0, and an empty object says nothing
    is known (a head whose engine is at the station, or a passive one, states {"continuous_w": 0.0} when that is so).
    `spindle_torque_nm` and `spindle_speed_rad_s` are what the WORK asks of the spindle (a number, or `not stated`),
    with their source in `source`. `dock_feature` says what on the head a dock holds (words).

    Related concepts: RoboticToolCoupling, RoboticToolStation; robot_mounts.custom.tool_heads;
    shelving.custom.microfactory_tool_press (carry / hold / press, the standard drive unit).
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', coupling_ref: str = '', kind: str = '',
                 mass_kg: float = None, com_json: str = '[]', tool_point_json: str = '[]',
                 spindle_axis_json: str = '[]', engine_place: str = '', drive_unit_ref: str = '', engine_at_json: str = '[]',
                 spindle_ratio: float = None, spindle_efficiency: str = '', electrical_json: str = '{}', stacks_on_ref: str = '',
                 stack_face_json: str = '{}', always_fitted: str = '', operation: str = '', passage_json: str = '{}',
                 spindle_torque_nm: str = '', spindle_speed_rad_s: str = '', dock_feature: str = '',
                 source: str = '', notes: str = '', is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.coupling_ref = coupling_ref
        self.kind = kind
        self.mass_kg = mass_kg
        self.com_json = com_json
        self.tool_point_json = tool_point_json
        self.spindle_axis_json = spindle_axis_json
        self.engine_place = engine_place
        self.drive_unit_ref = drive_unit_ref
        self.engine_at_json = engine_at_json
        self.spindle_ratio = spindle_ratio
        self.spindle_efficiency = spindle_efficiency
        self.electrical_json = electrical_json
        self.stacks_on_ref = stacks_on_ref
        self.stack_face_json = stack_face_json
        self.always_fitted = always_fitted
        self.operation = operation
        self.passage_json = passage_json
        self.spindle_torque_nm = spindle_torque_nm
        self.spindle_speed_rad_s = spindle_speed_rad_s
        self.dock_feature = dock_feature
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
