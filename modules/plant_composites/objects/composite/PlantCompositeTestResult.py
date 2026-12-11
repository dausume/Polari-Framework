"""
@module plant_composites.objects.composite.PlantCompositeTestResult

Row class PlantCompositeTestResult of the plant_composites module (arc bpc, bpc-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositeTestResult(treeObject):
    """What it is:
    ONE MEASURED PROPERTY OF BOARDS FROM ONE PRESS RUN, by one test method: the specimen count, mean and standard
    deviation as measured, the conditioning, and who measured it. Results feed back to the layup (formulation) they
    came from; whether a layup meets a grade is DERIVED by the results check, never stored. A result with no method
    edition, or with fewer specimens than the method asks, is held but marked as not counting."""

    @treeObjectInit
    def __init__(self, name: str = '', press_run_ref: str = '', layup_ref: str = '', method_ref: str = '',
                 prop: str = '', value: float = 0.0, unit: str = '', specimens: int = 0, std_dev: float = 0.0,
                 conditioning: str = '', tested_on: str = '', tested_by: str = '', raw_json: str = '{}',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'result:<run>:<prop>[:<n>]'
        self.press_run_ref = press_run_ref  #: PlantCompositePressRun the boards came from
        self.layup_ref = layup_ref  #: PlantCompositeLayup (filled from the run when blank)
        self.method_ref = method_ref  #: MaterialUseStandardEdition of the test method (EN 310, EN 319, ...)
        self.prop = prop  #: RESULT_PROPS: density, mc, mor, moe, ib, ts-24h, wa-24h, face-bond
        self.value = value  #: the specimen mean, in `unit`
        self.unit = unit  #: the unit the method reports (MPa, kg/m3, %, N/mm2)
        self.specimens = specimens  #: number of specimens the mean is over (0 = not stated)
        self.std_dev = std_dev  #: sample standard deviation (0 = not stated, NOT zero spread)
        self.conditioning = conditioning  #: e.g. '20 C / 65 % RH to constant mass' (as the method requires)
        self.tested_on = tested_on
        self.tested_by = tested_by
        self.raw_json = raw_json  #: per-specimen values or a pointer to the lab sheet
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
