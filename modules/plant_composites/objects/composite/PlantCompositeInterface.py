"""
@module plant_composites.objects.composite.PlantCompositeInterface

Row class PlantCompositeInterface of the plant_composites module (arc bpc-5): the bond line between two plies as a
cohesive zone (Camanho & Davila, NASA/TM-2002-211737, public domain: bilinear traction-separation law, quadratic
onset, Benzeggagh-Kenane propagation).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositeInterface(treeObject):
    """What it is:
    ONE BOND LINE OF A LAYUP - the interface on top of ply `below_order` - and its cohesive-zone properties: normal and
    shear strength (N, S), mode I / II toughness (G_Ic, G_IIc), the B-K exponent eta and the penalty stiffness K.
    0 = not held (never a default). The strengths may instead come from the layup's measured results
    (strength_source 'results': N from IB, EN 319; S from face-bond, EN 314-2)."""

    @treeObjectInit
    def __init__(self, name: str = '', layup_ref: str = '', below_order: int = 0, strength_source: str = 'row',
                 normal_strength_MPa: float = 0.0, shear_strength_MPa: float = 0.0, g_ic_N_per_mm: float = 0.0,
                 g_iic_N_per_mm: float = 0.0, bk_eta: float = 0.0, penalty_K_N_per_mm3: float = 0.0,
                 basis_json: str = '{}', is_prior: bool = False, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: 'iface:<layup>:<below_order>'
        self.layup_ref = layup_ref  #: PlantCompositeLayup
        self.below_order = below_order  #: the interface lies on top of the ply with this order
        self.strength_source = strength_source  #: 'row' (the fields) or 'results' (IB -> N, face-bond -> S)
        self.normal_strength_MPa = normal_strength_MPa  #: N, interlaminar tensile strength
        self.shear_strength_MPa = shear_strength_MPa  #: S (= T, as the TM assumes)
        self.g_ic_N_per_mm = g_ic_N_per_mm  #: mode I fracture toughness (N/mm = kJ/m2)
        self.g_iic_N_per_mm = g_iic_N_per_mm  #: mode II fracture toughness
        self.bk_eta = bk_eta  #: Benzeggagh-Kenane exponent (from mixed-mode tests)
        self.penalty_K_N_per_mm3 = penalty_K_N_per_mm3  #: penalty stiffness (stated; the TM cites D33 = E3 / t)
        self.basis_json = basis_json  #: where each value came from
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
