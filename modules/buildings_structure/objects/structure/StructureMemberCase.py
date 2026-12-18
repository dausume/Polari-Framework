"""
@module buildings_structure.objects.structure.StructureMemberCase

Row class StructureMemberCase of the buildings_structure module (arc bld, slice bld-6).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StructureMemberCase(treeObject):
    """What it is: ONE BENDING MEMBER OF A BUILDING TO RUN THROUGH THE STRUCTURE ENGINE: a product (its cross-section), a
    material (its stiffness, as a value or a range), a span and a uniform load, simply supported.
    Related concepts: BuildingProduct (`product_ref`) and its BuildingStandardSize rows for the section; a core
    MaterialsScienceMaterial (`material_ref`) read through materialsScience.material_view; BuildingOrderLine
    (`order_line_ref`) when the case comes from a buy list; StructureProof for what the engine must pass first.
    How it is measured or derived: nothing is stored but the question. `span_basis` and `load_basis` say how much the
    answer means: a span taken from a bought length is only an upper bound, and a 'unit' load (1 N/mm) gives stiffness
    and stress per unit of load, not a check. When the material is a range the case is run at both ends of it, in each
    moisture state the material and the product both have. A verdict needs a stated span, a stated load and design
    values for a grade; without them it is 'unknown' and says which is missing."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 building_ref: str = '',
                 order_line_ref: str = '',
                 product_ref: str = '',
                 material_ref: str = '',
                 orientation: str = 'edge',
                 span_mm: float = 0.0,
                 span_basis: str = '',
                 span_quote: str = '',
                 load_N_per_mm: float = 0.0,
                 load_basis: str = '',
                 load_quote: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.building_ref = building_ref
        self.order_line_ref = order_line_ref
        self.product_ref = product_ref
        self.material_ref = material_ref
        self.orientation = orientation  #: ORIENTATIONS
        self.span_mm = span_mm
        self.span_basis = span_basis  #: SPAN_BASES
        self.span_quote = span_quote
        self.load_N_per_mm = load_N_per_mm
        self.load_basis = load_basis  #: LOAD_BASES
        self.load_quote = load_quote
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
