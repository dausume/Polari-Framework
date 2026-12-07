"""@module mech.objects.library.MechLibraryDefinition

One pinned math definition of a category (downloaded through mech-run-library-definition, which re-validates the whole package first)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLibraryDefinition(treeObject):
    """One pinned math definition of a category (downloaded through mech-run-library-definition, which re-validates the whole package first)."""

    @treeObjectInit
    def __init__(self, name='', category_ref='', position=0, listed='no', listed_under='', label='', status='', coverage='', limits_json='[]', manager=None):
        self.name = name  #: definition id
        self.category_ref = category_ref  #: MechLibraryCategory name
        self.position = position  #: order within the category
        self.listed = listed  #: 'yes' while the last refresh listed it
        self.listed_under = listed_under  #: the category it is listed under (empty once unlisted; pages filter on it)
        self.label = label  #: definition name
        self.status = status  #: math-defined | partial-field | envelope-only | source-qualified
        self.coverage = coverage  #: what geometry it covers
        self.limits_json = limits_json  #: explicit limits
