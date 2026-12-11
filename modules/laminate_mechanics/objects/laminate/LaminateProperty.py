"""
@module laminate_mechanics.objects.laminate.LaminateProperty

Row class LaminateProperty (arc lmc): composipy.LaminateProperty as a row.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class LaminateProperty(treeObject):
    """What it is: A LAMINATE, as composipy.LaminateProperty(stacking, plies): `stacking_json` the ply angles in degrees,
    bottom ply first; `plies_json` the material row names (LaminateOrthotropicMaterial / LaminateIsotropicMaterial),
    one per angle. `source_layup_ref` names the formulation it was made from (e.g. a PlantCompositeLayup), if any."""

    @treeObjectInit
    def __init__(self, name: str = '', stacking_json: str = '[]', plies_json: str = '[]', source_layup_ref: str = '',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                        #: 'lam:<kebab>'
        self.stacking_json = stacking_json      #: [deg, ...] bottom first
        self.plies_json = plies_json            #: [material row name, ...] same length
        self.source_layup_ref = source_layup_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
