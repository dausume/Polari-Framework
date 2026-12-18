"""
@module buildings.objects.building.BuildingProduct

Row class BuildingProduct of the buildings module (arc bld).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BuildingProduct(treeObject):
    """What it is: ONE THING A BUILDING IS MADE OF, AS IT IS SOLD: a 2x6, a red oak board, a moulding. It is not a
    material: it has a size and is made of one.
    Related concepts: `material_ref` names a core MaterialsScienceMaterial, where every material value lives (D-bld-3);
    BuildingStandardSize for sizes a standard sets; BuildingOrderLine.product_ref; tolerancing's TolSizeTolerance rows
    named '<product>:thickness' and '<product>:width' carry the limits (D-bld-4).
    How it is measured or derived: `size_basis` says where the actual size comes from: 'standard-minimum' (the standard's
    least size; the piece may be larger), 'printed-actual' (the seller prints an actual size; no tolerance is stated) or
    'not-stated'. A size that is not known is 0 with its `*_stated` flag False, never a guess from the nominal name.
    `material_stated` False means the source does not name the species or material and `material_ref` is the widest
    honest class."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 product_kind: str = '',
                 material_ref: str = '',
                 material_stated: bool = False,
                 nominal_label: str = '',
                 thickness_size_ref: str = '',
                 width_size_ref: str = '',
                 size_basis: str = 'not-stated',
                 actual_thickness_mm: float = 0.0,
                 actual_width_mm: float = 0.0,
                 actual_size_stated: bool = False,
                 length_mm: float = 0.0,
                 length_stated: bool = False,
                 moisture_state: str = '',
                 source_ref: str = '',
                 quote: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.product_kind = product_kind  #: PRODUCT_KINDS
        self.material_ref = material_ref
        self.material_stated = material_stated
        self.nominal_label = nominal_label  #: as sold: '2x6', '1/2 x 4'
        self.thickness_size_ref = thickness_size_ref
        self.width_size_ref = width_size_ref
        self.size_basis = size_basis  #: SIZE_BASES
        self.actual_thickness_mm = actual_thickness_mm
        self.actual_width_mm = actual_width_mm
        self.actual_size_stated = actual_size_stated
        self.length_mm = length_mm
        self.length_stated = length_stated
        self.moisture_state = moisture_state  #: 'dry' | 'green' | '' = not stated
        self.source_ref = source_ref
        self.quote = quote
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
