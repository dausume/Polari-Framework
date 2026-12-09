"""
@module engineered_items.objects.item.EngineeredItemFacet

Row class EngineeredItemFacet of the engineered_items module - one class per file (design §7); arc eit.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItemFacet(treeObject):
    """What it is: ONE DISCIPLINE VIEW OF AN ITEM, as a node of a tree (Dustin 2026-12-08: "facets like most things in
    polari can be a tree of parent child relations"). A top facet names a discipline (mechanical); its children name
    aspects (casing, body); a leaf POINTS at the existing row that is that view, by class and name
    (MechPartVariant / motor-frame-nema-17) - it never copies the row.
    `state` defined | partial | missing | not-applicable: a template leaf with no row found is `missing` (kept, so
    coverage is honest: "only segments of it defined"); a row that exists but is an estimate or flagged is `partial`.
    A target that stops resolving is reported as missing by the reader, with the name kept.
    Related concepts: EngineeredItem, EngineeredItemDiscipline (the discipline vocabulary, itself a tree),
    EngineeredItemFacetTemplate (what an archetype should have), EngineeredItemLinkRule (how a leaf is found).
    """

    @treeObjectInit
    def __init__(self, name: str = '', item_ref: str = '', parent: str = '', discipline: str = '',
                 aspect: str = '', target_class: str = '', target_ref: str = '', state: str = 'missing',
                 basis: str = '', rule_ref: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                  #: '<item>/<discipline>[/<aspect>[/<n>]]'
        self.item_ref = item_ref          #: the EngineeredItem
        self.parent = parent              #: the parent facet ('' = a top discipline facet)
        self.discipline = discipline      #: an EngineeredItemDiscipline name (mechanical, electrical, ...)
        self.aspect = aspect              #: '' on a discipline node; casing, body, motor-card, price, ...
        self.target_class = target_class  #: the class of the row this leaf IS ('' on inner nodes)
        self.target_ref = target_ref      #: that row's name ('' = missing)
        self.state = state                #: defined | partial | missing | not-applicable
        self.basis = basis                #: cited | measured | derived | knob | undetermined
        self.rule_ref = rule_ref          #: the EngineeredItemLinkRule that found it ('' = by hand)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
