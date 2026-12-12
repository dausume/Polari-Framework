"""
@module maker_kits.objects.kit.MakerKitLine

Row class MakerKitLine of the maker_kits module (arc kit-1), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MakerKitLine(treeObject):
    """What it is:
    ONE LINE OF A MAKER KIT: one part variant and how many, derived from the assembly's bill of materials (mech's
    manufacturing report and bom cost), never typed in. route: print (made by printing) or buy (a bought part). Its
    size is the variant's own bounding box (dims_json bbox, or L x width x height, or mech's recipe bbox); with no
    size it is packed 'unknown-size' and named as a gap. packing says how it travels: in a Gridfinity bin (bin_refs:
    the shelving ShelvingBinPlacement rows holding it), loose in the box (too big for a bin), unknown-size, or as a
    child kit."""

    @treeObjectInit
    def __init__(self, name: str = '', kit_ref: str = '', variant_ref: str = '', count: int = 0, role: str = '',
                 route: str = '', material: str = '', mass_each_g: float = -1.0, size_mm_json: str = '[]',
                 size_basis: str = '', packing: str = '', access: str = '', access_basis: str = '',
                 bin_refs_json: str = '[]', cost: float = -1.0,
                 cost_stated: bool = False, currency: str = '', unpriced: str = '', print_hours: float = -1.0,
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<kit>@r<revision>|<variant>'
        self.kit_ref = kit_ref  #: '<kit>@r<revision>' (MakerKit.current_ref)
        self.variant_ref = variant_ref  #: MechPartVariant
        self.count = count
        self.role = role
        self.route = route  #: print | buy
        self.material = material
        self.mass_each_g = mass_each_g
        self.size_mm_json = size_mm_json  #: [l, w, h], largest first; [] = not known
        self.size_basis = size_basis
        self.packing = packing  #: PACKING
        self.access = access  #: ACCESS_MODES (D-kit-9)
        self.access_basis = access_basis  #: the loaded bin mass against the side-drawer limit, or why unknown
        self.bin_refs_json = bin_refs_json
        self.cost = cost
        self.cost_stated = cost_stated
        self.currency = currency
        self.unpriced = unpriced
        self.print_hours = print_hours
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
