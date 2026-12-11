"""
@module plant_composites.objects.composite.PlantCompositePressRun

Row class PlantCompositePressRun of the plant_composites module (arc bpc).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositePressRun(treeObject):
    """What it is:
    ONE LOGGED PRESS CYCLE: what was pressed and what the sensors recorded (platen and mat temperature, force, time
    above temperature, unloading temperature, the fume chain). Whether the product is qualified is DERIVED by the
    press-run check against the process limits, never stored (D-bpc-4 / D-bpc-5)."""

    @treeObjectInit
    def __init__(self, name: str = '', layup_ref: str = '', press_ref: str = '', date: str = '',
                 platen_max_C: float = 0.0, mat_surface_max_C: float = 0.0, mat_core_max_C: float = 0.0,
                 time_above_210C_min: float = 0.0, pressure_max_MPa: float = 0.0, press_time_min: float = 0.0,
                 degas_steps: int = 0, unload_core_C: float = 0.0, hot_stacked: bool = False,
                 fume_chain_on: bool = False, fume_chain_qualified: bool = False, smoke_alarm: bool = False,
                 log_json: str = '{}', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'run:<site>:<n>'
        self.layup_ref = layup_ref  #: PlantCompositeLayup
        self.press_ref = press_ref  #: press implementation (until mfr-4 rows exist: a free name)
        self.date = date
        self.platen_max_C = platen_max_C  #: highest platen temperature logged
        self.mat_surface_max_C = mat_surface_max_C
        self.mat_core_max_C = mat_core_max_C
        self.time_above_210C_min = time_above_210C_min  #: cumulative mat-surface minutes above 210 C
        self.pressure_max_MPa = pressure_max_MPa
        self.press_time_min = press_time_min
        self.degas_steps = degas_steps
        self.unload_core_C = unload_core_C  #: board core temperature when unloaded (0 = not logged)
        self.hot_stacked = hot_stacked  #: boards stacked before cooling
        self.fume_chain_on = fume_chain_on  #: capture + treatment running the whole cycle
        self.fume_chain_qualified = fume_chain_qualified  #: the chain itself has been qualified (D-bpc-5)
        self.smoke_alarm = smoke_alarm  #: smoke / CO / VOC alarm tripped during the run
        self.log_json = log_json  #: raw sensor log or a pointer to it
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
