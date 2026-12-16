"""
@module tolerancing.objects.tol.TolDatum

Row class TolDatum of the tolerancing module (arc gdt).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolDatum(treeObject):
    """What it is: ONE DATUM: a letter on a part, the datum feature it is taken from and what it simulates (plane, axis, median
    plane). Feature control frames name datums by these rows."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', letter: str = '', part_ref: str = '', feature_ref: str = '', datum_kind: str = 'plane', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.letter = letter  #: 'A'
        self.part_ref = part_ref
        self.feature_ref = feature_ref
        self.datum_kind = datum_kind  #: DATUM_KINDS
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
