"""
@module engineered_items.objects.item.EngineeredItemAlias

Row class EngineeredItemAlias of the engineered_items module - one class per file (design §7); arc eit.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItemAlias(treeObject):
    """What it is: ONE OTHER NAME FOR THE SAME THING, as data. Modules name one real thing differently
    ('arduino-uno-r3' / 'uno-r3' / 'arduino-starter-kit:arduino-uno'); renaming is deferred (eit-0), so a link rule
    with `use_aliases` matches the root name OR any alias whose `canonical` is that name. `scope_class` limits the
    alias to rows of one class ('' = any). `source` says where the identity is stated (a module's own alias table,
    a link field), so no identity is invented here.
    """

    @treeObjectInit
    def __init__(self, name: str = '', canonical: str = '', alias: str = '', scope_class: str = '',
                 basis: str = 'cited', source: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                    #: 'alias:<canonical>=<alias>'
        self.canonical = canonical          #: the root row's name (what items are built from)
        self.alias = alias                  #: the other name
        self.scope_class = scope_class      #: only for rows of this class ('' = any)
        self.basis = basis
        self.source = source                #: where the identity is stated (file:symbol or row.field)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
