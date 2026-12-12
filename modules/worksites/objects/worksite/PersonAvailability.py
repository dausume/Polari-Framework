"""
@module worksites.objects.worksite.PersonAvailability

Row class PersonAvailability of the worksites module (arc wks-3, AI-Notes/plans/WORKSITES_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PersonAvailability(treeObject):
    """What it is:
    WHEN ONE PERSON CAN WORK: weekly windows they are free to make things, and the most hours a week they will
    spend. stated False = nobody has said: every hours estimate for them is unknown. (household PersonSchedule
    holds busy blocks for meal planning; reading it here is a later step.)"""

    @treeObjectInit
    def __init__(self, name: str = '', profile_ref: str = '', windows_json: str = '',
                 hours_per_week_max: float = 0.0, stated: bool = False, source: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'availability:<profile>'
        self.profile_ref = profile_ref  #: AccessProfile name
        self.windows_json = windows_json  #: weekly windows {"sat": [["09:00", "17:00"]]}
        self.hours_per_week_max = hours_per_week_max  #: 0 = no cap stated
        self.stated = stated
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
