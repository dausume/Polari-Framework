"""@module mechanical.objects.app.MechDesignFreedom

Per occurrence of one design: rigid group, free axes, unintended freedom (mechanical-check-design over mech.dof_solver)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDesignFreedom(treeObject):
    """Per occurrence of one design: rigid group, free axes, unintended freedom (mechanical-check-design over mech.dof_solver)."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', check_key='', revision=-1, occurrence='', part='', ground=False, rigid_group='', free='', free_count=0, unintended='', manager=None):
        self.name = name  #: unique row key
        self.design_ref = design_ref  #: Bench design id
        self.check_key = check_key  #: design@r<revision> - the page selects rows of the current revision by it
        self.revision = revision  #: Bench revision
        self.occurrence = occurrence  #: occurrence id
        self.part = part  #: variant it places
        self.ground = ground  #: is this the fixed body
        self.rigid_group = rigid_group  #: bodies fixed to each other
        self.free = free  #: axes left relative to ground
        self.free_count = free_count  #: number of free axes
        self.unintended = unintended  #: freedoms nobody asked for
