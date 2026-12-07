"""@module mech.objects.library.MechImplementationGroup

One named implementation group (a part's source CAD, recipe and derived CAD with their comparisons), evaluated against the pinned library. body_json is the evaluated group exactly as the old GET /api/mech/implementations listed it."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechImplementationGroup(treeObject):
    """One named implementation group (a part's source CAD, recipe and derived CAD with their comparisons), evaluated against the pinned library. body_json is the evaluated group exactly as the old GET /api/mech/implementations listed it."""

    @treeObjectInit
    def __init__(self, name='', position=0, listed='no', label='', family_ref='', variant_ref='', component_ref='', catalog_scope='', implementation_count=0, reproduction_status='', body_json='{}', manager=None):
        self.name = name  #: group id
        self.position = position  #: order in the library
        self.listed = listed  #: 'yes' while the last refresh listed it
        self.label = label  #: group name
        self.family_ref = family_ref  #: MechPartFamily
        self.variant_ref = variant_ref  #: MechPartVariant
        self.component_ref = component_ref  #: PartComponentDefinition
        self.catalog_scope = catalog_scope  #: reference-fixture | catalog-part
        self.implementation_count = implementation_count  #: implementations in the group
        self.reproduction_status = reproduction_status  #: weakest reproduction status (or none)
        self.body_json = body_json  #: the evaluated group
