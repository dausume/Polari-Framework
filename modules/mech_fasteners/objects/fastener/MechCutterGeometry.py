"""
@module mech_fasteners.objects.fastener.MechCutterGeometry

Row class MechCutterGeometry of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechCutterGeometry(treeObject):
    """A FLUTED CUTTING TIP: an end mill or a drill as an outline (edges, core, helix, end), enough to draw it, weigh it and know
    what twist and side force its body takes. Not its cutting angles: how well it cuts is not in this row."""

    @treeObjectInit
    def __init__(self, name='', display_name='', d_mm=None, core_mm=None, flutes=None, helix_deg=None,
                 cut_length_mm=None, point_deg=None, land_share=None, face_share=None, uses_json='[]',
                 dim_sources_json='{}', source='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: over the edges
        self.d_mm = d_mm
        #: diameter of the solid core between the gullets
        self.core_mm = core_mm
        #: number of edges
        self.flutes = flutes
        #: 0 = straight
        self.helix_deg = helix_deg
        #: length of the fluted part
        self.cut_length_mm = cut_length_mm
        #: included angle of a drill's point; None = a flat end
        self.point_deg = point_deg
        #: share of the pitch that is land at full diameter
        self.land_share = land_share
        #: share over which the face rises to the edge
        self.face_share = face_share
        self.uses_json = uses_json
        self.dim_sources_json = dim_sources_json
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
