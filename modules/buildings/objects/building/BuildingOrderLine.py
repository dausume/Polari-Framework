"""
@module buildings.objects.building.BuildingOrderLine

Row class BuildingOrderLine of the buildings module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BuildingOrderLine(treeObject):
    """What it is: ONE LINE OF A BUY LIST: an item as printed, its count, and the sheet's own note on what it is for.
    Related concepts: BuildingOrder (order_ref), BuildingSystem (system_ref).
    How it is measured or derived: the sheet's row. quantity_unit is 'as printed' when the sheet states no unit (pieces,
    boxes, sheets, feet or watts). The section is the sheet's header; the system is our reading of that header."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 order_ref: str = '',
                 row: int = 0,
                 item: str = '',
                 section_printed: str = '',
                 system_ref: str = '',
                 quantity: float = 0.0,
                 quantity_unit: str = '',
                 price_printed: str = '',
                 total_printed: str = '',
                 purpose: str = '',
                 quote: str = '',
                 product_ref: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.order_ref = order_ref
        self.row = row  #: the sheet's row number
        self.item = item  #: as printed
        self.section_printed = section_printed  #: the sheet's own section header above this line
        self.system_ref = system_ref  #: BuildingSystem; ours
        self.quantity = quantity
        self.quantity_unit = quantity_unit  #: ORDER_UNITS
        self.price_printed = price_printed
        self.total_printed = total_printed
        self.purpose = purpose  #: the sheet's Purpose column: often the real unit, or how many buildings the count is for
        self.quote = quote  #: the row, without link and note columns
        self.product_ref = product_ref  #: BuildingProduct, where the item names a size we can stand behind (bld-2)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
