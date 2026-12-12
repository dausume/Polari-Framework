"""
@module worksites.objects.worksite.WorksiteMachine

Row class WorksiteMachine of the worksites module (arc wks, AI-Notes/plans/WORKSITES_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class WorksiteMachine(treeObject):
    """What it is:
    ONE MACHINE (OR TOOL) AT A WORKSITE: which capability or machine row it is (machine_ref, by name), its class (the
    kind of machine a certification or policy names: normal-fdm, uv-resin, laser-cutter ...), how many, and its
    readiness (mech access READINESS: operational, in-parts, down ...)."""

    @treeObjectInit
    def __init__(self, name: str = '', worksite_ref: str = '', machine_ref: str = '', machine_class: str = '',
                 count: int = 1, readiness: str = 'unconfirmed', source: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<worksite>|<machine>'
        self.worksite_ref = worksite_ref
        self.machine_ref = machine_ref  #: ManufacturingCapability (or any machine row) name
        self.machine_class = machine_class  #: MACHINE_CLASSES
        self.count = count
        self.readiness = readiness  #: mech READINESS key
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
