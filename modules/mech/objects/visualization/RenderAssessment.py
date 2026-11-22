"""Independent display feasibility result; never a physical validation result. Unknown measurements cannot become a pass."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderAssessment(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 session_ref='',
                 configuration_sha256='',
                 mode='',
                 status='unassessed',
                 triangles=0,
                 draw_calls=0,
                 source_parts=0,
                 render_shapes=0,
                 output_frames=0,
                 estimated_hours=-1.0,
                 estimated_disk_mib=-1.0,
                 reason='',
                 advice='',
                 evidence='',
                 created_at='', manager=None):
        self.name = name
        self.session_ref = session_ref
        self.configuration_sha256 = configuration_sha256
        self.mode = mode
        self.status = status
        self.triangles = triangles
        self.draw_calls = draw_calls
        self.source_parts = source_parts
        self.render_shapes = render_shapes
        self.output_frames = output_frames
        self.estimated_hours = estimated_hours
        self.estimated_disk_mib = estimated_disk_mib
        self.reason = reason
        self.advice = advice
        self.evidence = evidence
        self.created_at = created_at
