"""
@module buildings.objects.building.Building

Row class Building of the buildings module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class Building(treeObject):
    """What it is: ONE BUILDING DESIGN OR BUILD (a house model, a greenhouse) as its publisher describes it.
    Related concepts: its project page is an openmachines OpenDesignProject (a data reference, never an import);
    BuildingOrder and the sub-modules' rows (buildings_homes HomeModel) point at it by name.
    How it is measured or derived: every fact is a quote from the publisher's page; nothing is estimated."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 building_kind: str = '',
                 project_ref: str = '',
                 model_name: str = '',
                 place: str = '',
                 build_began: str = '',
                 status_quote: str = '',
                 source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.building_kind = building_kind  #: BUILDING_KINDS; each kind has its own sub-module
        self.project_ref = project_ref  #: openmachines OpenDesignProject name (data reference)
        self.model_name = model_name  #: the publisher's model name, e.g. Rosebud 1300
        self.place = place  #: where it was built, as stated
        self.build_began = build_began  #: as stated
        self.status_quote = status_quote
        self.source = source  #: page URL and revision
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
