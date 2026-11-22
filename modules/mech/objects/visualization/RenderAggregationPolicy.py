"""How display shapes are batched without combining simulation bodies."""
from objectTreeDecorators import treeObject, treeObjectInit

class RenderAggregationPolicy(treeObject):
    @treeObjectInit
    def __init__(self, name='', label='', description='', enabled=True, manager=None):
        self.name = name
        self.label = label
        self.description = description
        self.enabled = enabled
