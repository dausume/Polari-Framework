"""
@module buildings_greenhouses.objects.greenhouse.GreenhouseModule

Row class GreenhouseModule of the buildings_greenhouses module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class GreenhouseModule(treeObject):
    """What it is: ONE KIND OF PREBUILT MODULE a modular greenhouse is assembled from (a roof module, a wall with a vent,
    a door): how many the build has, what one is made of, and the glazing panels cut for it.
    Related concepts: buildings Building (building_ref) and BuildingOrder (order_ref): the same workbook holds the buy
    list and one sheet per module.
    How it is measured or derived: the workbook's own sheets. The count is the number in the sheet's name. parts_json
    is the sheet's rows (item, amount for one module) as printed, with no unit claimed. glazing_json is the glazing
    table's rows for the same module, as printed and in mm (1 in = 25.4 mm exactly). Where two sheets disagree, both
    are kept and notes says so."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 building_ref: str = '',
                 order_ref: str = '',
                 module_printed: str = '',
                 count: int = 0,
                 count_stated: bool = False,
                 count_quote: str = '',
                 parts_json: str = '[]',
                 parts_left_out: int = 0,
                 glazing_group_printed: str = '',
                 glazing_json: str = '[]',
                 glazing_note: str = '',
                 source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.building_ref = building_ref  #: buildings Building
        self.order_ref = order_ref  #: buildings BuildingOrder: the workbook
        self.module_printed = module_printed  #: the sheet's name, as printed
        self.count = count
        self.count_stated = count_stated
        self.count_quote = count_quote
        self.parts_json = parts_json  #: [{row, item, per_module, group}] as printed
        self.parts_left_out = parts_left_out  #: rows of the sheet with no amount for one module
        self.glazing_group_printed = glazing_group_printed  #: the glazing table's name for this module
        self.glazing_json = glazing_json  #: [{row, size_printed, modules, per_module, total, width_mm, length_mm}]
        self.glazing_note = glazing_note  #: the glazing table's note on thickness, as printed
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
