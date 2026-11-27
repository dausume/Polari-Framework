"""@module mech.objects.library.MechLibrarySourcePart

One included source part (by source PD) of a category in the pinned inventory, with its best definition status. Source references are provenance only, never served as whole multi-part scenes."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLibrarySourcePart(treeObject):
    """One included source part (by source PD) of a category in the pinned inventory, with its best definition status. Source references are provenance only, never served as whole multi-part scenes."""

    @treeObjectInit
    def __init__(self, name='', category_ref='', position=0, listed='no', listed_under='', label='', source_pd=0, occurrence_count=0, status='', definition_ref='', definition_refs_json='[]', source_refs_json='[]', limits_json='[]', manager=None):
        self.name = name  #: pd-<source PD>
        self.category_ref = category_ref  #: MechLibraryCategory name
        self.position = position  #: order within the category
        self.listed = listed  #: 'yes' while the last refresh listed it
        self.listed_under = listed_under  #: the category it is listed under (empty once unlisted; pages filter on it)
        self.label = label  #: part name in the source
        self.source_pd = source_pd  #: source PD
        self.occurrence_count = occurrence_count  #: times it occurs in the source
        self.status = status  #: needs-definition ... source-qualified
        self.definition_ref = definition_ref  #: the best-ranked definition bound to it
        self.definition_refs_json = definition_refs_json  #: every definition bound to it
        self.source_refs_json = source_refs_json  #: pinned source references (format, path, sha256, ...)
        self.limits_json = limits_json  #: pending gaps
