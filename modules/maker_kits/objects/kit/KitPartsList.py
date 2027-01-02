"""
@module maker_kits.objects.kit.KitPartsList

Row class KitPartsList of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitPartsList(treeObject):
    """THE PARTS OF ONE PRODUCT AS STORAGE SEES THEM: outer size, weight and number of every kind, and the section of the product it belongs to. Any list will do: read from CAD,
    typed, or made by a generator. kit-storage-search turns it into drawers and part kits. A size or weight not known is left out and said in left_out, never guessed; an assumed one
    says so in mass_basis."""

    @treeObjectInit
    def __init__(self, name='', display_name='', parts_json='[]', product_json='{}', order_json='[]', order_basis='', left_out_json='[]', shapes_json='{}', turning_json='{}', source='', licence='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: JSON [{name, size_mm: [a, b, c], g: weight of one, count, need: flat | long | body | board | small (blank = from the size), sections: {section: count}, mass_basis,
        #: screw: {shank_mm, head_mm, long_mm} where it is one}]
        #: and what it is made of, from which g follows (custom.part_weight): material (a core material), volume_mm3, print {walls, top_bottom, infill_pct, layer_mm, laid_mm3, by}, material_from: maker | ours | typical,
        #: weight_from: material, or for a bought unit nobody opens maker | like | rows | estimate with weight_says
        self.parts_json = parts_json
        #: JSON {name, size_mm: [wide, deep, high], basis}: the finished thing, for the bench it is put together on
        self.product_json = product_json
        #: JSON [section, ...] in the order they are built: the order in which drawers are opened
        self.order_json = order_json
        self.order_basis = order_basis
        #: JSON [text]: what the list does not hold
        self.left_out_json = left_out_json
        #: JSON {licence, made, jaw_wide_mm, shapes: [{name, size_mm, high_mm, outline_mm, middle_high_mm, tips_at_deg, grips: [{opens_mm, along_deg, touch_mm}]}]}: how a part lies at rest, what it looks
        #: like from above and where a jaw closes on it. Its licence is its own: shapes read from a CAD keep that CAD's
        self.shapes_json = shapes_json
        #: JSON {turns: [{before: section, from, to, turns_deg, about, kg, middle_from_frame_middle_mm, torque_nm}], axis_from_frame_middle_mm, grip, basis}: how often the half-made product is turned over while it is built; empty = not known
        self.turning_json = turning_json
        self.source = source
        self.licence = licence
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
