"""
@module motors.objects.motor_control.FirmwareBuildProfile

Row class FirmwareBuildProfile (task 2026-12-15: motor / controller / firmware / hardware registry;
motors/custom/control_compat.py).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class FirmwareBuildProfile(treeObject):
    """What it is: ONE FIRMWARE BUILD / MODE - a library at a pinned version (or our own firmware) built for a
    target, the algorithms and modes it implements, and its timing capabilities per level (chip / package, board /
    pin, firmware / bitstream)."""

    @treeObjectInit
    def __init__(self, name='', display_name='', library='', library_version='', mode='', target_soc='',
                 algorithms_json='[]', capabilities_json='{}', source='', status='documented', is_prior=True,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.library = library  #: SimpleFOC (Arduino-FOC) | polari-srm-fw | ...
        self.library_version = library_version  #: pinned version
        self.mode = mode  #: build mode, e.g. low-side current sense
        self.target_soc = target_soc  #: esp32c3 | stm32g4 | ...
        self.algorithms_json = algorithms_json  #: ControlAlgorithmDefinition names
        self.capabilities_json = capabilities_json  #: loop, PWM, ADC sync, capture, channels, trip
        self.source = source  #: where the capability claims come from
        self.status = status  #: documented | built | bench-verified
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
