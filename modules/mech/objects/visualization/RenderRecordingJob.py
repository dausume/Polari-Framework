"""Immutable recording plan snapshot. One simulation state at a time; cameras fixed in advance; images written sequentially. Execution adapter reports artifacts separately."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderRecordingJob(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 session_ref='',
                 configuration_sha256='',
                 status='prepared',
                 plan_json='{}',
                 completed_images=0,
                 artifact_manifest_json='[]',
                 error='', manager=None):
        self.name = name
        self.session_ref = session_ref
        self.configuration_sha256 = configuration_sha256
        self.status = status
        self.plan_json = plan_json
        self.completed_images = completed_images
        self.artifact_manifest_json = artifact_manifest_json
        self.error = error
