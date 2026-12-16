"""
@module motors.objects.motor_control.ControlAlgorithmDefinition

Row class ControlAlgorithmDefinition (task 2026-12-15: motor / controller / firmware / hardware registry;
motors/custom/control_compat.py).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlAlgorithmDefinition(treeObject):
    """What it is: ONE VERSIONED CONTROL ALGORITHM - what it computes and what it needs: model family and
    parameters, sensors, feedback, waveform, power-stage capability, and the workload quantities its timing
    requirement is derived from. A library mode is a FirmwareBuildProfile, not an algorithm."""

    @treeObjectInit
    def __init__(self, name='', display_name='', algorithm='', version='', model_families_json='[]',
                 needs_parameters_json='[]', needs_sensors_json='[]', needs_stage_json='{}', waveform='',
                 torque_credit='', timing_basis='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.algorithm = algorithm  #: foc-voltage | foc-estimated-current | foc-current | step-dir-chopper | ...
        self.version = version
        self.model_families_json = model_families_json  #: model families it can drive
        self.needs_parameters_json = needs_parameters_json  #: model parameters it must be given
        self.needs_sensors_json = needs_sensors_json  #: angle / position / current sensing
        self.needs_stage_json = needs_stage_json  #: topology, voltage states, current sense
        self.waveform = waveform  #: sinusoidal | unipolar-pulsed | step | pulse
        self.torque_credit = torque_credit  #: measured | modelled | none
        self.timing_basis = timing_basis  #: workload quantities that set its timing
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
