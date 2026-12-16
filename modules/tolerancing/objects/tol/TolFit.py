"""
@module tolerancing.objects.tol.TolFit

Row class TolFit of the tolerancing module (arc gdt).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolFit(treeObject):
    """What it is: ONE FIT: a hole size and a shaft size that mate, and the intended kind (clearance / transition / interference).
    The check derives the smallest and largest clearance; it is never stored."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', hole_ref: str = '', shaft_ref: str = '', intent: str = '', min_clearance_mm: str = '', max_clearance_mm: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.hole_ref = hole_ref  #: TolSizeTolerance
        self.shaft_ref = shaft_ref  #: TolSizeTolerance
        self.intent = intent  #: FIT_INTENTS
        self.min_clearance_mm = min_clearance_mm  #: optional functional requirement
        self.max_clearance_mm = max_clearance_mm  #: optional functional requirement
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
