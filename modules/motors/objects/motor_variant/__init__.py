"""
@module motors.objects.motor_variant

Motor design variants (arc mrg, mrg-3v), one class per file: MotorVariantAxis, MotorVariantRun; and the constraint-defined
motor families (MotorFamilyDefinition).
"""
from motors.objects.motor_variant.MotorVariantAxis import MotorVariantAxis  # noqa: F401
from motors.objects.motor_variant.MotorVariantRun import MotorVariantRun  # noqa: F401
from motors.objects.motor_variant.MotorFamilyDefinition import MotorFamilyDefinition  # noqa: F401
from motors.objects.motor_variant.MotorGangDefinition import MotorGangDefinition  # noqa: F401
