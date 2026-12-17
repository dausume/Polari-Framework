"""
@module motors.objects.motor_control.BoardPinBinding

Row class BoardPinBinding (task 2026-12-15: motor / controller / firmware / hardware registry;
motors/custom/control_compat.py).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BoardPinBinding(treeObject):
    """What it is: ONE BOARD / PIN BINDING - which pins and peripherals (timers, ADC units, capture, trip inputs)
    a firmware build uses on a board. A valid pin assignment is NOT a timing pass."""

    @treeObjectInit
    def __init__(self, name='', display_name='', board='', soc='', firmware_ref='', pins_json='{}',
                 adc_units_json='{}', timers_json='{}', notes_hal='', is_prior=True, provenance_id='', notes='',
                 manager=None):
        self.name = name
        self.display_name = display_name
        self.board = board
        self.soc = soc  #: HAL soc name (esp32c3, atmega328p ...)
        self.firmware_ref = firmware_ref  #: FirmwareBuildProfile
        self.pins_json = pins_json  #: role -> pin
        self.adc_units_json = adc_units_json  #: current-sense pin -> ADC unit
        self.timers_json = timers_json  #: PWM / capture pin -> timer
        self.notes_hal = notes_hal  #: HAL fit (hal.custom.isotopes) if written
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
