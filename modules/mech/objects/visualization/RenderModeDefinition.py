"""Execution mode offered by the rendering page."""
from objectTreeDecorators import treeObject, treeObjectInit

class RenderModeDefinition(treeObject):
    @treeObjectInit
    def __init__(self, name='', label='', description='', enabled=True, manager=None):
        self.name = name
        self.label = label
        self.description = description
        self.enabled = enabled
