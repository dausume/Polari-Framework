"""
@module openmachines.objects.open_design.MachinePart

Row class MachinePart of the openmachines module (arc mpm, mpm-3).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachinePart(treeObject):
    """What it is: ONE DISTINCT PART, stored once however many machines use it: a cut from a stock section (its
    length, outline, holes), a printed body, or a purchased part known by its spec text. The name is a hash of kind +
    stock + material + cut, so identical parts collapse to one row. Every number is the BOM's own."""

    @treeObjectInit
    def __init__(self, name: str = '', kind: str = '', stock_ref: str = '', material: str = '', cut_json: str = '{}',
                 label: str = '', geometry_id: str = '', mass_each_kg: float = 0.0, drawing_ref: str = '',
                 mech_recipe_json: str = '', mech_recipe_revision: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: 'part:<hash>'
        self.kind = kind                    #: cut-stock | printed | purchased
        self.stock_ref = stock_ref          #: MachineStockSection name ('' for printed / purchased)
        self.material = material            #: as printed ('' = not stated)
        self.cut_json = cut_json            #: {"length_mm":, "holes":} | {"outline_bbox_mm": [..], ...} | {"spec":} | {"body": geometry_id} (mpm-12: one proven body shared by machines)
        self.label = label                  #: the first BOM's name for it (others in notes)
        self.geometry_id = geometry_id      #: the source CAD's geometry hash where the BOM gives one, or 'odf:<sha1[:16]>[#object]' = the OpenDesignFile row holding the proven body (mpm-12)
        self.mass_each_kg = mass_each_kg    #: as printed (0 = not stated, or printed 0.00 = under 5 g)
        self.drawing_ref = drawing_ref      #: drawing path in the source repo
        self.mech_recipe_json = mech_recipe_json  #: mpm-4: the blank's mech parametric recipe ('' = not fully stated)
        self.mech_recipe_revision = mech_recipe_revision  #: its mech revision hash: equal blanks share one
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
