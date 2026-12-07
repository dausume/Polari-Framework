"""@module mech.objects.extrusion.MechExtrusionSupportKind

One cross-direction support: inside a cell (applies_to=cell) or between two cells (applies_to=boundary)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionSupportKind(treeObject):
    """One cross-direction support: inside a cell (applies_to=cell) or between two cells (applies_to=boundary)."""

    @treeObjectInit
    def __init__(self, name='', applies_to='', label='', requires='', manager=None):
        self.name = name  #: support kind id
        self.applies_to = applies_to  #: cell | boundary
        self.label = label  #: title
        self.requires = requires  #: requirements it imposes or needs
