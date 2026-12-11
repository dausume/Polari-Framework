"""
@module laminate_mechanics.objects.laminate.LaminateOrthotropicMaterial

Row class LaminateOrthotropicMaterial (arc lmc): composipy.OrthotropicMaterial as a row.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class LaminateOrthotropicMaterial(treeObject):
    """What it is: ONE ORTHOTROPIC PLY MATERIAL at one ply thickness, as composipy.OrthotropicMaterial(e1, e2, v12, g12,
    thickness, t1, c1, t2, c2, s). Moduli and allowables in MPa, thickness in mm. An allowable of 0 = not held (the
    strength check then says unknown, it never reads 0 as a strength). `source_material_ref` + `source_plane` say
    where the constants came from (a core material and its plane, e.g. a wood species in 'L-T'); `basis_json` keeps
    each constant's basis."""

    @treeObjectInit
    def __init__(self, name: str = '', e1: float = 0.0, e2: float = 0.0, v12: float = 0.0, g12: float = 0.0,
                 thickness: float = 0.0, t1: float = 0.0, c1: float = 0.0, t2: float = 0.0, c2: float = 0.0,
                 s: float = 0.0, source_material_ref: str = '', source_plane: str = '', basis_json: str = '{}',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                        #: 'lam-mat:<kebab>'
        self.e1 = e1                            #: MPa, along direction 1
        self.e2 = e2                            #: MPa
        self.v12 = v12
        self.g12 = g12                          #: MPa
        self.thickness = thickness              #: mm, one ply
        self.t1 = t1                            #: tension allowable along 1, MPa (0 = not held)
        self.c1 = c1                            #: compression allowable along 1, MPa (0 = not held)
        self.t2 = t2
        self.c2 = c2
        self.s = s                              #: in-plane shear allowable, MPa (0 = not held)
        self.source_material_ref = source_material_ref
        self.source_plane = source_plane        #: '1-2', 'L-T', ...
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
