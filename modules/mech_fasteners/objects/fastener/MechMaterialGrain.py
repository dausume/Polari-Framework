"""
@module mech_fasteners.objects.fastener.MechMaterialGrain

Row class MechMaterialGrain of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechMaterialGrain(treeObject):
    """A MATERIAL'S STRENGTH BY DIRECTION, whatever makes the direction: strands and layers of a print, fibres of wood or bamboo, or
    nothing (a metal: the same every way). Dustin 2026-12-30: "The approaches used at different angles in respect to loads and
    gravity should be universal across different mechanically anisotropic materials". Everything that lays, turns or shapes a
    screw reads one of these and nothing else about the material."""

    @treeObjectInit
    def __init__(self, name='', display_name='', material_ref='', material_condition='', kind='', shaping='',
                 strengths_json='{}', borrowed_json='[]', long_share=None, long_basis='', notch_along=None,
                 notch_across=None, notch_basis='', source='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the core material
        self.material_ref = material_ref
        self.material_condition = material_condition
        #: none | fibre (one strong direction) | layers (strong in a plane) | strands-in-layers (a print)
        self.kind = kind
        #: how a piece is given its direction: printed | cut | any (it has none)
        self.shaping = shaping
        #: MPa: along (1), across (2), layers (3: the second weak direction, or across the layers), shear_in (1-2),
        #: shear_between (1-3), shear_cross (2-3, may be missing). Empty for a print of PLA: worked out from MechPrintedPlastic
        self.strengths_json = strengths_json
        #: which of them were not measured on it, with where they come from
        self.borrowed_json = borrowed_json
        #: what part of a short strength is carried for ten years; None = not known
        self.long_share = long_share
        self.long_basis = long_basis
        #: what a thread's root costs a screw whose axis runs along direction 1
        self.notch_along = notch_along
        #: and across
        self.notch_across = notch_across
        self.notch_basis = notch_basis
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
