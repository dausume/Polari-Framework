"""
@module plant_composites.objects.composite.PlantCompositeLayup

Row class PlantCompositeLayup of the plant_composites module (arc bpc).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositeLayup(treeObject):
    """What it is:
    ONE PANEL FORMULATION, the digital definition of plan §9: target density and thickness, the pressing recipe and
    the coating. Its plies are PlantCompositePly rows (no open layup schema exists, research report: this is the
    Polari-native one). Properties are never stored here: they come from test results."""

    @treeObjectInit
    def __init__(self, name: str = '', architecture: str = 'random-fibre', target_density_kg_m3: float = 0.0,
                 thickness_mm: float = 0.0, panel_x_mm: float = 0.0, panel_y_mm: float = 0.0,
                 press_temp_C: float = 0.0, pressure_MPa: float = 0.0, press_time_min: float = 0.0,
                 degas_steps: int = 0, cool_before_release: bool = False, mat_moisture_pct: float = 0.0,
                 pretreatment: str = '', pretreatment_json: str = '{}', coating: str = '',
                 bond_route: str = 'binderless', time_above_210C_min: float = 0.0, material_ref: str = '',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'layup:<kebab>'
        self.architecture = architecture  #: ARCHITECTURES
        self.target_density_kg_m3 = target_density_kg_m3
        self.thickness_mm = thickness_mm  #: pressed thickness
        self.panel_x_mm = panel_x_mm  #: pressed size
        self.panel_y_mm = panel_y_mm
        self.press_temp_C = press_temp_C  #: platen setpoint
        self.pressure_MPa = pressure_MPa
        self.press_time_min = press_time_min
        self.degas_steps = degas_steps  #: pressure-release steps before opening (steam escape, against blistering)
        self.cool_before_release = cool_before_release
        self.mat_moisture_pct = mat_moisture_pct  #: moisture content of the mat going in
        self.pretreatment = pretreatment  #: 'none', 'steam-explosion', 'steam-injection', 'hot-water', ...
        self.pretreatment_json = pretreatment_json  #: pretreatment parameters (temperature, time, severity)
        self.coating = coating  #: '' = board only; 'sol-gel-teos' etc. = a coated system (D-bpc-2)
        self.bond_route = bond_route  #: 'binderless', 'natural-additive', 'bio-adhesive'
        self.time_above_210C_min = time_above_210C_min  #: planned mat-surface minutes above 210 C per cycle
        self.material_ref = material_ref  #: core material row once one is made for it
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
