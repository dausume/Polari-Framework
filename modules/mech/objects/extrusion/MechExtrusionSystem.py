"""@module mech.objects.extrusion.MechExtrusionSystem

One extrusion series: pitch and slot interface (cited) plus Polari's wall, tie and core design."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionSystem(treeObject):
    """One extrusion series: pitch and slot interface (cited) plus Polari's wall, tie and core design."""

    @treeObjectInit
    def __init__(self, name='', label='', pitch_mm=0.0, slot_opening_mm=0.0, slot_lip_mm=0.0, slot_depth_mm=0.0, slot_undercut_mm=0.0, bore_mm=0.0, end_tap='', wall_mm=0.0, tie_mm=0.0, core_radius_mm=0.0, corner_radius_mm=0.0, source='', slot_lip_underside_deg=0.0, manager=None):
        self.name = name  #: system id, e.g. p30-s8
        self.label = label  #: title
        self.pitch_mm = pitch_mm  #: cell pitch
        self.slot_opening_mm = slot_opening_mm  #: slot opening at the face
        self.slot_lip_mm = slot_lip_mm  #: face to underside of the lip
        self.slot_depth_mm = slot_depth_mm  #: face to slot floor
        self.slot_undercut_mm = slot_undercut_mm  #: inner T width
        self.bore_mm = bore_mm  #: core bore (end-tap drill)
        self.end_tap = end_tap  #: thread the core bore takes
        self.wall_mm = wall_mm  #: minimum wall around cavities
        self.tie_mm = tie_mm  #: tie / web thickness
        self.core_radius_mm = core_radius_mm  #: core tube outer radius
        self.corner_radius_mm = corner_radius_mm  #: outer corner radius
        self.source = source  #: where each value comes from
        self.slot_lip_underside_deg = slot_lip_underside_deg  #: lip underside angle from the face plane, deg (0 = flat, as every system before 2026-11-28; 45 = flat-printable slot, extrusion_lattice FLAT-PRINTABLE SLOT)
