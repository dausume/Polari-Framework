"""
@module controlspace.objects.control.ControlPlant

Row class ControlPlant of the controlspace module, one class per file (CONTROL_SPACE_PLAN cs-4a).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlPlant(treeObject):
    """What it is: a simple model of the thing a control loop drives, to try a design against before any hardware
    or full simulation: how the measured value answers the loop's output.

    Fields: `kind` is one of controlspace.custom.control_analyses.PLANT_KINDS: `first_order` (the measurement
    settles toward gain x output with time constant tau_s) or `mass_damper` (a mass pushed by the output against
    damping and a steady load; the measurement is its position). `params_json` holds that kind's numbers in SI
    units; none has a default. `source` says where the numbers came from (a datasheet, a bench measurement, a
    hand calculation): a control-plant with no source is refused, because a response computed from made-up numbers reads
    exactly like a real one. `input_unit` is the unit of the loop's output, `output_unit` of its measurement.

    Related concepts: ControlDesign (the loop tried against it); ControlRun (each kept trial). A full mechanical
    model (a MuJoCo world) is the other, later kind of control-plant.
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = '', params_json: str = '{}',
                 input_unit: str = '', output_unit: str = '', source: str = '', notes: str = '',
                 is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.kind = kind
        self.params_json = params_json
        self.input_unit = input_unit
        self.output_unit = output_unit
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
