"""
@module buildings_greenhouses.objects.greenhouse.GreenhouseModel

Row class GreenhouseModel of the buildings_greenhouses module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class GreenhouseModel(treeObject):
    """What it is: WHAT ONE GREENHOUSE IS, beyond what any building is: a height, the spacing of its frame, what it is
    glazed with, what it is for.
    Related concepts: buildings Building (building_ref); GreenhouseModule rows name the same building.
    How it is measured or derived: each number stands beside the quote it comes from, kept as printed and in mm
    (1 ft = 304.8 mm exactly). A height may be a range. A fact no page states is empty, with stated False."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 building_ref: str = '',
                 height_kind: str = '',
                 height_printed: str = '',
                 height_low_mm: float = 0.0,
                 height_high_mm: float = 0.0,
                 height_stated: bool = False,
                 height_quote: str = '',
                 frame_spacing_printed: str = '',
                 frame_spacing_mm: float = 0.0,
                 frame_spacing_stated: bool = False,
                 frame_spacing_quote: str = '',
                 glazing_stated: bool = False,
                 glazing_quote: str = '',
                 purpose_quote: str = '',
                 licence_quote: str = '',
                 source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.building_ref = building_ref  #: buildings Building
        self.height_kind = height_kind  #: HEIGHT_KINDS: what the height measures
        self.height_printed = height_printed  #: as printed, with its unit
        self.height_low_mm = height_low_mm
        self.height_high_mm = height_high_mm  #: equals height_low_mm when one height is stated
        self.height_stated = height_stated
        self.height_quote = height_quote
        self.frame_spacing_printed = frame_spacing_printed  #: centre to centre, as printed
        self.frame_spacing_mm = frame_spacing_mm
        self.frame_spacing_stated = frame_spacing_stated
        self.frame_spacing_quote = frame_spacing_quote
        self.glazing_stated = glazing_stated
        self.glazing_quote = glazing_quote  #: what the pages and sheets say it is glazed with, in their words
        self.purpose_quote = purpose_quote  #: what it is for, as stated
        self.licence_quote = licence_quote
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
