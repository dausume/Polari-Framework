"""
@module tolerancing.objects.tol.TolFeatureControl

Row class TolFeatureControl of the tolerancing module (arc gdt).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolFeatureControl(treeObject):
    """What it is: ONE FEATURE CONTROL FRAME: one geometrical characteristic (IS 8000-1 Table 1) on one feature, its zone in mm
    (width, or a diameter zone), an optional MMC / LMC modifier (IS 8000-2) and the ordered datums it is measured
    from."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', feature_ref: str = '', characteristic: str = '', zone_mm: str = '', zone_shape: str = 'width', material_modifier: str = '', datum_refs_json: str = '[]', size_ref: str = '', source_ref: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.feature_ref = feature_ref
        self.characteristic = characteristic  #: CHARACTERISTICS key
        self.zone_mm = zone_mm  #: number as text; '' = not given
        self.zone_shape = zone_shape  #: ZONE_SHAPES
        self.material_modifier = material_modifier  #: MATERIAL_MODIFIERS
        self.datum_refs_json = datum_refs_json  #: ordered TolDatum names: primary, secondary, tertiary
        self.size_ref = size_ref  #: the TolSizeTolerance of this feature (needed for MMC / LMC)
        self.source_ref = source_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
