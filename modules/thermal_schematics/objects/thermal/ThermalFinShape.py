"""
@module thermal_schematics.objects.thermal.ThermalFinShape

Row class ThermalFinShape of the thermal_schematics module (arc tsc-fin, 2026-12-27).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalFinShape(treeObject):
    """What it is:
    ONE SHAPE OF COOLING FIN the general fin law knows (materialsScience.engines.fin_array): straight plate fins on a
    flat base, pin fins, annular fins round a cylinder, longitudinal fins along a cylinder. law says its efficiency in
    words; dims_doc_json names the dimensions a ThermalFinArray of this shape must state; base_kinds the bases it can
    stand on (flat | cylinder)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', shape_key: str = '', law: str = '',
                 dims_doc_json: str = '{}', base_kinds: str = '', basis_note: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thermal-fin-shape:<key>'
        self.display_name = display_name
        self.shape_key = shape_key  #: fin_array.SHAPES
        self.law = law
        self.dims_doc_json = dims_doc_json  #: dimension -> meaning
        self.base_kinds = base_kinds  #: comma list: flat, cylinder
        self.basis_note = basis_note
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
