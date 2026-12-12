"""
@module maker_projects.objects.project.MakerProjectNeed

Row class MakerProjectNeed of the maker_projects module (arc prj, AI-Notes/plans/MAKER_PROJECTS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MakerProjectNeed(treeObject):
    """What it is:
    ONE THING A PROJECT NEEDS: a tool (a capability, or a process with a smallest envelope), a material, or working
    hours on a kind of tool. hours_needed is the working time on that tool (0 = not stated). derived_from names the
    part / routing step it came from, '' when a person added it."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', kind: str = 'tool', capability_ref: str = '',
                 process: str = '', min_envelope_json: str = '{}', material: str = '', hours_needed: float = 0.0,
                 derived_from: str = '', description: str = '', is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name  #: '<project>|<key>'
        self.project_ref = project_ref
        self.kind = kind  #: NEED_KINDS
        self.capability_ref = capability_ref  #: ManufacturingCapability name (the reference tool)
        self.process = process  #: process, e.g. fdm-print, cnc-mill, laser-cut, hot-press
        self.min_envelope_json = min_envelope_json  #: {"build_x": mm, "build_y": mm, "build_z": mm}
        self.material = material  #: core material key
        self.hours_needed = hours_needed
        self.derived_from = derived_from
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
