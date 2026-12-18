"""
@module buildings.buildings_basis

The INDEX of buildings rows (arc bld): classes live one per file under objects/building/.

@consumers buildings.buildings_seed, buildings_homes, polariServer
"""
from buildings.objects.building import (  # noqa: F401
    Building, BuildingCodeValue, BuildingCostLine, BuildingOrder, BuildingOrderLine, BuildingProduct, BuildingSource, BuildingStandardSize,
    BuildingSystem,
)

BUILDINGS_CLASSES = [Building, BuildingSystem, BuildingOrder, BuildingOrderLine, BuildingCostLine, BuildingSource,
                     BuildingStandardSize, BuildingProduct, BuildingCodeValue]
