"""
@module composition.objects.joining.JoinSource

Row class JoinSource of the composition module (arc join).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JoinSource(treeObject):
    """What it is: ONE DOCUMENT a joining rule is cited to: designation, edition, what paid standard it is identical with
    (named, never read), where it was fetched, its sha256. The document itself is never committed."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 designation: str = '',
                 title: str = '',
                 identical_with: str = '',
                 publisher: str = '',
                 scope_note: str = '',
                 url: str = '',
                 sha256: str = '',
                 fetched: str = '',
                 access_note: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.designation = designation
        self.title = title
        self.identical_with = identical_with
        self.publisher = publisher
        self.scope_note = scope_note  #: what the document is for, e.g. 'aerospace hardware'
        self.url = url
        self.sha256 = sha256
        self.fetched = fetched  #: ISO date
        self.access_note = access_note  #: why it is free to read
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
