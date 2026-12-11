"""
@module laminate_mechanics.objects.laminate.LaminateIsotropicMaterial

Row class LaminateIsotropicMaterial (arc lmc): composipy.IsotropicMaterial as a row.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class LaminateIsotropicMaterial(treeObject):
    """What it is: ONE ISOTROPIC PLY MATERIAL at one ply thickness, as composipy.IsotropicMaterial(e, v, g, thickness, t,
    c, s). MPa and mm; g = 0 means E / 2(1 + v) (stated in the result); an allowable of 0 = not held."""

    @treeObjectInit
    def __init__(self, name: str = '', e: float = 0.0, v: float = 0.0, g: float = 0.0, thickness: float = 0.0,
                 t: float = 0.0, c: float = 0.0, s: float = 0.0, source_material_ref: str = '', basis_json: str = '{}',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                        #: 'lam-mat:<kebab>'
        self.e = e                              #: MPa
        self.v = v
        self.g = g                              #: MPa (0 = from E and v)
        self.thickness = thickness              #: mm
        self.t = t                              #: tension allowable, MPa (0 = not held)
        self.c = c
        self.s = s
        self.source_material_ref = source_material_ref
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
