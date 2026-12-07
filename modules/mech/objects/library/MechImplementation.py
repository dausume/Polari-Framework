"""@module mech.objects.library.MechImplementation

One implementation (source CAD, recipe or derived CAD) inside an implementation group; an asset-backed one downloads through mech-run-library-asset, which re-checks its pinned hash."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechImplementation(treeObject):
    """One implementation (source CAD, recipe or derived CAD) inside an implementation group; an asset-backed one downloads through mech-run-library-asset, which re-checks its pinned hash."""

    @treeObjectInit
    def __init__(self, name='', group_ref='', position=0, listed='no', listed_under='', implementation_id='', label='', kind='', units='', coverage='', revision='', asset_format='', asset_sha256='', manager=None):
        self.name = name  #: <group>:<implementation>
        self.group_ref = group_ref  #: MechImplementationGroup name
        self.position = position  #: order within the group
        self.listed = listed  #: 'yes' while the last refresh listed it
        self.listed_under = listed_under  #: the group it is listed under (empty once unlisted; pages filter on it)
        self.implementation_id = implementation_id  #: id within the group
        self.label = label  #: label
        self.kind = kind  #: source-cad | recipe | derived-cad
        self.units = units  #: mm | cm | m
        self.coverage = coverage  #: whole-part | envelope | partial
        self.revision = revision  #: content revision (sha256)
        self.asset_format = asset_format  #: FreeCAD | STEP (empty for a recipe)
        self.asset_sha256 = asset_sha256  #: pinned asset hash
