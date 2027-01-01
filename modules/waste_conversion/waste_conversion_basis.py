"""
@module waste_conversion.waste_conversion_basis

The INDEX of waste_conversion rows: classes live one per file under objects/waste/.
"""
from waste_conversion.objects.waste._shared import FORMS, HARMS, ROLES, STATES  # noqa: F401
from waste_conversion.objects.waste.WasteConversion import WasteConversion  # noqa: F401
from waste_conversion.objects.waste.WasteMaterial import WasteMaterial  # noqa: F401
from waste_conversion.objects.waste.WasteSource import WasteSource  # noqa: F401

WASTE_CONVERSION_CLASSES = [WasteMaterial, WasteSource, WasteConversion]
