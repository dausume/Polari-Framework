"""
@module maker_projects.objects.project.MakerProject

Row class MakerProject of the maker_projects module (arc prj, AI-Notes/plans/MAKER_PROJECTS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MakerProject(treeObject):
    """What it is:
    ONE THING PEOPLE WANT TO MAKE: a part, an assembly, a routing, or a goal stated in words, with the people on it
    (MakerProjectMember), what it needs (MakerProjectNeed: tools, materials, hours) and its latest viability
    assessment (MakerProjectAssessment). target_kind / target_ref name the thing when it is a row (a
    MechPartVariant, a RoutingDefinition); needs may then be derived from it."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', goal: str = '', owner_ref: str = '', target_kind: str = '',
                 target_ref: str = '', start_on: str = '', deadline: str = '', budget: float = 0.0,
                 budget_stated: bool = False, currency: str = 'USD', status: str = 'idea', description: str = '',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'project:<key>'
        self.title = title
        self.goal = goal  #: what done looks like
        self.owner_ref = owner_ref  #: AccessProfile name of the lead
        self.target_kind = target_kind  #: TARGET_KINDS
        self.target_ref = target_ref  #: row name
        self.start_on = start_on  #: ISO date
        self.deadline = deadline  #: ISO date
        self.budget = budget
        self.budget_stated = budget_stated
        self.currency = currency
        self.status = status  #: STATUSES
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
