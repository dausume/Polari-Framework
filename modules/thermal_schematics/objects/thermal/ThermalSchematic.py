"""
@module thermal_schematics.objects.thermal.ThermalSchematic

Row class ThermalSchematic of the thermal_schematics module (arc tsc, AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalSchematic(treeObject):
    """What it is:
    ONE THERMAL SCHEMATIC: a lumped network of ThermalNode rows joined by ThermalElement rows - the circuit equivalent
    for heat - for one subject (a press design, a battery pack, a bench, a machine). `states` lists the operating
    states the schematic is in (e.g. charging) so that windows that apply only in a state are graded; the environment
    names the ambient range it is solved at."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', subject_ref: str = '', environment_ref: str = '',
                 states: str = '', generated_by: str = '', gaps_json: str = '[]', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thermal:<key>'
        self.display_name = display_name
        self.subject_ref = subject_ref  #: what it models (press:..., a network, a pack)
        self.environment_ref = environment_ref  #: ThermalEnvironment
        self.states = states  #: comma list of active states
        self.generated_by = generated_by  #: the generator, or by hand
        self.gaps_json = gaps_json  #: what the generator could not fill
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
