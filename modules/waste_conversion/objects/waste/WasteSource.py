"""
@module waste_conversion.objects.waste.WasteSource

Row class WasteSource of the waste_conversion module.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class WasteSource(treeObject):
    """What it is: one process that gives off one WasteMaterial.
    Related concepts: maker_ref is '<chain>:<thing>' in the economic loop, the thing being made; waste_ref a
    WasteMaterial.
    How it is measured or derived: when reaction is given, kg of waste per kg of product follow from it
    (custom/reactions), for full conversion; real amounts are not known. Without a reaction the amount is unknown, never
    zero."""

    @treeObjectInit
    def __init__(self, name: str = '', maker_ref: str = '', process: str = '', waste_ref: str = '', reaction: str = '',
                 product_formula: str = '', waste_formula: str = '', temperature_c: str = '', rhythm: str = '',
                 basis: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.maker_ref = maker_ref
        self.process = process
        self.waste_ref = waste_ref
        self.reaction = reaction                #: balanced, 'Cr2O3 + 3 C -> 2 Cr + 3 CO'; '' = amount unknown
        self.product_formula = product_formula
        self.waste_formula = waste_formula
        self.temperature_c = temperature_c
        self.rhythm = rhythm                    #: batch / steady: decides whether a gas holder is needed
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
