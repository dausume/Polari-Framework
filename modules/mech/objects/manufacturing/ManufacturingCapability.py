"""
@module mech.objects.manufacturing.ManufacturingCapability

Row class ManufacturingCapability of the mech module, one class per file. DATA_MODEL_ALIGNMENT_PLAN §1a (F2),
EMBEDDED_PLAN_SET_REVIEW_R1 R-7 / R-11, slice dma-3. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ManufacturingCapability(treeObject):
    """WHAT ONE TOOL CAN DO, the same for everyone: a printer, a saw, a drill press, a tap set, a torque driver,
    or a supplier offering (operation kind `procure`). Its limits are separate ManufacturingLimit rows, one per
    limit, each with its unit, basis and source. Who may use the tool is NOT held here (a later ToolAccess row).
    mech seeds no capabilities; machines are seeded by other modules (voron, shopprofiles)."""

    @treeObjectInit
    def __init__(self, name='', label='', operation_kind='', process='', tool_ref='',
                 is_prior=False, provenance_id='', notes='', manager=None):
        #: Capability id, e.g. 'voron-0.2-fdm' or 'miter-saw-cut'. ManufacturingLimit.capability_ref names it.
        self.name = name
        #: Title shown on pages.
        self.label = label
        #: shape | join | condition-change | promote | procure  (_shared.OPERATION_KINDS)
        self.operation_kind = operation_kind
        #: Process name, e.g. fdm-print, saw-cut, drill, tap, hand-assembly, torque-driver.
        self.process = process
        #: The tool or machine row this describes, by NAME in another module, e.g.
        #: 'voron.PrinterDefinition:voron-2.4-350' ('' = a generic or catalogue tool). Never imported.
        self.tool_ref = tool_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
