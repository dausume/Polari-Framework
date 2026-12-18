"""
@module buildings.objects.building.BuildingStandardSize

Row class BuildingStandardSize of the buildings module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BuildingStandardSize(treeObject):
    """What it is: ONE LINE OF A SIZE TABLE of a product standard: a nominal size and the size the piece must at least
    have. A nominal "2" is a name, not 2 inches.
    Related concepts: BuildingSource; BuildingProduct names one of these for its thickness and one for its width.
    How it is measured or derived: read from the standard's table by a tool, with the printed line kept in `quote`. The
    standard's units of record are kept as printed (`*_in`) beside its own metric figures (`*_mm`); neither is converted
    here. `is_minimum` True means the standard sets a least size and no greatest size."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 source_ref: str = '',
                 table: str = '',
                 item: str = '',
                 dimension: str = '',
                 nominal_in: str = '',
                 dry_mm: float = 0.0,
                 dry_in: str = '',
                 green_mm: float = 0.0,
                 green_in: str = '',
                 is_minimum: bool = True,
                 quote: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.source_ref = source_ref
        self.table = table
        self.item = item  #: the standard's own item: 'boards' | 'dimension'
        self.dimension = dimension  #: 'thickness' | 'width'
        self.nominal_in = nominal_in  #: as printed, a name: '2', '1-1/2', '3/8'
        self.dry_mm = dry_mm  #: minimum dressed, dry
        self.dry_in = dry_in
        self.green_mm = green_mm  #: minimum dressed, green
        self.green_in = green_in
        self.is_minimum = is_minimum
        self.quote = quote
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
