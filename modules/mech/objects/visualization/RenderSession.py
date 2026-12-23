"""Display/run controls. The full simulation model is referenced, never replaced by the display level. Recording retains camera frames, not a second precision model."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderSession(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 model_ref='',
                 source_sha256='',
                 simulation_ref='',
                 recording_ref='',
                 simulation_revision='',
                 renderer_revision='',
                 rendering_materials_revision='',
                 mode='realtime',
                 motion_source='simulation',
                 level_ref='balanced',
                 aggregation='rigid-material',
                 resource_ref='conservative-desktop',
                 fps=30,
                 width=1280,
                 height=720,
                 frame_start=1,
                 frame_end=300,
                 frame_step=1,
                 samples=16,
                 camera_schedule_json='[]',
                 enabled=True, manager=None):
        self.name = name
        self.model_ref = model_ref
        self.source_sha256 = source_sha256
        self.simulation_ref = simulation_ref
        self.recording_ref = recording_ref
        self.simulation_revision = simulation_revision
        self.renderer_revision = renderer_revision
        self.rendering_materials_revision = rendering_materials_revision
        self.mode = mode
        self.motion_source = motion_source
        self.level_ref = level_ref
        self.aggregation = aggregation
        self.resource_ref = resource_ref
        self.fps = fps
        self.width = width
        self.height = height
        self.frame_start = frame_start
        self.frame_end = frame_end
        self.frame_step = frame_step
        self.samples = samples
        # mj-12: which RenderCamera shows which stretch of a recorded run, [{"t0_s", "t1_s", "camera"}] (one entry =
        # one camera throughout; several = cameras switched while stepping; [] = the viewer's own camera)
        self.camera_schedule_json = camera_schedule_json
        self.enabled = enabled
