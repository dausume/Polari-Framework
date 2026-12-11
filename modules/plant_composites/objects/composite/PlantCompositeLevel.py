"""
@module plant_composites.objects.composite.PlantCompositeLevel

Row class PlantCompositeLevel of the plant_composites module (arc bpc).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositeLevel(treeObject):
    """What it is:
    ONE MICROFACTORY CAPABILITY LEVEL (plan §11, L0..L6) with the research verdict on it and what must be true
    before it is relied on. `validated` stays False until a qualified press run and test set exist for it."""

    @treeObjectInit
    def __init__(self, name: str = '', level: int = 0, title: str = '', description: str = '',
                 research_verdict: str = '', gate: str = '', equipment: str = '', validated: bool = False,
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'level:L<n>'
        self.level = level
        self.title = title
        self.description = description
        self.research_verdict = research_verdict  #: what the 2026-12-10 research says about it
        self.gate = gate  #: what must be shown before relying on it
        self.equipment = equipment  #: equipment class it needs
        self.validated = validated
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
