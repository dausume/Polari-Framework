"""
@module motors.objects.motor_control.ValidatedOperatingEnvelope

Row class ValidatedOperatingEnvelope (task 2026-12-15: motor / controller / firmware / hardware registry;
motors/custom/control_compat.py).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ValidatedOperatingEnvelope(treeObject):
    """What it is: ONE VALIDATED ENVELOPE - the speed / torque / current / voltage / temperature region where a
    model + algorithm + build + binding + stage combination was shown to work, and how (measured or simulated).
    Compatibility is claimed only inside it."""

    @treeObjectInit
    def __init__(self, name='', display_name='', model_ref='', algorithm_ref='', firmware_ref='', binding_ref='',
                 stage_ref='', envelope_json='{}', evidence='simulated', status='unverified', is_prior=True,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.model_ref = model_ref
        self.algorithm_ref = algorithm_ref
        self.firmware_ref = firmware_ref
        self.binding_ref = binding_ref
        self.stage_ref = stage_ref
        self.envelope_json = envelope_json  #: ranges
        self.evidence = evidence  #: measured | simulated
        self.status = status  #: compatible | derated | unverified | incompatible
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
