"""
@module product_safety.objects.safety.MaterialForm

Row class MaterialForm of the product_safety module.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MaterialForm(treeObject):
    """What it is: one material in the form people meet it: block, powder, beads, liquid, gas. The same substance in another
    form is another row, because its risks differ: silica beads and silica powder.
    Related concepts: material_ref is '<chain>:<thing>' of the economic loop or 'waste:<WasteMaterial>'; MaterialRisk rows hold
    its ratings.
    How it is measured or derived: grain sizes in micrometers are targets or estimates unless size_basis names a measurement;
    what the finest grain can do in air follows from _shared.size_class."""

    @treeObjectInit
    def __init__(self, name: str = '', material_ref: str = '', title: str = '', form: str = '', finest_um: float = None,
                 coarsest_um: float = None, size_basis: str = '', dust_when_worn: str = 'unknown', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.material_ref = material_ref
        self.title = title
        self.form = form
        self.finest_um = finest_um
        self.coarsest_um = coarsest_um
        self.size_basis = size_basis
        self.dust_when_worn = dust_when_worn      #: none, low, moderate, high or unknown: fine dust set free by wear or cutting
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
