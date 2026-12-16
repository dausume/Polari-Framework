"""
@module tolerancing.objects.tol.TolSource

Row class TolSource of the tolerancing module (arc gdt).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolSource(treeObject):
    """What it is: ONE FREE STANDARD a tolerancing rule is cited to: its designation, edition, the paid standard it is identical
    with (named, never read), where it was fetched, the file's sha256 and size. Rows only - the document itself is
    never committed."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', designation: str = '', title: str = '', identical_with: str = '', superseded_by: str = '', url: str = '', sha256: str = '', bytes: int = -1, fetched: str = '', access_note: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.designation = designation  #: 'IS 919-1:1993'
        self.title = title
        self.identical_with = identical_with  #: 'ISO 286-1:1988' - named only
        self.superseded_by = superseded_by  #: a later edition we do not hold
        self.url = url
        self.sha256 = sha256
        self.bytes = bytes
        self.fetched = fetched  #: ISO date
        self.access_note = access_note  #: why it is free to read
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
