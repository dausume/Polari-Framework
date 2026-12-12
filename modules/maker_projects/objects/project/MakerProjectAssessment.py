"""
@module maker_projects.objects.project.MakerProjectAssessment

Row class MakerProjectAssessment of the maker_projects module (arc prj, AI-Notes/plans/MAKER_PROJECTS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MakerProjectAssessment(treeObject):
    """What it is:
    ONE VIABILITY ASSESSMENT OF A PROJECT (written by maker-project-assess): the verdict, and per need the routes
    found - a member who can already do it, a sign-off to earn, someone to recruit, or a tool to acquire (kit,
    assembled open, commercial open-firmware, commercial closed) - with the hours, weeks and costs that are
    known, and every gap."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', verdict: str = '', needs_json: str = '[]',
                 steps_json: str = '[]', cost_json: str = '{}', gaps_json: str = '[]', assessed_at: str = '',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<project>|assessment'
        self.project_ref = project_ref
        self.verdict = verdict  #: VERDICTS
        self.needs_json = needs_json  #: per need: routes, chosen route
        self.steps_json = steps_json  #: what to do, in order
        self.cost_json = cost_json
        self.gaps_json = gaps_json
        self.assessed_at = assessed_at
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
