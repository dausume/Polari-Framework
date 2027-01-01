"""
@module source_library.objects.document.SourceDocument

Row class SourceDocument of the source_library module.
"""
from objectTreeDecorators import treeObject, treeObjectInit
from source_library.objects.document._shared import KINDS, LEGAL, STORE


class SourceDocument(treeObject):
    """What it is: ONE DOCUMENT other rows are read from: a patent, a paper, a report.
    Related concepts: SourceDocumentUse says what it is used for. BuildingSource (buildings) and MotorBaseSource (motors)
    are older records of the same idea for their own module.
    How it is measured or derived: the file is fetched once; sha256 and size are of that file, so a changed or damaged
    copy is noticed. The file is never in the repository: object_key names it in the file store's bucket, and stored_at
    stays empty until it was put there and its fingerprint checked. An expired patent is a technical reference, not a
    design, and its expiry does not clear later patents."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', kind: str = '', identifier: str = '', url: str = '',
                 filed: str = '', granted: str = '', legal_status: str = '', licence: str = '', store: str = 'link only',
                 sha256: str = '', size_bytes: int = 0, bucket: str = 'source-documents', object_key: str = '',
                 stored_at: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        for value, allowed, what in ((kind, KINDS, 'kind'), (legal_status, LEGAL, 'legal_status'), (store, STORE, 'store')):
            if value and value not in allowed:
                raise ValueError('%s %r not in %s' % (what, value, allowed))
        self.name = name
        self.title = title  #: '' = not read off the document yet
        self.kind = kind
        self.identifier = identifier  #: patent number, doi, journal reference
        self.url = url
        self.filed = filed
        self.granted = granted
        self.legal_status = legal_status
        self.licence = licence
        self.store = store
        self.sha256 = sha256
        self.size_bytes = size_bytes
        self.bucket = bucket
        self.object_key = object_key
        self.stored_at = stored_at  #: ISO date the store's copy was checked against sha256; '' = not in the store
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
