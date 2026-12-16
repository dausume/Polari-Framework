"""
@module tolerancing.objects.tol.TolStack

Row class TolStack of the tolerancing module (arc gdt).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolStack(treeObject):
    """What it is: ONE TOLERANCE STACK (a dimension chain) from a datum to a feature: ordered links, each a signed nominal with its
    +/- (or a TolSizeTolerance), and the requirement on the closing dimension. Worst case and RSS are derived."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', from_datum_ref: str = '', links_json: str = '[]', requirement_min_mm: str = '', requirement_max_mm: str = '', method: str = 'worst-case', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.from_datum_ref = from_datum_ref  #: TolDatum
        self.links_json = links_json  #: [{'ref','sign',('nominal_mm','plus_mm','minus_mm')|('size_ref')}]
        self.requirement_min_mm = requirement_min_mm
        self.requirement_max_mm = requirement_max_mm
        self.method = method  #: STACK_METHODS
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
