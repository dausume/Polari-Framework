"""
@module openmachines.objects.open_design.OpenDesignSpec

Row class OpenDesignSpec of the openmachines module (arc ose, ose-4).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OpenDesignSpec(treeObject):
    """What it is: ONE FIGURE A PUBLISHER STATES about an open design - an engine power, a lift capacity, a mass, a
    block size - with the page and the exact quote it was read from, in the units the page prints. A figure about
    what a machine can MAKE is a mech ManufacturingLimit instead (its capability); this row holds the rest. A derived
    figure (basis `derived`) carries its arithmetic and its cited inputs in notes. These are the publisher's claims,
    never our measurements: nothing here passes a check by itself. The metric_* fields are derived from the printed
    value and unit at seed time (openmachines_units), never typed; metric_basis says how."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', group: str = '', key: str = '', kind: str = 'value',
                 value: float = 0.0, low: float = 0.0, high: float = 0.0, text_value: str = '', unit: str = '',
                 basis: str = 'cited', source: str = '', quote: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', metric_value: float = 0.0, metric_low: float = 0.0,
                 metric_high: float = 0.0, metric_unit: str = '', metric_basis: str = '', manager=None):
        self.name = name                #: '<project>:<group>:<key>'
        self.project_ref = project_ref  #: OpenDesignProject name
        self.group = group              #: 'power', 'dimension', 'mass', 'rate', 'force-torque', 'hydraulic', ...
        self.key = key                  #: 'engine_power', 'lift_capacity', ...
        self.kind = kind                #: one of SPEC_KINDS
        self.value = value
        self.low = low
        self.high = high
        self.text_value = text_value
        self.unit = unit                #: as the page prints it ('hp', 'psi', 'lb', 'in')
        self.basis = basis              #: one of SPEC_BASES
        self.source = source            #: page URL (read <date>)
        self.quote = quote              #: the exact text on the page the figure is read from
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
        self.metric_value = metric_value  #: the printed value in metric (0 = absent, as value is)
        self.metric_low = metric_low
        self.metric_high = metric_high
        self.metric_unit = metric_unit    #: kW, bar, mm, kg, N, N·m, L, °C ... ('' when not converted)
        self.metric_basis = metric_basis  #: converted: <factor> | metric as printed | no unit system | no unit printed | no number | not converted: <why>
