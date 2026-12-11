"""
@module laminate_mechanics.objects.laminate.LaminateStrengthCase

Row class LaminateStrengthCase (arc lmc): composipy.LaminateStrength as a row.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class LaminateStrengthCase(treeObject):
    """What it is: ONE LOAD CASE ON A LAMINATE for strains, ply stresses and the maximum-stress margin, as
    composipy.LaminateStrength(dproperty, Nxx, Nyy, Nxy, Mxx, Myy, Mxy). Line loads N/mm, moments N mm/mm."""

    @treeObjectInit
    def __init__(self, name: str = '', property_ref: str = '', Nxx: float = 0.0, Nyy: float = 0.0, Nxy: float = 0.0,
                 Mxx: float = 0.0, Myy: float = 0.0, Mxy: float = 0.0, is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                        #: 'lam-case:<kebab>'
        self.property_ref = property_ref        #: LaminateProperty
        self.Nxx = Nxx
        self.Nyy = Nyy
        self.Nxy = Nxy
        self.Mxx = Mxx
        self.Myy = Myy
        self.Mxy = Mxy
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
