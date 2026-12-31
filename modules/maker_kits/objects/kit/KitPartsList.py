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
    def __init__(self, name='', display_name='', parts_json='[]', product_json='{}', order_json='[]', order_basis='', left_out_json='[]', source='', licence='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: JSON [{name, size_mm: [a, b, c], g: weight of one, count, need: flat | long | body | board | small (blank = from the size), sections: {section: count}, mass_basis}]
        self.parts_json = parts_json
        #: JSON {name, size_mm: [wide, deep, high], basis}: the finished thing, for the bench it is put together on
        self.product_json = product_json
        #: JSON [section, ...] in the order they are built: the order in which drawers are opened
        self.order_json = order_json
        self.order_basis = order_basis
        #: JSON [text]: what the list does not hold
        self.left_out_json = left_out_json
        self.source = source
        self.licence = licence
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
