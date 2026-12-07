"""@module mech.objects.extrusion.MechExtrusionSlotRun

One continuous run of an open slot along the beam; a run that reaches neither end takes only drop-in T-nuts."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionSlotRun(treeObject):
    """One continuous run of an open slot along the beam; a run that reaches neither end takes only drop-in T-nuts."""

    @treeObjectInit
    def __init__(self, name='', beam_ref='', listed_under='', side='', kind='', start_mm=0.0, end_mm=0.0, ends='', manager=None):
        self.name = name  #: beam|side|start
        self.beam_ref = beam_ref  #: MechExtrusionBeam
        self.listed_under = listed_under  #: beam while listed
        self.side = side  #: i,j,S
        self.kind = kind  #: slot kind
        self.start_mm = start_mm  #: run start
        self.end_mm = end_mm  #: run end
        self.ends = ends  #: both open | start open | end open | closed
