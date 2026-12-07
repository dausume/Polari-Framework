"""@module mech.objects.library.MechLibrarySource

One parts-library source (`categories` = the mechanical category registry + its pinned definition package, `implementations` = the pinned part-implementation library) as last read by mech-run-library-refresh. listed rows of the other library classes are exactly what the source held at that refresh; a failed read lists nothing (fail closed, as the old doors answered 503)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLibrarySource(treeObject):
    """One parts-library source (`categories` = the mechanical category registry + its pinned definition package, `implementations` = the pinned part-implementation library) as last read by mech-run-library-refresh. listed rows of the other library classes are exactly what the source held at that refresh; a failed read lists nothing (fail closed, as the old doors answered 503)."""

    @treeObjectInit
    def __init__(self, name='', configured=False, ok=False, error='', scope_note='', row_count=0, refreshed_at='', manager=None):
        self.name = name  #: categories | implementations
        self.configured = configured  #: an administrator package directory is set
        self.ok = ok  #: the last read validated
        self.error = error  #: why the last read failed (empty when ok)
        self.scope_note = scope_note  #: what the listing does and does not certify
        self.row_count = row_count  #: rows listed by the last refresh
        self.refreshed_at = refreshed_at  #: ISO time of the last refresh
