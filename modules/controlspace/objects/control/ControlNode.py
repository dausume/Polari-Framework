"""
@module controlspace.objects.control.ControlNode

Row class ControlNode of the controlspace module, one class per file (CONTROL_SPACE_PLAN cs-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlNode(treeObject):
    """What it is: one block on a control design's diagram. Every block has one output; `inputs_json` lists the
    blocks that feed it, by name, in port order.

    Fields: `kind` is one of controlspace.custom.control_sim.NODE_KINDS (setpoint, measurement, feedforward, sum,
    gain, pid, limit, rate_limit, lowpass, deadband, output). `params_json` holds the numbers that kind needs
    (control_sim.SHAPE lists them); nothing has a default, so a pid with no `kd` is refused rather than run with a
    guessed one. A setpoint, measurement or output block may state `lo`, `hi` and `unit`: the range and SI unit of
    its value, which is also what a fixed-point board derives its count size from.

    A `pid` node takes the error as its input and may take a second: the upper limit of its output for this period
    (a current cap that falls with speed). The anti-windup then sees that limit; `out_max` stays the limit that is
    never passed.

    Related concepts: ControlDesign (the diagram it is on, named by `design_name`); LogicBlockNode (the same row
    shape for digital logic).
    """

    @treeObjectInit
    def __init__(self, name: str = '', design_name: str = '', kind: str = '', params_json: str = '{}',
                 inputs_json: str = '[]', description: str = '', is_prior: bool = False, provenance_id: str = '',
                 manager=None):
        self.name = name
        self.design_name = design_name
        self.kind = kind
        self.params_json = params_json  # JSON dict: the numbers this kind needs
        self.inputs_json = inputs_json  # JSON list of source node names, in port order
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
