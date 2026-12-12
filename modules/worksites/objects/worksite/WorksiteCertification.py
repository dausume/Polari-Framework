"""
@module worksites.objects.worksite.WorksiteCertification

Row class WorksiteCertification of the worksites module (arc wks, AI-Notes/plans/WORKSITES_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class WorksiteCertification(treeObject):
    """What it is:
    ONE CERTIFICATION OR SIGN-OFF A WORKSITE ISSUES OR ACCEPTS: its id is exactly the string people hold in
    AccessProfile.held_signoffs_json; which machine classes it covers, which certifications must be held first,
    who issues it and where that is stated."""

    @treeObjectInit
    def __init__(self, name: str = '', worksite_ref: str = '', title: str = '', covers_classes_json: str = '[]',
                 prerequisites_json: str = '[]', issuer: str = '', source: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: the sign-off id people hold
        self.worksite_ref = worksite_ref
        self.title = title
        self.covers_classes_json = covers_classes_json  #: machine classes it unlocks
        self.prerequisites_json = prerequisites_json  #: certifications needed first
        self.issuer = issuer
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
