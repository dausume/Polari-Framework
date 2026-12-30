"""
@module robot_mounts.objects.mounts.RoboticToolStation

Row class RoboticToolStation of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class RoboticToolStation(treeObject):
    """What it is: A PLACE WHERE A TOOL HEAD SITS WITHOUT THE ARM HOLDING IT: a pocket of the head rack (where a head
    waits) or the dock of a jig (where a head works). Rulings D-mfc-7 and D-mfc-8: the dock fixes the head's place and
    takes the tool's reaction torque and the press force's reaction; the arm lets go while the vice presses.

    Fields: `kind` is one of robot_mounts.custom.tool_heads.STATION_KINDS (`rack-pocket`, `jig-dock`). `cell_ref`
    says which shelf or cell it is in, `jig_ref` which jig a dock belongs to. `coupling_ref` is the coupling whose
    heads it takes. `pose_json` is where a seated head's coupling face is: {"at_m": [x, y, z], "axis": [x, y, z],
    "frame": the frame those are in}; `approach_json` [x, y, z] the direction a head is brought in along.
    `lock_kind` says what keeps a seated head (words; `none` = it only rests there). `lock_holds_without_power` is
    `yes` or `no`. `hold_torque_nm` (about the head's spindle axis), `hold_axial_n` and `hold_moment_nm` are what the
    locked station holds: a number, or `not stated`. `senses_seated` is `yes` or `no`: whether the station itself
    reports that a head is in. `drive_unit_ref` names the mechanical drive unit fixed to a dock for heads whose `engine_place`
    is `at-station` (empty: the station has none). `feeds_head` is `yes` or `no`: whether the station has lines of
    its own that feed a seated head whose drive unit is in the head, so the arm can let go while it runs.
    Every number is stated with its `source`; none has a default.

    Related concepts: RoboticToolHead, RoboticToolCoupling; robot_mounts.custom.tool_heads;
    shelving.custom.microfactory_tool_press.dock_requirements.
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = '', cell_ref: str = '', jig_ref: str = '',
                 coupling_ref: str = '', pose_json: str = '{}', approach_json: str = '[]', lock_kind: str = '',
                 lock_holds_without_power: str = '', hold_torque_nm: str = '', hold_axial_n: str = '',
                 hold_moment_nm: str = '', senses_seated: str = '', drive_unit_ref: str = '', feeds_head: str = '', source: str = '',
                 notes: str = '', is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.kind = kind
        self.cell_ref = cell_ref
        self.jig_ref = jig_ref
        self.coupling_ref = coupling_ref
        self.pose_json = pose_json
        self.approach_json = approach_json
        self.lock_kind = lock_kind
        self.lock_holds_without_power = lock_holds_without_power
        self.hold_torque_nm = hold_torque_nm
        self.hold_axial_n = hold_axial_n
        self.hold_moment_nm = hold_moment_nm
        self.senses_seated = senses_seated
        self.drive_unit_ref = drive_unit_ref
        self.feeds_head = feeds_head
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
