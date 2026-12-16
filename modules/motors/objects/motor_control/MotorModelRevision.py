"""
@module motors.objects.motor_control.MotorModelRevision

Row class MotorModelRevision (task 2026-12-15: motor / controller / firmware / hardware registry;
motors/custom/control_compat.py).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorModelRevision(treeObject):
    """What it is: ONE VERSIONED MOTOR MODEL - the equation family an engine exported for a design (srm-psi-map,
    pm-dq, solenoid-psi-x, lavet-pulse, stepper-bipolar), its parameters and map domains, angle (electrical vs
    mechanical, zero, direction) and phase conventions, units, calibration and fallback modes. Controllers match
    against this, never against a motor family name."""

    @treeObjectInit
    def __init__(self, name='', display_name='', motor_ref='', model_family='', revision='', engine_ref='',
                 parameters_json='{}', tables_ref='', domain_json='{}', angle_convention='', phase_convention='',
                 units_json='{}', calibration_json='{}', fallback_modes_json='[]', evidence='simulated',
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.motor_ref = motor_ref  #: MotorDesignDefinition or campaign candidate key
        self.model_family = model_family  #: srm-psi-map | pm-dq | solenoid-psi-x | lavet-pulse | stepper-bipolar
        self.revision = revision  #: model revision tag
        self.engine_ref = engine_ref  #: engine / analysis that produced it
        self.parameters_json = parameters_json  #: R, Ld, Lq, psi_pm, pole pairs ... with units
        self.tables_ref = tables_ref  #: exported tables (maps)
        self.domain_json = domain_json  #: map domains: current, angle, speed
        self.angle_convention = angle_convention  #: electrical | mechanical, zero, positive direction
        self.phase_convention = phase_convention  #: phase order, sign
        self.units_json = units_json  #: unit per parameter
        self.calibration_json = calibration_json  #: what the bench must calibrate
        self.fallback_modes_json = fallback_modes_json  #: modes left when a sensor / map is missing
        self.evidence = evidence  #: measured | simulated | derived
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
