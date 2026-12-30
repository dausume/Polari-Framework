"""
@module controlspace.objects.control.ControlLoopState

Row class ControlLoopState of the controlspace module, one class per file (CONTROL_SPACE_PLAN cs-2). Its fields are
exactly controlspace.custom.control_state.FIELDS (the selftest holds them equal).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlLoopState(treeObject):
    """What it is: the state of ONE control loop on ONE device, and the way anything commands it. An agent, a
    person or a bench sets `setpoint` and `enable` with a COMMAND NUMBER (`command_id`); the device does (or
    refuses) it and says in every report which command it last answered (`last_command_id`) and how
    (`last_command_result`). A command counts as done only when a report names its number from the same device
    start (`boot_session`) it was sent into; a restart in between means "not known, send again", never "done".

    This Polari object is the home of the data and the one thing that travels: to a real board through the
    standing generated wire format (a GrpcExposure of this class, enabled by a person), and in the same form to a
    simulated device in the twin and in simReal (Dustin 2026-12-25: Polari and the isle are what shuttles between
    real and sim, so they are the shuttle in sim and simReal too). Nothing is hand-written per transport.

    Fields: every number is a float in its SI unit (`setpoint`, `measurement` and `error` in the setpoint block's
    unit, `output` in the output block's). A board with no floating-point unit turns them into integer counts
    INSIDE its firmware and back before it reports (controlspace.custom.control_wire is the reference for that).
    `design` and `design_rev` say which ControlDesign the device was built from; the gains live there, not here, so
    a command cannot retune a loop. `status` is idle | active | saturated | fault; `saturated` says the output is at
    a limit. `seq` counts the reports sent.

    Related concepts: ControlDesign (what the loop is); LightStateV2 (the firmware pattern this follows).
    """

    @treeObjectInit
    def __init__(self, name: str = '', seq: int = 0, boot_session: int = 0, design: str = '', design_rev: int = 0,
                 enable: bool = False, setpoint: float = 0.0, command_id: int = 0, measurement: float = 0.0,
                 output: float = 0.0, error: float = 0.0, saturated: bool = False, last_command_id: int = 0,
                 last_command_result: str = '', status: str = '', manager=None):
        self.name = name  # the Push match key: the loop's name on its device
        self.seq = seq  # wire frame counter
        self.boot_session = boot_session  # picked anew at every device start
        self.design = design  # the ControlDesign the firmware was built from
        self.design_rev = design_rev  # that design's revision
        self.enable = enable  # the loop drives its actuator; set to command, reported back
        self.setpoint = setpoint  # commanded value, SI; set to command, reported back
        self.command_id = command_id  # DOWN only: the number of the command being sent (1..65535, 0 = none)
        self.measurement = measurement  # UP: what the loop measured this period, SI
        self.output = output  # UP: what the loop sent to its actuator this period, SI
        self.error = error  # UP: setpoint - measurement
        self.saturated = saturated  # UP: the output is at a limit
        self.last_command_id = last_command_id  # UP: the last command answered (0 = none since start)
        self.last_command_result = last_command_result  # UP: applied | rejected-invalid | rejected-busy
        self.status = status  # idle | active | saturated | fault
