"""
@module product_safety.product_safety_basis

The INDEX of product_safety rows: classes live one per file under objects/safety/.
"""
from product_safety.objects.safety._shared import (CONTROLS, GROUPS, HELD, LEVELS, PATHS, ROUTES, STANDINGS,  # noqa: F401
                                                   size_class)
from product_safety.objects.safety.HazardAgent import HazardAgent  # noqa: F401
from product_safety.objects.safety.MakingHazard import MakingHazard  # noqa: F401
from product_safety.objects.safety.MaterialForm import MaterialForm  # noqa: F401
from product_safety.objects.safety.MaterialRisk import MaterialRisk  # noqa: F401
from product_safety.objects.safety.Protection import Protection  # noqa: F401
from product_safety.objects.safety.ProductHazard import ProductHazard  # noqa: F401

PRODUCT_SAFETY_CLASSES = [HazardAgent, ProductHazard, MakingHazard, MaterialForm, MaterialRisk, Protection]
