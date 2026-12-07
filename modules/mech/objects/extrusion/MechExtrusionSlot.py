"""@module mech.objects.extrusion.MechExtrusionSlot

One slot or covered channel of an evaluated profile: an interface point for T-nuts, keys and brackets."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionSlot(treeObject):
    """One slot or covered channel of an evaluated profile: an interface point for T-nuts, keys and brackets."""

    @treeObjectInit
    def __init__(self, name='', profile_ref='', listed_under='', element='', kind='', face_x_mm=0.0, face_y_mm=0.0, outward='', opening_mm=0.0, depth_mm=0.0, undercut_mm=0.0, manager=None):
        self.name = name  #: profile|slot id
        self.profile_ref = profile_ref  #: MechExtrusionProfile
        self.listed_under = listed_under  #: profile while listed
        self.element = element  #: i,j,S
        self.kind = kind  #: side kind
        self.face_x_mm = face_x_mm  #: face centre x
        self.face_y_mm = face_y_mm  #: face centre y
        self.outward = outward  #: outward direction N/E/S/W
        self.opening_mm = opening_mm  #: opening (0 = covered channel)
        self.depth_mm = depth_mm  #: face to floor
        self.undercut_mm = undercut_mm  #: inner T width
