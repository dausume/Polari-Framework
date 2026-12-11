"""
@module plant_composites.objects.composite.PlantCompositeByproduct

Row class PlantCompositeByproduct of the plant_composites module (arc bpc).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositeByproduct(treeObject):
    """What it is:
    ONE BYPRODUCT GROUP OF THE PRESS and its closure test (D-bpc-8): (a) does our treatment chain break it down,
    (b) if it leaks does the environment break it down. A byproduct failing both may not be produced; prevention is a
    process limit (`prevented_by_json` names the limit rows), never an allowance."""

    @treeObjectInit
    def __init__(self, name: str = '', compounds: str = '', treatment: str = '', fate_if_leaked: str = '',
                 verdict: str = '', prevented_by_json: str = '[]', ruling: str = 'D-bpc-8', source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'byproduct:<kebab>'
        self.compounds = compounds
        self.treatment = treatment  #: (a) what our chain does with it
        self.fate_if_leaked = fate_if_leaked  #: (b)
        self.verdict = verdict  #: BYPRODUCT_VERDICTS
        self.prevented_by_json = prevented_by_json  #: PlantCompositeProcessLimit names that keep it from forming
        self.ruling = ruling
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
