"""
@module waste_conversion.objects.waste.WasteConversion

Row class WasteConversion of the waste_conversion module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from waste_conversion.objects.waste._shared import ROLES, STATES


class WasteConversion(treeObject):
    """What it is: one way to turn one WasteMaterial into a product at once, and the machines needed for it.
    Related concepts: product_ref is '<chain>:<thing>' in the economic loop; machines_json lists such references;
    leaves_json lists the WasteMaterials the conversion itself gives off, which need a conversion in turn.
    How it is measured or derived: the reaction gives the most that can come out; yields are unknown unless a source is
    named. state says how well it is shown."""

    @treeObjectInit
    def __init__(self, name: str = '', waste_ref: str = '', product_ref: str = '', product_title: str = '',
                 role: str = 'preferred', reaction: str = '', waste_formula: str = '', product_formula: str = '',
                 machines_json: str = '[]', also_needs_json: str = '[]', leaves_json: str = '[]', conditions: str = '',
                 state: str = 'idea', holds_for: str = '', documents_json: str = '[]', gap: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        if role not in ROLES:
            raise ValueError("role '%s' is not one of %s" % (role, ', '.join(ROLES)))
        if state not in STATES:
            raise ValueError("state '%s' is not one of %s" % (state, ', '.join(STATES)))
        self.name = name
        self.waste_ref = waste_ref
        self.product_ref = product_ref
        self.product_title = product_title
        self.role = role
        self.reaction = reaction
        self.waste_formula = waste_formula
        self.product_formula = product_formula
        self.machines_json = machines_json
        self.also_needs_json = also_needs_json
        self.leaves_json = leaves_json
        self.conditions = conditions
        self.state = state
        self.holds_for = holds_for              #: how long the carbon or poison stays bound in the product
        self.documents_json = documents_json    #: SourceDocument names
        self.gap = gap
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
