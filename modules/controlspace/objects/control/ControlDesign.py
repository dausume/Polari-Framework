"""
@module controlspace.objects.control.ControlDesign

Row class ControlDesign of the controlspace module, one class per file (CONTROL_SPACE_PLAN cs-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlDesign(treeObject):
    """What it is: one control loop drawn as a block diagram (a setpoint, a measurement, a PID and what shapes its
    output), the unit that is checked, simulated against a control-plant, and built into a board's firmware. Its blocks are
    ControlNode rows that name it.

    Fields: `period_s` is how often the loop runs, in seconds; it has no default, and a design without one is
    refused, because every gain means something only at a known period. `revision` goes up by one each time the
    design changes in a way the firmware must be rebuilt for; a board reports the revision it was built from
    (ControlLoopState.design_rev), so a board running an older design is visible. `frac_bits` and `report_every` are needed only to
    build firmware: how many fraction bits the board's fixed-point counts carry (one count = 2^-frac_bits of the SI
    unit) and every how many periods the board sends a report; neither has a default, and a design without them
    still validates and simulates but is refused by the firmware compiler. `control_plant_ref` names what the loop
    drives (a drive, an axis), free text until a bench binds it.

    Related concepts: ControlNode (its blocks); ControlLoopState (the object that commands a built loop and carries
    its report); LogicBlockDesign (the same idea for digital logic).
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', description: str = '', period_s: float = None,
                 revision: int = 0, frac_bits: int = None, report_every: int = None, control_plant_ref: str = '', notes: str = '', is_prior: bool = False,
                 provenance_id: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.description = description
        self.period_s = period_s  # seconds; None = not stated (the design is refused until it is)
        self.revision = revision
        self.frac_bits = frac_bits  # fixed-point fraction bits for the firmware; None = not stated (no compile)
        self.report_every = report_every  # the board reports every this many periods; None = not stated
        self.control_plant_ref = control_plant_ref
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
