"""
@module worksites.worksites_basis

The INDEX of worksites rows (arc wks): classes live one-per-file under objects/worksite/.
"""
from worksites.objects.worksite._shared import CONDITIONS, KINDS, MACHINE_CLASSES, POLICY_KINDS  # noqa: F401
from worksites.objects.worksite.Worksite import Worksite  # noqa: F401
from worksites.objects.worksite.WorksiteCondition import WorksiteCondition  # noqa: F401
from worksites.objects.worksite.WorksiteMachine import WorksiteMachine  # noqa: F401
from worksites.objects.worksite.WorksiteCertification import WorksiteCertification  # noqa: F401
from worksites.objects.worksite.WorksitePolicy import WorksitePolicy  # noqa: F401
from worksites.objects.worksite.WorksiteMembershipTier import WorksiteMembershipTier  # noqa: F401
from worksites.objects.worksite.WorksiteMembership import WorksiteMembership  # noqa: F401
from worksites.objects.worksite.PersonAvailability import PersonAvailability  # noqa: F401

WORKSITES_CLASSES = [Worksite, WorksiteCondition, WorksiteMachine, WorksiteCertification, WorksitePolicy,
                     WorksiteMembershipTier, WorksiteMembership, PersonAvailability]
