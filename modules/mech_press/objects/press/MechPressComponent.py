"""
@module mech_press.objects.press.MechPressComponent

Row class MechPressComponent of the mech_press module (arc mfd, mfd-4).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPressComponent(treeObject):
    """What it is:
    ONE BOUGHT PRESS COMPONENT AS ITS DATASHEET STATES IT: a hand pump (two-stage displacements, handle effort at
    rated pressure, usable oil), an electric pump (motor, low- and high-pressure flow), a cylinder (effective area,
    stroke) or an insulation board (temperature limit, hot compressive strength, conductivity). 0 = not stated, never
    a default; every row carries its source and label ([Datasheet] etc.)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = '', maker_model: str = '',
                 max_bar: float = 0.0, relief_bar: float = 0.0, lp_disp_cm3: float = 0.0, lp_max_bar: float = 0.0,
                 hp_disp_cm3: float = 0.0, handle_force_N: float = 0.0, usable_oil_cm3: float = 0.0,
                 area_cm2: float = 0.0, pull_area_cm2: float = 0.0, stroke_mm: float = 0.0, motor_kW: float = 0.0,
                 flow_lp_l_min: float = 0.0, flow_hp_l_min: float = 0.0, flow_hz: float = 0.0, max_temp_C: float = 0.0,
                 compressive_hot_MPa: float = 0.0, compressive_at_C: float = 0.0, conductivity_W_mK: float = 0.0,
                 source_url: str = '', source_label: str = '', source_year: str = '', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'press-part:<kebab>'
        self.display_name = display_name
        self.kind = kind  #: COMPONENT_KINDS
        self.maker_model = maker_model
        self.max_bar = max_bar  #: rated pressure
        self.relief_bar = relief_bar  #: the part's own internal relief (pumps)
        self.lp_disp_cm3 = lp_disp_cm3  #: hand pump first (low-pressure) stage per stroke
        self.lp_max_bar = lp_max_bar  #: pressure where the first stage hands over
        self.hp_disp_cm3 = hp_disp_cm3  #: hand pump second (high-pressure) stage per stroke
        self.handle_force_N = handle_force_N  #: handle effort at max_bar
        self.usable_oil_cm3 = usable_oil_cm3
        self.area_cm2 = area_cm2  #: cylinder effective (push) area
        self.pull_area_cm2 = pull_area_cm2
        self.stroke_mm = stroke_mm
        self.motor_kW = motor_kW
        self.flow_lp_l_min = flow_lp_l_min  #: electric pump, low-pressure stage
        self.flow_hp_l_min = flow_hp_l_min  #: electric pump at max_bar
        self.flow_hz = flow_hz  #: mains frequency the flows are stated at (50 Hz flow = 5/6 of 60 Hz, per the sheet)
        self.max_temp_C = max_temp_C  #: insulation: max continuous
        self.compressive_hot_MPa = compressive_hot_MPa
        self.compressive_at_C = compressive_at_C
        self.conductivity_W_mK = conductivity_W_mK
        self.source_url = source_url
        self.source_label = source_label  #: [Datasheet] / [Standard-summary] / ...
        self.source_year = source_year
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
