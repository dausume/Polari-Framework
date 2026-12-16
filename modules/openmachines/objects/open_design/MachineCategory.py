"""
@module openmachines.objects.open_design.MachineCategory

Row class MachineCategory of the openmachines module (mcat-1).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachineCategory(treeObject):
    """What it is: ONE NODE OF THE OPEN-MACHINE CATEGORY TREE. Level 1 is one of OSE's six GVCS categories (or
    'unassigned'); level 2 is one machine family (a root project with its versions and modules). The tree lets a
    computer holding many machine definitions browse, load or optimise one category or family at a time. Counts are
    derived from MachineCategoryAssignment rows."""

    @treeObjectInit
    def __init__(self, name: str = '', level: int = 1, parent_ref: str = '', title: str = '',
                 root_project_ref: str = '', member_count: int = 0, is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                    #: 'mcat:<category>' or 'mcat:<category>/<family slug>'
        self.level = level                  #: 1 category | 2 family
        self.parent_ref = parent_ref        #: level 2: its level-1 category
        self.title = title
        self.root_project_ref = root_project_ref  #: level 2: the family's root OpenDesignProject
        self.member_count = member_count    #: projects in it
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes                  #: e.g. a wiki-tag tie that was reported, not broken
