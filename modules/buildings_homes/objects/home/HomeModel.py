"""
@module buildings_homes.objects.home.HomeModel

Row class HomeModel of the buildings_homes module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class HomeModel(treeObject):
    """What it is: WHAT ONE HOME IS, beyond what any building is: its floor area, its solar array, what its materials
    cost and whether it was sold.
    Related concepts: buildings Building (building_ref).
    How it is measured or derived: each number stands beside the quote it comes from. Floor area is kept as printed
    (sf) and in m2 (1 ft = 0.3048 m exactly). A fact no page states is empty, with stated False."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 building_ref: str = '',
                 floor_area_printed: float = 0.0,
                 floor_area_unit: str = '',
                 floor_area_m2: float = 0.0,
                 floor_area_stated: bool = False,
                 floor_area_quote: str = '',
                 pv_kw: float = 0.0,
                 pv_stated: bool = False,
                 materials_cost: float = 0.0,
                 materials_cost_currency: str = '',
                 materials_cost_stated: bool = False,
                 cost_quote: str = '',
                 sold_quote: str = '',
                 source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.building_ref = building_ref  #: buildings Building
        self.floor_area_printed = floor_area_printed
        self.floor_area_unit = floor_area_unit  #: as printed
        self.floor_area_m2 = floor_area_m2
        self.floor_area_stated = floor_area_stated
        self.floor_area_quote = floor_area_quote
        self.pv_kw = pv_kw
        self.pv_stated = pv_stated
        self.materials_cost = materials_cost
        self.materials_cost_currency = materials_cost_currency
        self.materials_cost_stated = materials_cost_stated
        self.cost_quote = cost_quote  #: the quote for PV and materials cost
        self.sold_quote = sold_quote
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
