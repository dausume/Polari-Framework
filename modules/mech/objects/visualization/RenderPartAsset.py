"""One derived render asset for one source occurrence at one level. Source IDs and hash preserve identity; motion/visibility groups must be certified before batching."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderPartAsset(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 model_ref='',
                 source_sha256='',
                 part_ref='',
                 level_ref='',
                 asset_ref='',
                 triangles=0,
                 geometry_bytes=0,
                 download_bytes=0,
                 material_ref='',
                 transform_group='',
                 visibility_group='',
                 grouping_certified=False,
                 physical_geometry_usable=False, manager=None):
        self.name = name
        self.model_ref = model_ref
        self.source_sha256 = source_sha256
        self.part_ref = part_ref
        self.level_ref = level_ref
        self.asset_ref = asset_ref
        self.triangles = triangles
        self.geometry_bytes = geometry_bytes
        self.download_bytes = download_bytes
        self.material_ref = material_ref
        self.transform_group = transform_group
        self.visibility_group = visibility_group
        self.grouping_certified = grouping_certified
        self.physical_geometry_usable = physical_geometry_usable
