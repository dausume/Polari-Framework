"""
@module plant_composites.objects.composite.PlantCompositePly

Row class PlantCompositePly of the plant_composites module (arc bpc).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositePly(treeObject):
    """What it is:
    ONE PLY OF A LAYUP, bottom (order 0) to top: the feedstock, its fibre size, orientation, share of the board
    and any additive. `material_ref` (bpc-3) names the core material whose elastic section the laminate estimate
    reads: a veneer ply its wood species (L-T plane), a random ply an isotropic material; '' = no stiffness held."""

    @treeObjectInit
    def __init__(self, name: str = '', layup_ref: str = '', order: int = 0, feedstock_ref: str = '',
                 role: str = 'self-bonding-matrix', thickness_mm: float = 0.0, orientation_deg: float = 0.0,
                 oriented: bool = False, fibre_length_mm: float = 0.0, particle_max_mm: float = 0.0,
                 additive: str = '', additive_wt_pct: float = 0.0, material_ref: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<layup>/ply-<n>'
        self.layup_ref = layup_ref  #: PlantCompositeLayup
        self.order = order  #: from the bottom face
        self.feedstock_ref = feedstock_ref  #: PlantCompositeFeedstock
        self.role = role  #: FEEDSTOCK_ROLES
        self.thickness_mm = thickness_mm  #: pressed ply thickness
        self.orientation_deg = orientation_deg  #: fibre direction for oriented plies; ignored when random
        self.oriented = oriented
        self.fibre_length_mm = fibre_length_mm  #: typical length (0 = not set)
        self.particle_max_mm = particle_max_mm  #: sieve size
        self.additive = additive  #: '' or the mineral / powder added
        self.additive_wt_pct = additive_wt_pct
        self.material_ref = material_ref  #: MaterialsScienceMaterial for the CLT estimate (bpc-3)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
