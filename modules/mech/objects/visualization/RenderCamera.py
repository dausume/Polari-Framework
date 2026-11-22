"""A fixed camera positioned before recording; coordinates and targets in model metres, lens in mm."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderCamera(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 session_ref='',
                 x_m=0.7,
                 y_m=-0.7,
                 z_m=0.5,
                 target_x_m=0.0,
                 target_y_m=0.0,
                 target_z_m=0.15,
                 lens_mm=50.0,
                 enabled=True, manager=None):
        self.name = name
        self.session_ref = session_ref
        self.x_m = x_m
        self.y_m = y_m
        self.z_m = z_m
        self.target_x_m = target_x_m
        self.target_y_m = target_y_m
        self.target_z_m = target_z_m
        self.lens_mm = lens_mm
        self.enabled = enabled
