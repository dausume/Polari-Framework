"""
@module mech_fasteners.objects.fastener.MechDriverBit

Row class MechDriverBit of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDriverBit(treeObject):
    """A SCREWDRIVER BIT: a tip (a MechDriveGeometry made smaller by a gap), an optional round neck and a hexagon shank with its
    detent groove, in one material and one condition of it. It can be rendered, weighed, checked for the twist it carries,
    and matched to a screw."""

    @treeObjectInit
    def __init__(self, name='', display_name='', drive_ref='', tip_gap_mm=None, tip_length_mm=None, neck_d_mm=None,
                 neck_length_mm=None, shank_ref='', shank_length_mm=None, material_ref='', material_condition='',
                 dim_sources_json='{}', basis='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the MechDriveGeometry its tip has
        self.drive_ref = drive_ref
        #: how much smaller than the recess the tip is, all round, mm; None = the generator's setting
        self.tip_gap_mm = tip_gap_mm
        #: mm from the shoulder to the end
        self.tip_length_mm = tip_length_mm
        #: a round neck between tip and shank; None = none
        self.neck_d_mm = neck_d_mm
        self.neck_length_mm = neck_length_mm
        #: a MechBitShank
        self.shank_ref = shank_ref
        #: mm
        self.shank_length_mm = shank_length_mm
        self.material_ref = material_ref
        #: the condition the part is in: what makes it hard
        self.material_condition = material_condition
        #: {dimension: where it comes from}
        self.dim_sources_json = dim_sources_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
