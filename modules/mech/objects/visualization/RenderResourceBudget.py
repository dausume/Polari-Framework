"""Operator-provided available budgets, not total machine capacity. Unknown values are -1. Presets are policy limits, not a claim about measured hardware."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderResourceBudget(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 ram_available_mib=-1.0,
                 gpu_available_mib=-1.0,
                 disk_available_mib=-1.0,
                 max_triangles=250000,
                 max_draw_calls=200,
                 max_pixels=1000000,
                 max_download_mib=16.0,
                 max_hours=-1.0,
                 headroom=0.2,
                 evidence='policy-only', manager=None):
        self.name = name
        self.ram_available_mib = ram_available_mib
        self.gpu_available_mib = gpu_available_mib
        self.disk_available_mib = disk_available_mib
        self.max_triangles = max_triangles
        self.max_draw_calls = max_draw_calls
        self.max_pixels = max_pixels
        self.max_download_mib = max_download_mib
        self.max_hours = max_hours
        self.headroom = headroom
        self.evidence = evidence
