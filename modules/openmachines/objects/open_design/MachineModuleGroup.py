"""
@module openmachines.objects.open_design.MachineModuleGroup

Row class MachineModuleGroup of the openmachines module (arc mpm, mpm-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachineModuleGroup(treeObject):
    """What it is: ONE SHARED MODULE AND THE MACHINES STATED TO USE IT. The group is the unit that is stored once and
    reused: its module project (when OSE documents the module as its own project) holds the module's design, and its
    MachineModuleUse rows say which machines build on it. Counts are derived from the use rows, never typed in;
    'mentioned' uses are listed but not counted as members."""

    @treeObjectInit
    def __init__(self, name: str = '', module: str = '', title: str = '', module_project_ref: str = '',
                 member_count: int = 0, mentioned_count: int = 0, members_json: str = '[]', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: 'mgrp:<module>'
        self.module = module                #: MachineModuleUse.module
        self.title = title
        self.module_project_ref = module_project_ref  #: the OSE project that is this module ('' = none documented)
        self.member_count = member_count    #: machines with an achieved / design / target use
        self.mentioned_count = mentioned_count  #: machines with only 'mentioned' uses
        self.members_json = members_json    #: sorted member project names (counted members only)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
