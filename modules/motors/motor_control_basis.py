"""
@module motors.motor_control_basis

Task 2026-12-15: the motor / controller / firmware / hardware registry classes (one per file under
objects/motor_control/), re-exported here. Logic: motors.custom.control_compat; rows: motors.motor_control_seed.
Extends the mag-6 MotorControllerProfile (motor_drive_basis), which stays the SimpleFOC config generator.
"""
from motors.objects.motor_control.MotorModelRevision import MotorModelRevision
from motors.objects.motor_control.ControlAlgorithmDefinition import ControlAlgorithmDefinition
from motors.objects.motor_control.FirmwareBuildProfile import FirmwareBuildProfile
from motors.objects.motor_control.BoardPinBinding import BoardPinBinding
from motors.objects.motor_control.PowerStageProfile import PowerStageProfile
from motors.objects.motor_control.ValidatedOperatingEnvelope import ValidatedOperatingEnvelope
from motors.objects.motor_control.ControllerCompatibilityRun import ControllerCompatibilityRun

MOTOR_CONTROL_CLASSES = (MotorModelRevision, ControlAlgorithmDefinition, FirmwareBuildProfile, BoardPinBinding,
                         PowerStageProfile, ValidatedOperatingEnvelope, ControllerCompatibilityRun)
