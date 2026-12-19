"""
@module tolerancing.objects.tol.TolStandardRelation

Row class TolStandardRelation of the tolerancing module (arc gdt).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolStandardRelation(treeObject):
    """What it is: ONE STANDARD AND ITS COUNTERPARTS in another body (DIN 912 -> ISO 4762), as a cited list names them. A
    counterpart is not an identity: `interchange` stays 'unknown' until both texts are read, and no check carries a
    value across a pair."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', standard: str = '', body: str = '', title: str = '', status: str = '', replaced_by: str = '', counterparts_json: str = '[]', relation: str = 'counterpart', interchange: str = 'unknown', source_note: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.standard = standard  #: 'DIN 912'
        self.body = body  #: 'DIN'
        self.title = title
        self.status = status  #: as the list gives it: 'Withdrawn', 'Active'
        self.replaced_by = replaced_by  #: the DIN-numbered replacement, 'DIN EN ISO 4762'
        self.counterparts_json = counterparts_json  #: '["ISO 4762", "ISO 21269"]'
        self.relation = relation  #: 'counterpart' | 'modified' (the list says the text is a modified version)
        self.interchange = interchange  #: 'unknown' | 'identical' | 'differs' - only from reading both texts
        self.source_note = source_note
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
