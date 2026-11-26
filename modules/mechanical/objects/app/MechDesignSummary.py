"""@module mechanical.objects.app.MechDesignSummary

One saved Bench design and its check summary, written by mechanical-check-design. Nominal counts and plans; never physical evidence."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDesignSummary(treeObject):
    """One saved Bench design and its check summary, written by mechanical-check-design. Nominal counts and plans; never physical evidence."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', check_key='', display_name='', revision=-1, occurrences=-1, joins=-1, ground='', ground_basis='', planned_steps='', mobility=-1, dof_status='', physically_verified=False, checked_at='', manager=None):
        self.name = name  #: unique row key
        self.design_ref = design_ref  #: Bench design id
        self.check_key = check_key  #: design@r<revision> - the page selects rows of the current revision by it
        self.display_name = display_name  #: the design's name on the Bench
        self.revision = revision  #: Bench revision the rows were computed from
        self.occurrences = occurrences  #: MechPartInstance count
        self.joins = joins  #: MechJoint count
        self.ground = ground  #: fixed occurrence
        self.ground_basis = ground_basis  #: named | first-occurrence-default
        self.planned_steps = planned_steps  #: replayed/planned operations
        self.mobility = mobility  #: nominal assembly mobility; -1 = refused/undetermined
        self.dof_status = dof_status  #: counted | refused: <why> | does not compile: <why>
        self.physically_verified = physically_verified  #: always False until a measured run lands
        self.checked_at = checked_at  #: ISO time
