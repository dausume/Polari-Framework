"""
@module mech_fasteners.objects.fastener.MechToolBit

Row class MechToolBit of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechToolBit(treeObject):
    """A BIT: a tip (a screw's drive, or a fluted cutter), an optional round neck, and a shank of any size, in one material and one
    condition of it. It can be drawn, weighed, and answers what it takes (torque, side force) and which holders grip it
    securely. Dustin 2026-12-30: "we want to be able to make the bit size being held by the device larger at will, although we
    might default to the screwdriver size"."""

    @treeObjectInit
    def __init__(self, name='', display_name='', drive_ref='', cutter_ref='', tip_gap_mm=None, tip_length_mm=None,
                 neck_d_mm=None, neck_length_mm=None, shank_ref='', shank_size_mm=None, shank_length_mm=None,
                 material_ref='', material_condition='', dim_sources_json='{}', basis='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the MechDriveGeometry its tip has; empty when it cuts
        self.drive_ref = drive_ref
        #: the MechCutterGeometry its tip is; empty when it drives screws
        self.cutter_ref = cutter_ref
        #: how much smaller than the recess a driving tip is, all round, mm; None = the generator's setting
        self.tip_gap_mm = tip_gap_mm
        #: mm from the shoulder to the end
        self.tip_length_mm = tip_length_mm
        #: a round neck between tip and shank; None = none
        self.neck_d_mm = neck_d_mm
        self.neck_length_mm = neck_length_mm
        #: a MechBitShank: its shape and what a holder grips
        self.shank_ref = shank_ref
        #: the held size, at will; None = the shank row's own. Its groove, flat or keyway grow with it
        self.shank_size_mm = shank_size_mm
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
