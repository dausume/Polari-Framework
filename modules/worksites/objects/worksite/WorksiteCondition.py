"""
@module worksites.objects.worksite.WorksiteCondition

Row class WorksiteCondition of the worksites module (arc wks, AI-Notes/plans/WORKSITES_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class WorksiteCondition(treeObject):
    """What it is:
    ONE CONDITION OF A WORKSITE, set by hand or cited: the ambient minimum and maximum (what thermal schematics are
    solved at), humidity, a noise limit, mains supply. `stated` is False until someone sets it: an unstated condition
    is unknown to every check, never a default. One number per row so the page can edit it."""

    @treeObjectInit
    def __init__(self, name: str = '', worksite_ref: str = '', quantity: str = '', value: float = 0.0,
                 unit: str = '', stated: bool = False, signed: bool = False, stated_by: str = '',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<worksite>|<quantity>'
        self.worksite_ref = worksite_ref
        self.quantity = quantity  #: CONDITIONS
        self.value = value
        self.unit = unit
        self.stated = stated  #: set by a person or a source
        self.signed = signed  #: the value may be negative (a temperature)
        self.stated_by = stated_by  #: who set it / the citation
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
