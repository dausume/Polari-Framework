"""
@module thermal_schematics.thermal_schematics_basis

The INDEX of thermal_schematics rows (arc tsc): classes live one-per-file under objects/thermal/.
"""
from thermal_schematics.objects.thermal._shared import PURPOSES, ROLES, STATUSES, WINDOW_BASES  # noqa: F401
from thermal_schematics.objects.thermal.ThermalElementKind import ThermalElementKind  # noqa: F401
from thermal_schematics.objects.thermal.ThermalEnvironment import ThermalEnvironment  # noqa: F401
from thermal_schematics.objects.thermal.ThermalSchematic import ThermalSchematic  # noqa: F401
from thermal_schematics.objects.thermal.ThermalNode import ThermalNode  # noqa: F401
from thermal_schematics.objects.thermal.ThermalElement import ThermalElement  # noqa: F401
from thermal_schematics.objects.thermal.ThermalWindow import ThermalWindow  # noqa: F401
from thermal_schematics.objects.thermal.ThermalRun import ThermalRun  # noqa: F401
from thermal_schematics.objects.thermal.ThermalFinShape import ThermalFinShape  # noqa: F401
from thermal_schematics.objects.thermal.ThermalFinArray import ThermalFinArray  # noqa: F401
from thermal_schematics.objects.thermal.ThermalFinWrap import ThermalFinWrap  # noqa: F401

THERMAL_SCHEMATICS_CLASSES = [ThermalElementKind, ThermalEnvironment, ThermalSchematic, ThermalNode, ThermalElement,
                              ThermalWindow, ThermalRun, ThermalFinShape, ThermalFinArray, ThermalFinWrap]
