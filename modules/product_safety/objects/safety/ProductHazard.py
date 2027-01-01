"""
@module product_safety.objects.safety.ProductHazard

Row class ProductHazard of the product_safety module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from product_safety.objects.safety._shared import HELD, PATHS


class ProductHazard(treeObject):
    """What it is: one harmful agent that a finished product could hold, as the product is now designed, and the change
    that takes it out.
    Related concepts: product_ref is '<chain>:<thing>' of the economic loop, agent_ref a HazardAgent. The verdict is never
    stored: product-safety-screen derives it.
    How it is measured or derived: held and paths are judged from how the product is made and used; proven names a release
    test and stays '' until there is one."""

    @treeObjectInit
    def __init__(self, name: str = '', product_ref: str = '', agent_ref: str = '', held: str = 'open', paths_json: str = '[]',
                 change: str = '', proven: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        import json
        if held not in HELD:
            raise ValueError("held '%s' is not one of %s" % (held, ', '.join(HELD)))
        wrong = [p for p in json.loads(paths_json or '[]') if p not in PATHS]
        if wrong:
            raise ValueError('unknown path: %s' % ', '.join(wrong))
        self.name = name
        self.product_ref = product_ref
        self.agent_ref = agent_ref
        self.held = held
        self.paths_json = paths_json
        self.change = change                #: what to do so that the product passes
        self.proven = proven
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
