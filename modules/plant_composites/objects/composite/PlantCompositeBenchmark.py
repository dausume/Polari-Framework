"""
@module plant_composites.objects.composite.PlantCompositeBenchmark

Row class PlantCompositeBenchmark of the plant_composites module (arc bpc).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositeBenchmark(treeObject):
    """What it is:
    ONE PUBLISHED BINDERLESS (or bio-glued) BOARD RESULT: the conditions and the properties the authors measured, with
    the source, year and evidence label. These are the positive controls a new press reproduces to calibrate itself
    (research §'recommended first experiments'). 0 means 'not reported'. A benchmark whose conditions are outside our
    process limits is kept as a reference only; the limit check says so, never the row."""

    @treeObjectInit
    def __init__(self, name: str = '', feedstock_ref: str = '', pretreatment: str = '', bond_route: str = 'binderless',
                 density_kg_m3: float = 0.0, density_high_kg_m3: float = 0.0, press_temp_C: float = 0.0,
                 pressure_MPa: float = 0.0, press_time_min: float = 0.0, thickness_mm: float = 0.0,
                 mor_MPa: float = 0.0, moe_GPa: float = 0.0, ib_MPa: float = 0.0, ts_24h_pct: float = 0.0,
                 standard_reached: str = '', caveat: str = '', evidence: str = 'demonstrated', source: str = '',
                 source_url: str = '', via: str = '', year: int = 0, is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name  #: 'bench:<kebab>'
        self.feedstock_ref = feedstock_ref  #: PlantCompositeFeedstock
        self.pretreatment = pretreatment  #: 'none', 'steam-explosion 220 C 2 min', 'refined', ...
        self.bond_route = bond_route  #: 'binderless', 'natural-additive', 'bio-adhesive'
        self.density_kg_m3 = density_kg_m3  #: board density (low end when a range)
        self.density_high_kg_m3 = density_high_kg_m3  #: high end when a range (0 = single value)
        self.press_temp_C = press_temp_C  #: highest platen temperature used
        self.pressure_MPa = pressure_MPa
        self.press_time_min = press_time_min
        self.thickness_mm = thickness_mm
        self.mor_MPa = mor_MPa  #: bending strength
        self.moe_GPa = moe_GPa  #: bending modulus
        self.ib_MPa = ib_MPa  #: internal bond
        self.ts_24h_pct = ts_24h_pct  #: thickness swelling, 24 h
        self.standard_reached = standard_reached  #: as the source states it
        self.caveat = caveat  #: what the source says went wrong (blistering, lost integrity in water, ...)
        self.evidence = evidence  #: EVIDENCE
        self.source = source  #: authors + year + journal
        self.source_url = source_url
        self.via = via  #: the review the numbers were read through, when not the primary paper
        self.year = year  #: publication year of the primary source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
