"""
@module buildings.objects.building.BuildingSystem

Row class BuildingSystem of the buildings module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BuildingSystem(treeObject):
    """What it is: ONE SYSTEM OF A BUILDING (foundation, framing, envelope, plumbing, electrical, ...): the way a building
    is divided for buying, building and checking.
    Related concepts: BuildingOrderLine.system_ref. The same systems serve every building kind.
    How it is measured or derived: the list is ours, chosen to fit the sections builders' own sheets use."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 summary: str = '',
                 order_index: int = 0,
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.summary = summary
        self.order_index = order_index  #: rough build order
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
