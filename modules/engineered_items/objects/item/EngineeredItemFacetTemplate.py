"""
@module engineered_items.objects.item.EngineeredItemFacetTemplate

Row class EngineeredItemFacetTemplate of the engineered_items module - one class per file (design §7); arc eit.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItemFacetTemplate(treeObject):
    """What it is: THE FACET TREE AN ARCHETYPE SHOULD HAVE - for at-stepper-motor: mechanical {casing, body},
    electrical {motor-card, driver}, behaviour {model}, multiphysics {field-model, thermal}, electronic {connector},
    assembly {used-in}, supply {price}. An item of that archetype gets every leaf; leaves no rule fills stay
    `missing`, so coverage says what is not yet defined. `facets_json` = [{discipline, aspect, required}].
    """

    @treeObjectInit
    def __init__(self, name: str = '', archetype_ref: str = '', facets_json: str = '[]', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.archetype_ref = archetype_ref  #: PartArchetypeDefinition name ('*' = any item)
        self.facets_json = facets_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
