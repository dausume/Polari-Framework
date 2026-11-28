"""@module mech.objects.extrusion.MechExtrusionSideKind

One configuration an exposed face can take (t-slot, v-slot, covered-slot, smooth)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionSideKind(treeObject):
    """One configuration an exposed face can take (t-slot, v-slot, covered-slot, smooth)."""

    @treeObjectInit
    def __init__(self, name='', label='', slotted='no', channel='no', requires='', manager=None):
        self.name = name  #: side kind id
        self.label = label  #: title
        self.slotted = slotted  #: 'yes' when it gives T-nut access
        self.channel = channel  #: 'yes' when the slot channel is kept inside
        self.requires = requires  #: what it needs from the cell and the system
