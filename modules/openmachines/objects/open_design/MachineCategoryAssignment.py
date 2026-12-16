"""
@module openmachines.objects.open_design.MachineCategoryAssignment

Row class MachineCategoryAssignment of the openmachines module (mcat-1).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachineCategoryAssignment(treeObject):
    """What it is: WHERE ONE OPEN-MACHINE PROJECT SITS IN THE CATEGORY TREE, and why. Every member of a family sits
    in the family's category; `basis` says which evidence placed the family (gvcs-chart, wiki-category, kind,
    process, related, none) and `evidence_json` lists it. Other categories the project's own wiki tags point to are
    kept in `also_json`."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', category_ref: str = '', family_ref: str = '',
                 basis: str = '', evidence_json: str = '[]', also_json: str = '[]', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: 'mcata:<project>'
        self.project_ref = project_ref
        self.category_ref = category_ref    #: level-1 MachineCategory
        self.family_ref = family_ref        #: level-2 MachineCategory
        self.basis = basis
        self.evidence_json = evidence_json
        self.also_json = also_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
