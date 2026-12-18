"""
@module openmachines.objects.open_design.MachinePartUse

Row class MachinePartUse of the openmachines module (arc mpm, mpm-3).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachinePartUse(treeObject):
    """What it is: ONE BOM LINE OF ONE MACHINE: which part, how many, and the line itself as the quote."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', part_ref: str = '', quantity: float = 0.0,
                 quantity_unit: str = '', quantity_basis: str = '', source: str = '', quote: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: '<project>:<BOM line id>'
        self.project_ref = project_ref      #: OpenDesignProject name
        self.part_ref = part_ref            #: MachinePart name
        self.quantity = quantity
        self.quantity_unit = quantity_unit  #: each | ft (as the BOM column says) | m (a total length bought, mpm-6) | lot (one purchase line, count not printed) | pack (a printed fraction of one pack) | as printed (a count whose unit the sheet does not state: pieces, boxes, sheets, feet or watts, mpm-16) | ton (as printed; which ton is not stated)
        self.quantity_basis = quantity_basis  #: model | holes | manual (generated BOMs) | bom | cut-list | cnc-layout (OpenSCAD export lists, mpm-7) | order (machines per order not printed) | per axis (a module's share of a printed machine total, mpm-9)
        self.source = source                #: the BOM file's URL (pinned commit where a repo)
        self.quote = quote                  #: the BOM line (CSV line, or the PDF's text line whitespace-collapsed)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
