"""
@module worksites.objects.worksite.WorksiteMembershipTier

Row class WorksiteMembershipTier of the worksites module (arc wks-3, AI-Notes/plans/WORKSITES_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class WorksiteMembershipTier(treeObject):
    """What it is:
    ONE WAY TO HOLD ACCESS TO A WORKSITE and what it costs: a membership level, a day pass, a library card, a rented
    bench. fee per period (fee_stated False = the fee is not known, never 0), the access hours it gives (weekly
    windows or "24/7"; '' = not stated) and any cap on hours per period. Sites with variable fees get one row per
    level."""

    @treeObjectInit
    def __init__(self, name: str = '', worksite_ref: str = '', title: str = '', fee: float = 0.0,
                 fee_stated: bool = False, currency: str = 'USD', period: str = 'month', access_hours_json: str = '',
                 hours_cap: float = 0.0, hours_cap_stated: bool = False, roles_json: str = '["member"]',
                 source: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<worksite>|<tier>'
        self.worksite_ref = worksite_ref
        self.title = title
        self.fee = fee
        self.fee_stated = fee_stated  #: the fee is known
        self.currency = currency
        self.period = period  #: PERIODS
        self.access_hours_json = access_hours_json  #: weekly windows or "24/7"; '' = not stated
        self.hours_cap = hours_cap  #: hours per period the tier allows (0 = none stated)
        self.hours_cap_stated = hours_cap_stated
        self.roles_json = roles_json  #: roles a holder of this tier has
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
