"""Revision-frozen inputs for a belt search, persisted by the ordinary tree."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBeltSearchRun(treeObject):
    """Preparation is not execution or physical qualification.

    snapshot_json owns the immutable-by-contract input content; references are
    navigation aids only. Generic edits are detected by the fingerprint reader.
    Execution consumes this snapshot, never resolving mutable source names.
    results_json stores candidate reports plus existing scoring-row snapshots;
    results_revision detects edits before resuming the contiguous domain prefix.
    """

    @treeObjectInit
    def __init__(self, name='', search_spec_ref='', input_revision='',
                 model_revision='', score_revision='', snapshot_json='{}',
                 state='prepared', domain_size=0, evaluated_count=0,
                 results_json='[]', stop_reason='not_started', results_revision='', manager=None):
        self.name = name
        self.search_spec_ref = search_spec_ref
        self.input_revision = input_revision
        self.model_revision = model_revision
        self.score_revision = score_revision
        self.snapshot_json = snapshot_json
        self.state = state
        self.domain_size = domain_size
        self.evaluated_count = evaluated_count
        self.results_json = results_json
        self.results_revision = results_revision
        self.stop_reason = stop_reason
