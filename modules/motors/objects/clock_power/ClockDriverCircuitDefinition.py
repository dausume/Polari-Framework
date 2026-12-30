"""
@module motors.objects.clock_power.ClockDriverCircuitDefinition
Row class ClockDriverCircuitDefinition of the motors module: one class per file. The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ClockDriverCircuitDefinition(treeObject):
    """The drive electronics of a clock, from ordinary discrete logic and transistors with NO microcontroller (Dustin
    2026-12-22). A 32.768 kHz watch crystal on a 14-stage oscillator / ripple counter, flip-flops for the last
    divide and the polarity, the pulse width taken from a counter stage (so it is crystal-exact), and a transistor
    stage into the coil. Everything the battery and supply calculations need is stated here with its basis:

      timing_json      the divide chain: which stage sets the rate and which ends the pulse, and the arithmetic
      parts_json       every component with its role, quantity, and the cited ratings used (datasheet, table)
      drop_table_json  the switch voltage drop vs coil current (the transistors' saturation voltages, cited points)
      quiescent_json   the standing current: what the datasheets bound, and what they do NOT state (named gaps)
      base_drive_json  the base current each conducting transistor takes (forced gain), and whether a logic output
                       can supply it

    uses_microcontroller is False by construction for these rows; a microcontroller drive would be a different row."""

    @treeObjectInit
    def __init__(self, name='', display_name='', clock_kind='', topology='', uses_microcontroller=False,
                 crystal_hz=-1.0, rate_hz=-1.0, pulse_ms=-1.0, polarity='', timing_json='{}', parts_json='[]',
                 drop_table_json='[]', quiescent_json='{}', base_drive_json='{}', min_supply_v=-1.0,
                 source_json='[]', basis_json='{}', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: lavet | solenoid-impulse
        self.clock_kind = clock_kind
        #: h-bridge (alternating) | low-side switch (one direction)
        self.topology = topology
        self.uses_microcontroller = uses_microcontroller
        self.crystal_hz = crystal_hz
        #: pulses per second
        self.rate_hz = rate_hz
        #: the pulse length the counter stage gives, ms
        self.pulse_ms = pulse_ms
        #: alternating | single
        self.polarity = polarity
        self.timing_json = timing_json
        self.parts_json = parts_json
        self.drop_table_json = drop_table_json
        self.quiescent_json = quiescent_json
        self.base_drive_json = base_drive_json
        #: the lowest supply every part is rated to run at, V (the highest of the parts' minimums)
        self.min_supply_v = min_supply_v
        self.source_json = source_json
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
