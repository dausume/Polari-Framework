"""
@module product_safety.objects.safety.Protection

Row class Protection of the product_safety module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from product_safety.objects.safety._shared import LAYERS, NEEDED, PROTECTION_STATES


class Protection(treeObject):
    """What it is: one machine, part or method that keeps people safe from a group of dangers, or, with state 'open', a danger
    for which nothing satisfying is known.
    Related concepts: thing_ref is '<chain>:<thing>' of the economic loop, '' for a method; groups_json names groups of
    _shared.NEEDED; only_json limits it to some MaterialForms, not_json leaves some out.
    How it is measured or derived: state says how well it is known, not that it is built: none of these is built."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', layer: str = '', groups_json: str = '[]', only_json: str = '[]',
                 not_json: str = '[]', thing_ref: str = '', state: str = 'idea', rank: int = 99, first_calculation: str = '',
                 gap: str = '', documents_json: str = '[]', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        import json
        if layer not in LAYERS:
            raise ValueError("layer '%s' is not one of %s" % (layer, ', '.join(LAYERS)))
        if state not in PROTECTION_STATES:
            raise ValueError("state '%s' is not one of %s" % (state, ', '.join(PROTECTION_STATES)))
        wrong = [g for g in json.loads(groups_json or '[]') if g not in NEEDED]
        if wrong:
            raise ValueError('unknown group: %s' % ', '.join(wrong))
        self.name = name
        self.title = title
        self.layer = layer
        self.groups_json = groups_json
        self.only_json = only_json
        self.not_json = not_json
        self.thing_ref = thing_ref
        self.state = state
        self.rank = rank                            #: 1 = needed first
        self.first_calculation = first_calculation
        self.gap = gap
        self.documents_json = documents_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
