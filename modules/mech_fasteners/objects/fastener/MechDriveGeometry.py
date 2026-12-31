"""
@module mech_fasteners.objects.fastener.MechDriveGeometry

Row class MechDriveGeometry of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDriveGeometry(treeObject):
    """THE SHAPE A SCREW IS TURNED BY, at one size: a hexagon, a six-lobe star, a Phillips cross. One row serves both sides: the recess
    in a screw and the tip of the bit that fits it (the bit is the same section made smaller by a gap its own row
    states). Dustin 2026-12-30: "Screw and Bit rows should be able to be linked to materials and their defined geometries
    or parameters that can be passed to a bit or screw generator that will render a geometry on request".
    """

    @treeObjectInit
    def __init__(self, name='', display_name='', kind='', size_label='', dims_json='{}', driver_dims_json='{}', dim_sources_json='{}',
                 not_stated_json='[]', source='', is_prior=False, provenance_id='', notes='', manager=None):
        #: `<kind>-<size>`: 'mdg-hex-3', 'mdg-six-lobe-20', 'mdg-phillips-2'.
        self.name = name
        self.display_name = display_name
        #: one of mech_fasteners.custom.fasteners.DRIVE_KINDS: hex | six-lobe | phillips
        self.kind = kind
        #: the size as it is written on a tool: '3', 'T20', 'PH2'
        self.size_label = size_label
        #: the recess, mm and degrees. hex: across_flats_mm (the key's size: a socket's own width is in its screw's row).
        #: six-lobe: across_points_mm, across_valleys_mm, lobe_radius_mm. phillips: g_mm, b_mm, flute_width_mm,
        #: base_flute_deg, side_flute_deg, milling_deg, wing_deg, point_deg. Any: end_cone_deg, depth_mm
        self.dims_json = dims_json
        #: {dimension: where it was read, or the rule it was worked out by}; every dimension has one
        self.dim_sources_json = dim_sources_json
        #: the driver's own section, same keys, when a source states it (phillips); empty = the recess made smaller by a gap
        self.driver_dims_json = driver_dims_json
        #: dimensions no open source gives; a generator that needs one refuses and names it
        self.not_stated_json = not_stated_json
        #: the source with its licence
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
