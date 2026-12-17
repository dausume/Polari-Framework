"""
@module tolerancing.objects.tol.TolGeneralTolerance

Row class TolGeneralTolerance of the tolerancing module (arc gdt, gdt-7).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolGeneralTolerance(treeObject):
    """What it is: ONE DECLARATION of the general tolerance that holds for every dimension of a part (a mech part
    family or variant) that carries no individual tolerance - what a drawing says in its title block. Either an ISO
    2768 designation ('m', 'mK', 'mK-E': IS 2102-1 / -2 apply only when a drawing refers to them, so the row IS
    that reference) or a process capability ('process:fdm-print': the part is made by that process and holds what
    the process holds, measured or cited). A declaration, never inferred: no row, no general tolerance."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', scope: str = 'family', scope_ref: str = '', iso2768: str = '', capability_ref: str = '', source_ref: str = '', basis: str = 'declared', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.scope = scope  #: GENERAL_SCOPES: family | variant (a mech MechPartFamily / MechPartVariant name) | machine-project (an openmachines OpenDesignProject name; its own rows carry the +/- and name this row)
        self.scope_ref = scope_ref
        self.iso2768 = iso2768  #: 'm', 'mK', 'mK-E', ... or '' when a capability_ref is given
        self.capability_ref = capability_ref  #: 'process:fdm-print' (TolProcessCapability / ManufacturingLimit)
        self.source_ref = source_ref  #: the drawing, datasheet or design decision that declares it
        self.basis = basis  #: declared (our own design) | cited (a maker's drawing)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
