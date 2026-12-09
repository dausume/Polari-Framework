"""
@module engineered_items.objects.item.EngineeredItem

Row class EngineeredItem of the engineered_items module - one class per file (design §7); arc eit.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItem(treeObject):
    """What it is: ONE REAL THING, named once - a bought stepper motor, a board, a printed bracket, a filament, a
    shelf unit - at any level (material, component, part, subassembly, assembly, product), whatever disciplines
    describe it. Its discipline views are EngineeredItemFacet rows (a tree per item); the rows those facets point at
    stay in their own modules and are never copied here.
    `parent` is the PHYSICAL tree (the rotor's parent is the motor; the motor's parent the motor-on-plate assembly);
    the facet tree is separate. `archetype_ref` the kind of thing (a PartArchetypeDefinition name, e.g.
    at-stepper-motor), which also picks its EngineeredItemFacetTemplate. `coverage_json` is DERIVED by the item
    builder: per discipline, how many template leaves are defined / partial / missing.
    Related concepts: EngineeredItemFacet, EngineeredItemDiscipline, EngineeredItemFacetTemplate,
    EngineeredItemLinkRule, engineered_items.custom.item_view (the reader every module uses).
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', level: str = '', archetype_ref: str = '',
                 parent: str = '', maker: str = '', model: str = '', root_class: str = '', root_ref: str = '',
                 coverage_json: str = '{}', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name                    #: e.g. 'item:ldo-motors:ldo-42sth48-2504ac'
        self.display_name = display_name
        self.level = level                  #: one of LEVELS
        self.archetype_ref = archetype_ref  #: PartArchetypeDefinition name ('' = kind not stated)
        self.parent = parent                #: the EngineeredItem this is physically part of ('' = top)
        self.maker = maker                  #: bought items: the maker as the datasheet prints it
        self.model = model                  #: bought items: the model / part number
        self.root_class = root_class        #: the row the item was built from (e.g. MotorCatalogEntry)
        self.root_ref = root_ref            #: its name
        self.coverage_json = coverage_json  #: derived: {discipline: {defined, partial, missing}}
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
