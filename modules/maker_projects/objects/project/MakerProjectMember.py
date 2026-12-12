"""
@module maker_projects.objects.project.MakerProjectMember

Row class MakerProjectMember of the maker_projects module (arc prj, AI-Notes/plans/MAKER_PROJECTS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MakerProjectMember(treeObject):
    """What it is:
    ONE PERSON ON A PROJECT (an AccessProfile): lead, member, or a recruit the assessment suggested and someone
    invited. Their sign-offs, memberships, worksites and availability come from their own rows; hours_pledged caps
    what they give this project a week (0 = not stated: their availability counts)."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', profile_ref: str = '', role: str = 'member',
                 hours_pledged: float = 0.0, since: str = '', is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name  #: '<project>|<profile>'
        self.project_ref = project_ref
        self.profile_ref = profile_ref
        self.role = role  #: MEMBER_ROLES
        self.hours_pledged = hours_pledged  #: hours a week for this project
        self.since = since
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
