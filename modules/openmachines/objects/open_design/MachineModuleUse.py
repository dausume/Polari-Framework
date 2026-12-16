"""
@module openmachines.objects.open_design.MachineModuleUse

Row class MachineModuleUse of the openmachines module (arc mpm, mpm-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachineModuleUse(treeObject):
    """What it is: ONE STATED FACT THAT AN OPEN MACHINE USES A SHARED MODULE (powered by a Power Cube, built from
    hydraulic cylinders, coupled via the Quick Attach plate ...), quoted from the machine's own page. These rows group
    machines that share parts, so each shared module can later be stored once as a parametric shape and reused
    (arc mpm, D-mpm-2: hydraulics / Power Cube first). A variant or quantity is only ever the quote's own words."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', group_ref: str = '', module: str = '',
                 relation: str = '', variant: str = '', quantity: str = '', status: str = '', source: str = '',
                 quote: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: '<project>:<module>:<relation>[:<variant slug>]'
        self.project_ref = project_ref      #: OpenDesignProject name (the machine)
        self.group_ref = group_ref          #: MachineModuleGroup name ('mgrp:<module>')
        self.module = module                #: power-cube | quick-attach | hydraulic-motor | ... | other:<kebab>
        self.relation = relation            #: powered-by | built-from | attaches-via | drives
        self.variant = variant              #: as in the quote ('' = not stated)
        self.quantity = quantity            #: as in the quote ('' = not stated)
        self.status = status                #: achieved | design | target | mentioned
        self.source = source                #: page URL
        self.quote = quote                  #: exact text of the page
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
