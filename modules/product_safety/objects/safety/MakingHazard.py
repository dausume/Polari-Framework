"""
@module product_safety.objects.safety.MakingHazard

Row class MakingHazard of the product_safety module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from product_safety.objects.safety._shared import CONTROLS


class MakingHazard(treeObject):
    """What it is: one harmful agent set free while something is made, and how people are kept away from it.
    Related concepts: maker_ref is '<chain>:<thing>' of the economic loop, agent_ref a HazardAgent.
    How it is measured or derived: control says what the plan demands, not what has been built; cleaning, filling and
    repair are named in by_hand because automation alone does not cover them."""

    @treeObjectInit
    def __init__(self, name: str = '', maker_ref: str = '', agent_ref: str = '', step: str = '',
                 control: str = 'automated and enclosed', by_hand: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        if control not in CONTROLS:
            raise ValueError("control '%s' is not one of %s" % (control, ', '.join(CONTROLS)))
        self.name = name
        self.maker_ref = maker_ref
        self.agent_ref = agent_ref
        self.step = step
        self.control = control
        self.by_hand = by_hand
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
