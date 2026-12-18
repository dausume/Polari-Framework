"""
@module buildings.objects.building.BuildingOrder

Row class BuildingOrder of the buildings module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BuildingOrder(treeObject):
    """What it is: ONE BUY LIST for one or more builds: the sheet a builder ordered from. It is NOT a design quantity: it
    may cover several buildings, spares and tools.
    Related concepts: BuildingOrderLine and BuildingCostLine rows name it; building_refs_json names the Building rows it
    covers, as far as the sheet says.
    How it is measured or derived: fetched file with its sha1; counts of lines used and left out, with the reasons."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 building_refs_json: str = '[]',
                 covers_note: str = '',
                 source: str = '',
                 source_sha1: str = '',
                 fetched: str = '',
                 linked_from: str = '',
                 unit_note: str = '',
                 materials_total_printed: str = '',
                 lines_used: int = 0,
                 lines_skipped_json: str = '{}',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.building_refs_json = building_refs_json  #: Building names the sheet covers
        self.covers_note = covers_note  #: what the sheet says about how many buildings it is for (quotes)
        self.source = source  #: the sheet URL
        self.source_sha1 = source_sha1
        self.fetched = fetched
        self.linked_from = linked_from  #: the page that links it
        self.unit_note = unit_note  #: what the sheet says, or does not say, about units
        self.materials_total_printed = materials_total_printed
        self.lines_used = lines_used
        self.lines_skipped_json = lines_skipped_json  #: {reason: count} for lines not turned into rows
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
