"""
@module mech_fasteners.objects.fastener.MechBitShank

Row class MechBitShank of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBitShank(treeObject):
    """THE PART OF A BIT A HOLDER GRIPS, at one standard size: its shape, and the groove, flat or keyway cut in it. What each
    standard size is used for stands with it."""

    @treeObjectInit
    def __init__(self, name='', display_name='', shape='', size_mm=None, usual_length_mm=None, chamfer_mm=None, groove_json='{}',
                 flat_json='{}', keyway_json='{}', uses_json='[]', is_default=False, dim_sources_json='{}',
                 not_stated_json='[]', source='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: hex | round | square
        self.shape = shape
        #: across the flats, or the diameter
        self.size_mm = size_mm
        #: length where a bit states none; empty = by the generator's rule
        self.usual_length_mm = usual_length_mm
        self.chamfer_mm = chamfer_mm
        #: a groove a ring or ball snaps into: {d_mm (its floor), length_mm (its floor's width), from_end_mm (its middle)}
        self.groove_json = groove_json
        #: a flat for a set screw: {depth_mm, length_mm, from_end_mm}
        self.flat_json = flat_json
        #: for a parallel key: {width_mm, depth_mm, length_mm, from_end_mm, key_height_mm}
        self.keyway_json = keyway_json
        #: what this size is used for, in words, most common first
        self.uses_json = uses_json
        #: the shank taken when none is named
        self.is_default = is_default
        #: {dimension: where it was read}
        self.dim_sources_json = dim_sources_json
        self.not_stated_json = not_stated_json
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
