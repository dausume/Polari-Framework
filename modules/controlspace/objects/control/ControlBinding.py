"""
@module controlspace.objects.control.ControlBinding

Row class ControlBinding of the controlspace module, one class per file (CONTROL_SPACE_PLAN cs-4b).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlBinding(treeObject):
    """What it is: one control loop placed on one board: which design runs, under which loop name, and which
    sensor and drive it is wired to. It is everything the firmware generator needs beyond the design itself.

    Fields: `design_name` is the ControlDesign; `loop_name` the name the board reports under (the name of its
    ControlLoopState); `device_id` its wire device id; `board` the board definition (`arduino-uno-r3`, or `can-drive-unit`, below).
    `sensor_json` and `drive_json` each hold a `kind` and that kind's numbers, all stated, none defaulted, with a
    `source` saying where they came from (controlspace.custom.control_binding lists them):
      sensor  {"kind": "potentiometer", "adc_channel": 0..5, "value_at_gnd": SI, "value_at_ref": SI, "source": ...}
              the measured value with the wiper at the GND end and at the AVcc end of its travel
      drive   {"kind": "pwm", "pwm_pin": 5|6|9|10, "value_at_full_duty": SI, "direction_pin": 2..13 (optional),
               "source": ...}   the output that full duty stands for; the direction pin is high for positive

    A drive unit behind a CAN bus is the board `can-drive-unit` (CONTROL_SPACE_PLAN cs-11; controlspace.custom.control_gateway
    lists the entries). The drive unit runs its maker's firmware, so nothing is compiled: `design_name` is the design
    that MODELS its loops (its setpoint's lo / hi are the drive unit's travel, and the twin runs it), and
      sensor  {"kind": "drive_unit", "source": ...}    the drive unit's own encoder, read over the bus
      drive   {"kind": "can_drive_unit", "node": 1..63, "send_period_s": s, "max_velocity_rad_s": rad/s, "source": ...,
               "twin": {...}}   `twin` states what a real drive unit says of itself, for the simulated one only

    Related concepts: ControlDesign; ControlLoopState (what the bound board reports); the board module's
    `pol board gen --compiler controlspace-loop` (how the project is made and built).
    """

    @treeObjectInit
    def __init__(self, name: str = '', design_name: str = '', loop_name: str = '', device_id: int = 0,
                 board: str = '', sensor_json: str = '{}', drive_json: str = '{}', notes: str = '',
                 is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.design_name = design_name
        self.loop_name = loop_name
        self.device_id = device_id
        self.board = board
        self.sensor_json = sensor_json
        self.drive_json = drive_json
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
