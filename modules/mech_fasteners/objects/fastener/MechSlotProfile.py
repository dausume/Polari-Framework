"""
@module mech_fasteners.objects.fastener.MechSlotProfile

Row class MechSlotProfile of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechSlotProfile(treeObject):
    """A SLOTTED POST AS ITS SCREWS SEE IT: the slot's opening, lips and undercut, and the bore in its end. The section itself is drawn by
    mech.custom.families.extrusion_lattice; this row holds only what a nut or an end screw meets."""

    @treeObjectInit
    def __init__(self, name='', display_name='', system_ref='', size_mm=None, opening_mm=None, lip_mm=None, depth_mm=None, undercut_mm=None,
                 lead_in_deg=0.0, bore_mm=None, core_d_mm=None, lies='', source='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the system's name in extrusion_lattice.SYSTEMS
        self.system_ref = system_ref
        #: across the post
        self.size_mm = size_mm
        self.opening_mm = opening_mm
        #: thickness of the lips a nut pulls against
        self.lip_mm = lip_mm
        #: from the face to the slot's floor
        self.depth_mm = depth_mm
        #: widest under the lips; its floor narrows at 45 degrees to the opening's width
        self.undercut_mm = undercut_mm
        #: slope at the opening, 45 for a V-slot, 0 for a plain T-slot
        self.lead_in_deg = lead_in_deg
        #: hole down the middle, and the solid round it, for a screw in the end
        self.bore_mm = bore_mm
        self.core_d_mm = core_d_mm
        #: how a printed one is made: standing (layers across the post)
        self.lies = lies
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
