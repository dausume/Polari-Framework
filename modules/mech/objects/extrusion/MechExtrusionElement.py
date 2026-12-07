"""@module mech.objects.extrusion.MechExtrusionElement

One configurable element of a profile: a cell, an exposed side, or a boundary between two cells, with its chosen kind."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionElement(treeObject):
    """One configurable element of a profile: a cell, an exposed side, or a boundary between two cells, with its chosen kind."""

    @treeObjectInit
    def __init__(self, name='', profile_ref='', element_type='', element='', element_key='', label='', kind_ref='', listed='yes', listed_under='', position=0, manager=None):
        self.name = name  #: profile|element
        self.profile_ref = profile_ref  #: MechExtrusionProfile
        self.element_type = element_type  #: cell | side | boundary
        self.element = element  #: i,j  /  i,j,S  /  i,j,E|N
        self.element_key = element_key  #: element_type:element (what the kind buttons act on)
        self.label = label  #: readable position
        self.kind_ref = kind_ref  #: chosen kind
        self.listed = listed  #: 'yes' while the profile has this element
        self.listed_under = listed_under  #: profile:element_type while listed (pages filter on it)
        self.position = position  #: order
