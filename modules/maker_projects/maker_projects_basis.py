"""
@module maker_projects.maker_projects_basis

The INDEX of maker_projects rows (arc prj): classes live one-per-file under objects/project/.
"""
from maker_projects.objects.project._shared import ACQUISITION_ROUTES, ROUTES  # noqa: F401
from maker_projects.objects.project.MakerProject import MakerProject  # noqa: F401
from maker_projects.objects.project.MakerProjectMember import MakerProjectMember  # noqa: F401
from maker_projects.objects.project.MakerProjectNeed import MakerProjectNeed  # noqa: F401
from maker_projects.objects.project.ToolAcquisitionOption import ToolAcquisitionOption  # noqa: F401
from maker_projects.objects.project.MakerProjectAssessment import MakerProjectAssessment  # noqa: F401

MAKER_PROJECTS_CLASSES = [MakerProject, MakerProjectMember, MakerProjectNeed, ToolAcquisitionOption,
                          MakerProjectAssessment]
