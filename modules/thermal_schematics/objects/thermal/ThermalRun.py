"""
@module thermal_schematics.objects.thermal.ThermalRun

Row class ThermalRun of the thermal_schematics module (arc tsc, AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalRun(treeObject):
    """What it is:
    ONE SOLVE OF A SCHEMATIC IN AN ENVIRONMENT, kept side by side with earlier ones: each ambient case (the
    environment's min and max) with every node temperature, every element's heat flow (W and BTU/h), each heater's
    power and duty; every window graded (occurs / near / clear / unknown) with its margin; the worst verdict; and
    what had no value (gaps_json)."""

    @treeObjectInit
    def __init__(self, name: str = '', schematic_ref: str = '', environment_ref: str = '', seq: int = 0,
                 mode: str = 'steady', cases_json: str = '[]', windows_json: str = '[]', verdict: str = '',
                 gaps_json: str = '[]', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thermal-run:<schematic>|<seq>'
        self.schematic_ref = schematic_ref
        self.environment_ref = environment_ref
        self.seq = seq
        self.mode = mode  #: steady | transient
        self.cases_json = cases_json
        self.windows_json = windows_json
        self.verdict = verdict  #: worst window status
        self.gaps_json = gaps_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
