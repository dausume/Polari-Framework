"""
@module plant_composites.plant_composites_basis

The INDEX of plant_composites rows: classes live one-per-file under objects/composite/; this file re-exports them and
names the class list (arc bpc).
"""
from plant_composites.objects.composite._shared import (ARCHITECTURES, BYPRODUCT_VERDICTS, EVIDENCE,  # noqa: F401
                                                        FEEDSTOCK_ROLES, FEEDSTOCK_STATUSES, LIMIT_STATUSES,
                                                        SETPOINT_FAMILIES, VERDICTS)
from plant_composites.objects.composite.PlantCompositeFeedstock import PlantCompositeFeedstock  # noqa: F401
from plant_composites.objects.composite.PlantCompositeBenchmark import PlantCompositeBenchmark  # noqa: F401
from plant_composites.objects.composite.PlantCompositeProcessLimit import PlantCompositeProcessLimit  # noqa: F401
from plant_composites.objects.composite.PlantCompositeByproduct import PlantCompositeByproduct  # noqa: F401
from plant_composites.objects.composite.PlantCompositeLevel import PlantCompositeLevel  # noqa: F401
from plant_composites.objects.composite.PlantCompositeLayup import PlantCompositeLayup  # noqa: F401
from plant_composites.objects.composite.PlantCompositePly import PlantCompositePly  # noqa: F401
from plant_composites.objects.composite.PlantCompositePressRun import PlantCompositePressRun  # noqa: F401
from plant_composites.objects.composite.PlantCompositeTestResult import PlantCompositeTestResult  # noqa: F401
from plant_composites.objects.composite.PlantCompositeInterface import PlantCompositeInterface  # noqa: F401

PLANT_COMPOSITES_CLASSES = [PlantCompositeFeedstock, PlantCompositeBenchmark, PlantCompositeProcessLimit,
                            PlantCompositeByproduct, PlantCompositeLevel, PlantCompositeLayup, PlantCompositePly,
                            PlantCompositePressRun, PlantCompositeTestResult, PlantCompositeInterface]
