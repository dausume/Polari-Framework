"""
@module openmachines.objects.open_design.MachineModuleParameter

Row class MachineModuleParameter of the openmachines module (arc mpm, mpm-4).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachineModuleParameter(treeObject):
    """What it is: ONE VALUE AN OSE MACHINE STATES FOR A KNOB OF A SHARED MODULE (a Power Cube's engine power, a
    cylinder's bore, a motor's displacement), taken from a cited OpenDesignSpec row. Together they are the populated
    region of the module's parameter space: a study's default bounds are their min..max (D-mpm-4: the objective is
    chosen per study). Values are metric, in the knob's unit (mpm-4m); the printed value and unit are kept beside them."""

    @treeObjectInit
    def __init__(self, name: str = '', archetype_ref: str = '', group_ref: str = '', param: str = '',
                 unit: str = '', value: float = 0.0, low: float = 0.0, high: float = 0.0, printed_value: float = 0.0,
                 printed_low: float = 0.0, printed_high: float = 0.0, printed_unit: str = '', project_ref: str = '',
                 spec_ref: str = '', source: str = '', quote: str = '', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: 'mmp:<archetype>:<knob>:<spec name>'
        self.archetype_ref = archetype_ref  #: PartArchetypeDefinition (composition), e.g. at-om-power-cube
        self.group_ref = group_ref          #: MachineModuleGroup
        self.param = param                  #: the archetype knob
        self.unit = unit                    #: metric (kW, bar, cm^3/rev, mm)
        self.value = value                  #: a single stated value (0 = a range instead)
        self.low = low                      #: a stated range (0, 0 = a single value)
        self.high = high
        self.printed_value = printed_value  #: the spec's number, as printed
        self.printed_low = printed_low
        self.printed_high = printed_high
        self.printed_unit = printed_unit    #: the spec's unit, as printed (hp, psi, cu in, in ...)
        self.project_ref = project_ref      #: the machine that states it
        self.spec_ref = spec_ref            #: OpenDesignSpec name
        self.source = source
        self.quote = quote
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
