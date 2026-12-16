"""
@module openmachines.objects.open_design.MachinePriority

Row class MachinePriority of the openmachines module (arc mpm, mpm-1).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachinePriority(treeObject):
    """What it is: HOW MUCH ONE OPEN MACHINE IS NEEDED, under one MachinePriorityWeights policy. The score is the
    weighted sum of its components. Each component is computed only from rows already cited elsewhere (its
    capabilities, its GVCS stage, its stated figures, its CAD files, the module groups it belongs to), and
    `components_json` keeps every component with the inputs it came from, so a rank can always be explained.
    Computed, never typed in."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', weights_ref: str = '', score: float = 0.0,
                 rank: int = 0, components_json: str = '{}', is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                    #: 'prio:<weights slug>:<project>'
        self.project_ref = project_ref      #: OpenDesignProject name
        self.weights_ref = weights_ref      #: MachinePriorityWeights name
        self.score = score                  #: 0..1
        self.rank = rank                    #: 1 = most needed under these weights
        self.components_json = components_json  #: {"bootstrap": {"score":, "why":, "from": [...]}, ...}
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
