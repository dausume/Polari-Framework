"""@module mech.objects.extrusion.MechExtrusionSegment

One segment of a beam: a lattice profile, or a machined copy of an earlier profile segment with whole cells removed."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionSegment(treeObject):
    """One segment of a beam: a lattice profile, or a machined copy of an earlier profile segment with whole cells removed."""

    @treeObjectInit
    def __init__(self, name='', beam_ref='', listed_under='', position=0, kind='', profile_ref='', machined_from=0, removed_cells='', start_mm=0.0, length_mm=0.0, area_mm2=0.0, ixx_mm4=0.0, iyy_mm4=0.0, valid='no', manager=None):
        self.name = name  #: beam|NN
        self.beam_ref = beam_ref  #: MechExtrusionBeam
        self.listed_under = listed_under  #: beam while listed
        self.position = position  #: 1-based order along the axis
        self.kind = kind  #: profile | machined
        self.profile_ref = profile_ref  #: MechExtrusionProfile (profile segments)
        self.machined_from = machined_from  #: stock segment number (machined segments)
        self.removed_cells = removed_cells  #: cells machined away
        self.start_mm = start_mm  #: start station
        self.length_mm = length_mm  #: length
        self.area_mm2 = area_mm2  #: section area
        self.ixx_mm4 = ixx_mm4  #: section Ixx
        self.iyy_mm4 = iyy_mm4  #: section Iyy
        self.valid = valid  #: 'yes' when the segment itself passes
