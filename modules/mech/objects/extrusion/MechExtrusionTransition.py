"""@module mech.objects.extrusion.MechExtrusionTransition

One transition between consecutive segments: which cells run through it and what changes."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionTransition(treeObject):
    """One transition between consecutive segments: which cells run through it and what changes."""

    @treeObjectInit
    def __init__(self, name='', beam_ref='', listed_under='', position=0, at_mm=0.0, continuous_cells='', overlap_mm2=0.0, overlap_fraction=0.0, ok='no', changes='', manager=None):
        self.name = name  #: beam|tNN
        self.beam_ref = beam_ref  #: MechExtrusionBeam
        self.listed_under = listed_under  #: beam while listed
        self.position = position  #: order
        self.at_mm = at_mm  #: station
        self.continuous_cells = continuous_cells  #: cells occupied on both sides (at least one is required)
        self.overlap_mm2 = overlap_mm2  #: material shared at the interface
        self.overlap_fraction = overlap_fraction  #: shared material / smaller section
        self.ok = ok  #: 'yes' when continuity holds
        self.changes = changes  #: what changes at this station
