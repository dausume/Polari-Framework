"""
@module engineered_items.objects.item.EngineeredItemDiscipline

Row class EngineeredItemDiscipline of the engineered_items module - one class per file (design §7); arc eit.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItemDiscipline(treeObject):
    """What it is: ONE DISCIPLINE a facet can belong to, as rows so a new discipline is data (D-eit-3), and as a tree
    (electronic > board, pcb, circuit; manufacturing > casting, printing). `class_prefix` is the facet name used as a
    class-name prefix where a term overlaps between domains (Dustin 2026-12-08; FACET_PREFIX_AUDIT): Mech, Board,
    Pcb, Magnetic, ... `modules_json` the modules whose rows usually supply this facet.
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', parent: str = '', class_prefix: str = '',
                 modules_json: str = '[]', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name
        self.display_name = display_name
        self.parent = parent              #: the broader discipline ('' = top)
        self.class_prefix = class_prefix  #: facet prefix for class names (FACET_PREFIX_AUDIT §1)
        self.modules_json = modules_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
