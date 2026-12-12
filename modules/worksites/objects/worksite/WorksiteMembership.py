"""
@module worksites.objects.worksite.WorksiteMembership

Row class WorksiteMembership of the worksites module (arc wks-3, AI-Notes/plans/WORKSITES_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class WorksiteMembership(treeObject):
    """What it is:
    ONE PERSON'S STANDING AT ONE WORKSITE: owner, member (on a tier), staff, household, guest. A person with no
    membership row at a non-public site is not a member there."""

    @treeObjectInit
    def __init__(self, name: str = '', profile_ref: str = '', worksite_ref: str = '', role: str = 'member',
                 tier_ref: str = '', since: str = '', source: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<profile>@<worksite>'
        self.profile_ref = profile_ref  #: AccessProfile name
        self.worksite_ref = worksite_ref
        self.role = role  #: ROLES
        self.tier_ref = tier_ref  #: WorksiteMembershipTier name
        self.since = since  #: date
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
