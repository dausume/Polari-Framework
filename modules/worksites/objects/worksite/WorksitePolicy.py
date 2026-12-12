"""
@module worksites.objects.worksite.WorksitePolicy

Row class WorksitePolicy of the worksites module (arc wks, AI-Notes/plans/WORKSITES_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class WorksitePolicy(treeObject):
    """What it is:
    ONE RULE OF A WORKSITE that restricts work beyond the physical limits: a certification required for a machine
    class, a process or a kind of work; an allow-list or block-list of materials (a library makerspace printing PLA
    only); supervision or protective equipment required. applies_to_json names what it covers
    ({"machine_classes": [...], "machines": [...], "processes": [...], "work": [...]}, empty = everything); basis
    says whether it is cited, stated by the site's person, or an example."""

    @treeObjectInit
    def __init__(self, name: str = '', worksite_ref: str = '', kind: str = '', applies_to_json: str = '{}',
                 materials_json: str = '[]', certification_ref: str = '', requirement: str = '', basis: str = '',
                 source: str = '', roles_json: str = '[]', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<worksite>|<key>'
        self.worksite_ref = worksite_ref
        self.kind = kind  #: POLICY_KINDS
        self.applies_to_json = applies_to_json
        self.materials_json = materials_json  #: material keys (allow / block lists)
        self.certification_ref = certification_ref  #: WorksiteCertification name
        self.requirement = requirement  #: words: supervision, PPE ...
        self.basis = basis  #: BASES
        self.source = source
        self.roles_json = roles_json  #: membership-required: the roles that satisfy it
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
