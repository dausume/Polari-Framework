"""@module mechanical.objects.app.MechDesignCheck

One assembly question about one design and the engine that answered it (mechanical-check-design)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDesignCheck(treeObject):
    """One assembly question about one design and the engine that answered it (mechanical-check-design)."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', check_key='', revision=-1, position=0, check='', result='', detail='', engine='', manager=None):
        self.name = name  #: unique row key
        self.design_ref = design_ref  #: Bench design id
        self.check_key = check_key  #: design@r<revision> - the page selects rows of the current revision by it
        self.revision = revision  #: Bench revision
        self.position = position  #: order on the page
        self.check = check  #: the question
        self.result = result  #: the answer
        self.detail = detail  #: how the engine arrived at it
        self.engine = engine  #: module.function that answered
