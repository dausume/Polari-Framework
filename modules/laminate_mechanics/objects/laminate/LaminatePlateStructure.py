"""
@module laminate_mechanics.objects.laminate.LaminatePlateStructure

Row class LaminatePlateStructure (arc lmc): composipy.PlateStructure as a row.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class LaminatePlateStructure(treeObject):
    """What it is: A RECTANGULAR PLATE of one laminate under in-plane line loads, for linear buckling, as
    composipy.PlateStructure(dproperty, a, b, constraints, Nxx, Nyy, Nxy, m, n). a along x, b along y (mm);
    `constraints_json` 'PINNED' / 'CLAMPED' or {x0|xa|y0|yb: [TX, TY, TZ, RX, RY, RZ held]}; loads in N/mm (compression
    negative, composipy's sign); m, n the shape-function counts (accuracy: more is finer)."""

    @treeObjectInit
    def __init__(self, name: str = '', property_ref: str = '', a: float = 0.0, b: float = 0.0,
                 constraints_json: str = '"PINNED"', Nxx: float = 0.0, Nyy: float = 0.0, Nxy: float = 0.0, m: int = 10,
                 n: int = 10, is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                        #: 'lam-plate:<kebab>'
        self.property_ref = property_ref        #: LaminateProperty
        self.a = a                              #: mm, along x
        self.b = b                              #: mm, along y
        self.constraints_json = constraints_json
        self.Nxx = Nxx                          #: N/mm
        self.Nyy = Nyy
        self.Nxy = Nxy
        self.m = m
        self.n = n
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
