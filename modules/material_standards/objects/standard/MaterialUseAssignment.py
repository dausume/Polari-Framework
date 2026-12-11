"""
@module material_standards.objects.standard.MaterialUseAssignment

Row class MaterialUseAssignment of the material_standards module - one class per file (design §7); arc msd.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MaterialUseAssignment(treeObject):
    """What it is: WHERE ONE PART'S MATERIAL WILL BE USED - the link between part design and the standards (Dustin
    2026-12-10: "something we interrelate when designing our parts"). The part is any row (`target_class` /
    `target_ref`: an EngineeredItem, a MechPartFamily, a MechPartInstance ...), the material is a core material or a
    feedstock, and the context plus the stated use conditions ({"temperature_c": 90}) select the requirements. The
    verdict is never stored: msd-check-assignment derives it now from the rows."""

    @treeObjectInit
    def __init__(self, name: str = '', target_class: str = '', target_ref: str = '', material_ref: str = '',
                 context_ref: str = '', use_conditions_json: str = '{}', role: str = '', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.target_class = target_class
        self.target_ref = target_ref
        self.material_ref = material_ref    #: core material, alias, or MaterialFeedstock name
        self.context_ref = context_ref      #: MaterialUseContext
        self.use_conditions_json = use_conditions_json
        self.role = role                    #: the part's role ('gear', 'shaft', 'seal', 'lubricant' ...)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
