"""
@module plant_composites.objects.composite.PlantCompositeFeedstock

Row class PlantCompositeFeedstock of the plant_composites module (arc bpc).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositeFeedstock(treeObject):
    """What it is:
    ONE PLANT FEEDSTOCK (species + plant part) for binderless boards: its role, its standing and how good the binderless
    evidence for it is (research report, 2026-12-10). 'excluded' rows stay, with the reason, so a layup naming one is
    refused with that reason (D-bpc-7: rice straw / husk). `setpoint_family` picks the press temperature limit
    (D-bpc-4: straw and grass run cooler than wood)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', plant: str = '', part: str = '', roles_json: str = '[]',
                 status: str = 'candidate', evidence: str = 'gap', setpoint_family: str = 'wood',
                 exclusion_reason: str = '', ruling: str = '', source: str = '', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'feedstock:<kebab>', e.g. 'feedstock:hemp-shiv'
        self.display_name = display_name
        self.plant = plant  #: common plant name: 'hemp', 'wheat', 'coconut'
        self.part = part  #: 'shiv', 'bast', 'straw', 'husk', 'core', 'pith-rind', 'culm', 'powder'
        self.roles_json = roles_json  #: FEEDSTOCK_ROLES it may play
        self.status = status  #: FEEDSTOCK_STATUSES
        self.evidence = evidence  #: EVIDENCE: the best binderless evidence found for it
        self.setpoint_family = setpoint_family  #: SETPOINT_FAMILIES
        self.exclusion_reason = exclusion_reason  #: stated reason when status is 'excluded'
        self.ruling = ruling  #: the ruling that set its status, e.g. 'D-bpc-7'
        self.source = source  #: where the standing comes from
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
