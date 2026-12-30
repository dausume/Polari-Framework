"""
@module mech_fasteners.objects.fastener.MechBitShank

Row class MechBitShank of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBitShank(treeObject):
    """THE END OF A BIT THE HEAD HOLDS: a hexagon with a groove a ball or ring snaps into. The same row is what a tool head's
    socket has to take."""

    @treeObjectInit
    def __init__(self, name='', display_name='', across_flats_mm=None, groove_d_mm=None, groove_width_mm=None,
                 groove_from_end_mm=None, chamfer_mm=None, dim_sources_json='{}', not_stated_json='[]',
                 source='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.across_flats_mm = across_flats_mm
        #: diameter of the groove's floor; None = not stated (a render then has no groove and says so)
        self.groove_d_mm = groove_d_mm
        #: width of its floor
        self.groove_width_mm = groove_width_mm
        #: middle of the groove from the shank's end
        self.groove_from_end_mm = groove_from_end_mm
        self.chamfer_mm = chamfer_mm
        self.dim_sources_json = dim_sources_json
        self.not_stated_json = not_stated_json
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
