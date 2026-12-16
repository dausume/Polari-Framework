"""
@module openmachines.objects.open_design.MachinePriorityWeights

Row class MachinePriorityWeights of the openmachines module (arc mpm, mpm-1).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachinePriorityWeights(treeObject):
    """What it is: THE POLICY THAT RANKS MACHINES. It holds how much each component of a machine's priority counts
    (bootstrap, maturity, documentation, shared modules), the tiers of part-making processes, and the score each GVCS
    stage gives. These are knobs set by a decision (D-mpm-1, Dustin 2026-12-16: bootstrapping first), never facts. Edit
    this row to re-rank; every MachinePriority names the weights row it was computed with."""

    @treeObjectInit
    def __init__(self, name: str = '', weights_json: str = '{}', process_tiers_json: str = '{}',
                 stage_scores_json: str = '{}', decision_ref: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                              #: 'mpw:<slug>'
        self.weights_json = weights_json              #: {"bootstrap": w, "maturity": w, "documentation": w, "shared": w}
        self.process_tiers_json = process_tiers_json  #: {"<capability process>": tier score 0..1}; absent = 0
        self.stage_scores_json = stage_scores_json    #: {"<GVCS stage or off-chart evidence>": score 0..1}
        self.decision_ref = decision_ref              #: 'D-mpm-1'
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
