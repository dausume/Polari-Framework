"""
@module buildings.objects.building.BuildingSource

Row class BuildingSource of the buildings module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BuildingSource(treeObject):
    """What it is: ONE DOCUMENT building rows are read from: a handbook, a product standard, a building code.
    Related concepts: BuildingStandardSize.source_ref, BuildingProduct.source_ref, and the `source` text of the core
    material values that buildings contributes.
    How it is measured or derived: the file is fetched once and kept outside the framework; its SHA-1 is stored here so a
    changed file is noticed. `what_read` and `not_read` say how much of it stands behind the rows."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 source_kind: str = '',
                 publisher: str = '',
                 edition: str = '',
                 url: str = '',
                 file_sha1: str = '',
                 licence_note: str = '',
                 what_read: str = '',
                 not_read: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.source_kind = source_kind  #: SOURCE_KINDS
        self.publisher = publisher
        self.edition = edition
        self.url = url
        self.file_sha1 = file_sha1
        self.licence_note = licence_note
        self.what_read = what_read
        self.not_read = not_read
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
