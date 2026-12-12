"""
@module worksites.objects.worksite.Worksite

Row class Worksite of the worksites module (arc wks, AI-Notes/plans/WORKSITES_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class Worksite(treeObject):
    """What it is:
    ONE PLACE WHERE WORK IS DONE: a home workshop, a garage, a makerspace, a library, a school lab, a commercial shop.
    It holds what the place is (kind), the name other rows already use for it (venue_ref: ToolAccess.venue_ref), the
    zones SiteDefinition that captures its space (zone_site_ref, optional), and its conditions (WorksiteCondition rows:
    the ambient range set by hand, humidity, noise limit...), machines (WorksiteMachine), certifications it issues
    (WorksiteCertification) and policies (WorksitePolicy) that restrict work further than the long-term physical limits
    do. No private address is held."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = '', venue_ref: str = '',
                 zone_site_ref: str = '', description: str = '', source: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'worksite:<key>'
        self.display_name = display_name
        self.kind = kind  #: KINDS
        self.venue_ref = venue_ref  #: the venue name ToolAccess rows use
        self.zone_site_ref = zone_site_ref  #: zones SiteDefinition name
        self.description = description
        self.source = source  #: where the site facts come from
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
