"""@module mech.objects.extrusion.MechExtrusionSegmentCell

One cell of a machined segment: kept, or machined away (toggle it to cut the sub-beam out over that segment)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionSegmentCell(treeObject):
    """One cell of a machined segment: kept, or machined away (toggle it to cut the sub-beam out over that segment)."""

    @treeObjectInit
    def __init__(self, name='', beam_ref='', segment=0, listed_under='', cell='', state='', editable='no', manager=None):
        self.name = name  #: beam|NN|i,j
        self.beam_ref = beam_ref  #: MechExtrusionBeam
        self.segment = segment  #: segment number
        self.listed_under = listed_under  #: segment row name while listed
        self.cell = cell  #: i,j
        self.state = state  #: kept | machined away
        self.editable = editable  #: 'yes' for machined segments
