"""A display-only mesh derivation policy; target ratio is a request, never measured asset statistics."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderFidelityLevel(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 label='',
                 target_ratio=1.0,
                 description='',
                 physical_geometry_usable=False, manager=None):
        self.name = name
        self.label = label
        self.target_ratio = target_ratio
        self.description = description
        self.physical_geometry_usable = physical_geometry_usable
