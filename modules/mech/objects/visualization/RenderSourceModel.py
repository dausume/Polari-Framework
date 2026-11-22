"""Reference to the authoritative full model and its occurrence inventory; never an LOD."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderSourceModel(treeObject):
    @treeObjectInit
    def __init__(self, name='', geometry_ref='', source_sha256='', part_refs_json='[]', manager=None):
        self.name = name
        self.geometry_ref = geometry_ref
        self.source_sha256 = source_sha256
        self.part_refs_json = part_refs_json
