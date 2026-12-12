"""
@module maker_kits.objects.kit.MakerKit

Row class MakerKit of the maker_kits module (arc kit-1), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MakerKit(treeObject):
    """What it is:
    ONE MAKER KIT: the parts to make one assembly (a whole machine or one sub-assembly of it), organised in a printed
    container, ready to go to a maker who builds it by hand or to an assembly microfactory (Dustin 2026-12-12: "Making
    the part kits before we make the full machine is also how we are standardizing our microfactories"). A machine is a
    kit of kits: parent_kit_ref points up the assembly tree.
    The container is a shelving design (a printed cubby / box, shelving's ShelvingDesign) with a Gridfinity grid of bins
    for the parts (shelving's ShelvingGridLayout / ShelvingBinPlacement rows): kitting reuses the shelving work, it does
    not copy it. current_ref = '<name>@r<revision>' names the derivation its MakerKitLine rows belong to; a changed
    assembly or container makes a new revision beside the old lines (nothing deleted)."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', assembly_ref: str = '', parent_kit_ref: str = '',
                 destination: str = 'maker', status: str = 'planned', revision: str = '', current_ref: str = '',
                 container_design_ref: str = '', layout_refs_json: str = '[]', line_count: int = 0,
                 bin_lines: int = 0, loose_lines: int = 0, unknown_size_lines: int = 0, part_count: int = 0,
                 cost_json: str = '{}', print_hours_json: str = '{}', gaps_json: str = '[]', words: str = '',
                 derived_at: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: 'kit:<slug>'
        self.title = title
        self.assembly_ref = assembly_ref  #: MechAssembly the kit becomes
        self.parent_kit_ref = parent_kit_ref  #: the kit this one is a sub-assembly of ('' = top)
        self.destination = destination  #: DESTINATIONS
        self.status = status  #: STATUSES
        self.revision = revision
        self.current_ref = current_ref  #: '<name>@r<revision>': the lines of the current derivation
        self.container_design_ref = container_design_ref  #: shelving ShelvingDesign (the printed box)
        self.layout_refs_json = layout_refs_json  #: shelving ShelvingGridLayout rows (the Gridfinity grid)
        self.line_count = line_count
        self.bin_lines = bin_lines
        self.loose_lines = loose_lines
        self.unknown_size_lines = unknown_size_lines
        self.part_count = part_count  #: pieces in the kit
        self.cost_json = cost_json  #: per currency: parts, container, grid; never converted
        self.print_hours_json = print_hours_json  #: printed parts, container, grid (separate account)
        self.gaps_json = gaps_json
        self.words = words
        self.derived_at = derived_at
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
