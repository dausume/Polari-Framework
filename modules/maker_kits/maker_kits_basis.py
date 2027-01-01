"""
@module maker_kits.maker_kits_basis

The INDEX of maker_kits rows (arc kit-1): classes live one-per-file under objects/kit/.
"""
from maker_kits.objects.kit._shared import DESTINATIONS, PACKING, STATUSES  # noqa: F401
from maker_kits.objects.kit.MakerKit import MakerKit  # noqa: F401
from maker_kits.objects.kit.MakerKitLine import MakerKitLine  # noqa: F401
from maker_kits.objects.kit.MakerKitContainerPart import MakerKitContainerPart  # noqa: F401

from maker_kits.objects.kit.KitHandler import KitHandler  # noqa: F401
from maker_kits.objects.kit.KitGripOption import KitGripOption  # noqa: F401
from maker_kits.objects.kit.KitSharedFeature import KitSharedFeature  # noqa: F401
from maker_kits.objects.kit.KitPartsList import KitPartsList  # noqa: F401
from maker_kits.objects.kit.KitSheetMaterial import KitSheetMaterial  # noqa: F401
from maker_kits.objects.kit.KitBenchArm import KitBenchArm  # noqa: F401
from maker_kits.objects.kit.KitArmCarriage import KitArmCarriage  # noqa: F401
from maker_kits.objects.kit.KitStorageDesign import KitStorageDesign  # noqa: F401
from maker_kits.objects.kit.KitStoragePlace import KitStoragePlace  # noqa: F401
from maker_kits.objects.kit.KitTrayLoad import KitTrayLoad  # noqa: F401
from maker_kits.objects.kit.KitTrayPlace import KitTrayPlace  # noqa: F401
from maker_kits.objects.kit.KitStorageKnobs import KitStorageKnobs  # noqa: F401

MAKER_KITS_CLASSES = [MakerKit, MakerKitLine, MakerKitContainerPart, KitHandler, KitGripOption, KitSharedFeature, KitPartsList, KitStorageKnobs, KitStorageDesign, KitStoragePlace, KitSheetMaterial, KitBenchArm, KitArmCarriage, KitTrayPlace, KitTrayLoad]
