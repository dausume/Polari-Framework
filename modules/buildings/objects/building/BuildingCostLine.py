"""
@module buildings.objects.building.BuildingCostLine

Row class BuildingCostLine of the buildings module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BuildingCostLine(treeObject):
    """What it is: ONE COST OF A BUILD THAT IS NOT A MATERIAL: land, permits, labour, carrying costs, travel, tools.
    Related concepts: BuildingOrder (order_ref).
    How it is measured or derived: the sheet's row. amount is used only when amount_stated; a blank is not 0. A row that
    is its group's own total says so (is_group_total), so nothing is counted twice."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 order_ref: str = '',
                 row: int = 0,
                 group_printed: str = '',
                 item: str = '',
                 is_group_total: bool = False,
                 amount: float = 0.0,
                 amount_stated: bool = False,
                 currency: str = '',
                 amount_printed: str = '',
                 quote: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.order_ref = order_ref
        self.row = row
        self.group_printed = group_printed  #: the sheet's group, e.g. Labor
        self.item = item  #: as printed
        self.is_group_total = is_group_total  #: the group's own total line
        self.amount = amount  #: only meaningful when amount_stated
        self.amount_stated = amount_stated
        self.currency = currency  #: USD where the sheet prints $ (a Missouri build)
        self.amount_printed = amount_printed
        self.quote = quote
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
