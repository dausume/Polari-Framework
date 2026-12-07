"""@module mechanical.objects.app.MechDesignStep

One planned join in a design's sequence, replayed through the process planner (mechanical-check-design). Planned, never a physical completion."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDesignStep(treeObject):
    """One planned join in a design's sequence, replayed through the process planner (mechanical-check-design). Planned, never a physical completion."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', check_key='', revision=-1, sequence=0, operation='', method='', summary='', requires='', status='', physically_verified=False, manager=None):
        self.name = name  #: unique row key
        self.design_ref = design_ref  #: Bench design id
        self.check_key = check_key  #: design@r<revision> - the page selects rows of the current revision by it
        self.revision = revision  #: Bench revision
        self.sequence = sequence  #: position in the planned order
        self.operation = operation  #: routing operation id
        self.method = method  #: join method
        self.summary = summary  #: plain words
        self.requires = requires  #: csv of operations it depends on
        self.status = status  #: planned state from the replay
        self.physically_verified = physically_verified  #: always False until measured
