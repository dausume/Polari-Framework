"""
@module tolerancing.objects.tol.TolStandardTable

Row class TolStandardTable of the tolerancing module (arc gdt-19: the standards' tables as rows).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolStandardTable(treeObject):
    """What it is: ONE TABLE OR RULE READ FROM A STANDARD (ISO 4762 Table 1's thread lengths, the grade A washer
    thickness bands), as a row with its entries under it (TolStandardTableEntry.table_ref). The arithmetic stays in
    code; every number it uses is an entry of a table like this one, cited to the place it was read."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = 'per-key', subject: str = '',
                 standard: str = '', cite: str = '', source_ref: str = '', columns_json: str = '{}',
                 status: str = 'read', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: 'toltab:iso4762:thread-length'
        self.display_name = display_name
        #: 'per-key' (one entry per size or name) | 'banded' (entries cover lower < x <= upper) | 'family-rule'
        #: (one entry per part family: which rule it takes)
        self.kind = kind
        self.subject = subject  #: the part family or standard the table is about ('iso4762'), '' = general
        self.standard = standard  #: the document, as titled
        self.cite = cite  #: document and the place in it: table, clause, footnote, page
        self.source_ref = source_ref  #: TolSource name
        self.columns_json = columns_json  #: {column: meaning and unit} of the entries' values
        self.status = status  #: 'read' from the cited text | 'estimate' (a stand-in: its entries say for what)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
