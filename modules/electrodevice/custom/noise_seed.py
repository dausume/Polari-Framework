"""
@module electrodevice.custom.noise_seed

noise-0 (econ, AI-Notes/plans/NOISE_SIMULATION_PLAN.md): the noise catalogue as rows - every disturbance is a SOURCE (aggressor)
reaching a RECEIVER (victim) over a coupling MECHANISM. His words (2026-11-13): "account for signal and drive based noise that gets
applied to traces, as well as component originating noise ... record noise-recievers and susceptibility to different kinds of noise".

Every row carries `basis`: a cited document + page, or the word `unverified` (a textbook range or relationship, to be replaced by a
cite before anything is simulated from it). A row about ONE chip (`soc` set) is always cited - never `unverified`. Ranges are kept as
words, never as numbers a simulation could pick up silently.

  MECHANISMS  {key: row}   how a disturbance reaches another conductor (the physics + the layout facts it needs)
  SOURCES     [row]        what makes the disturbance, what it is driven by, which mechanisms carry it
  RECEIVERS   [row]        what misbehaves, what it is susceptible to, the margin facts, the failure it shows
"""

#: where a value comes from (his words 2026-11-13: "cited, self measured, and simulated from physics"); `unverified` = none of the three yet,
#: never used in a computation. Every row says which one its basis is.
PROVENANCES = ('cited', 'measured', 'simulated', 'unverified')

C3_TRM = 'ESP32-C3 Technical Reference Manual v1.4 (sha256 90ef8256...7423)'

MECHANISMS = {
    'capacitive-crosstalk': {
        'title': 'Capacitive (electric-field) crosstalk', 'physics': 'I = C_m * dV/dt from the aggressor into the victim node',
        'layout_facts': ('parallel length', 'spacing', 'mutual capacitance per unit length', 'victim impedance to ground'),
        'grows_with': ('fast edges', 'long parallel runs', 'close spacing', 'high-impedance victims'),
        'signature': 'a spike on the victim at each aggressor edge, same polarity as the edge', 'basis': 'unverified', 'provenance': 'unverified'},
    'inductive-crosstalk': {
        'title': 'Inductive (magnetic-field) crosstalk', 'physics': 'V = M * di/dt from a changing aggressor current loop',
        'layout_facts': ('loop areas', 'loop separation', 'mutual inductance', 'return path position'),
        'grows_with': ('large current steps', 'large loop area', 'a return path far from its signal'),
        'signature': 'a spike of the opposite sense to the current step; ringing', 'basis': 'unverified', 'provenance': 'unverified'},
    'common-impedance': {
        'title': 'Common-impedance coupling (ground bounce / rail droop)', 'physics': 'V = L_shared * di/dt + I * R_shared on a shared return or supply',
        'layout_facts': ('shared ground / supply wire length', 'contact resistance', 'number of loads on the shared path'),
        'grows_with': ('simultaneous switching outputs', 'long thin ground wires', 'springy breadboard contacts'),
        'signature': 'the local reference moves, so every signal measured against it moves together', 'basis': 'unverified', 'provenance': 'unverified'},
    'supply-ripple': {
        'title': 'Supply ripple and load-step droop', 'physics': 'the supply impedance times the load current spectrum, minus what decoupling bypasses',
        'layout_facts': ('regulator kind', 'decoupling capacitor value and distance', 'load current steps'),
        'grows_with': ('switching regulators', 'motor / LED / radio load steps', 'decoupling far from the chip'),
        'signature': 'ripple at the switching frequency and harmonics; dips at load steps', 'basis': 'unverified', 'provenance': 'unverified'},
    'reflection': {
        'title': 'Reflection / ringing on an unterminated line', 'physics': 'an impedance mismatch reflects part of each edge back and forth',
        'layout_facts': ('wire length', 'edge rise time', 'line impedance', 'termination'),
        'grows_with': ('fast edges on long wires', 'no series / end termination'),
        'signature': 'overshoot, undershoot, a second edge after the first', 'basis': 'unverified', 'provenance': 'unverified'},
    'radiated-pickup': {
        'title': 'Radiated pickup (the wire as an antenna)', 'physics': 'an external field induces a voltage along a conductor',
        'layout_facts': ('wire length', 'loop area', 'node impedance', 'nearby field sources'),
        'grows_with': ('long floating wires', 'high-impedance nodes', 'nearby radios / mains wiring'),
        'signature': 'broadband or tonal noise; 50 / 60 Hz hum', 'basis': 'unverified', 'provenance': 'unverified'},
    'contact-noise': {
        'title': 'Contact noise (intermittent / resistive contacts)', 'physics': 'a contact resistance that changes with time, vibration and current',
        'layout_facts': ('breadboard strip wear', 'lead diameter', 'number of contacts in series'),
        'grows_with': ('worn strips', 'thin component legs', 'vibration', 'oxidation'),
        'signature': 'random steps, dropouts, a change when the board is touched', 'basis': 'unverified', 'provenance': 'unverified'},
    'intrinsic': {
        'title': 'Intrinsic device noise (thermal, shot, 1/f)', 'physics': 'thermal: v_rms = sqrt(4 k T R B); shot and 1/f in semiconductors',
        'layout_facts': ('source resistance', 'bandwidth', 'gain'),
        'grows_with': ('high resistances', 'wide bandwidth', 'high gain'),
        'signature': 'a broadband floor and slow wander; matters for analog, not logic', 'basis': 'unverified', 'provenance': 'unverified'},
    'quantisation': {
        'title': 'Quantisation and aliasing in sampling', 'physics': 'an ADC resolves to 1 LSB; unfiltered content above fs/2 folds down',
        'layout_facts': ('ADC resolution', 'sample rate', 'anti-alias filter'),
        'grows_with': ('low resolution', 'no anti-alias filter', 'noisy reference'),
        'signature': 'step noise of one LSB; aliased tones', 'basis': 'unverified', 'provenance': 'unverified'},
}

SOURCES = [
    # ---- drive / signal based (what the firmware makes a pin do)
    {'name': 'gpio-push-pull-edge', 'soc': '', 'kind': 'signal', 'mechanisms': ('capacitive-crosstalk', 'common-impedance', 'reflection'),
     'character': 'one edge per transition; edge rate set by the drive strength and the load capacitance',
     'driven_by': ('drive strength', 'load capacitance', 'how many pins switch at once'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'gpio-pwm', 'soc': '', 'kind': 'signal', 'mechanisms': ('capacitive-crosstalk', 'inductive-crosstalk', 'supply-ripple', 'radiated-pickup'),
     'character': 'periodic edges at the PWM frequency and its harmonics; the load current steps with each edge',
     'driven_by': ('PWM frequency', 'duty', 'load current', 'drive strength'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'clock-output', 'soc': '', 'kind': 'signal', 'mechanisms': ('capacitive-crosstalk', 'radiated-pickup'),
     'character': 'a continuous tone at the clock frequency and its odd harmonics',
     'driven_by': ('clock frequency', 'drive strength', 'trace length'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'spi-bus', 'soc': '', 'kind': 'signal', 'mechanisms': ('capacitive-crosstalk', 'reflection'),
     'character': 'bursts of fast edges while a transfer runs', 'driven_by': ('SPI clock rate', 'wire length'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'uart-tx', 'soc': '', 'kind': 'signal', 'mechanisms': ('capacitive-crosstalk',),
     'character': 'edges at the bit rate while bytes are sent', 'driven_by': ('baud rate', 'drive strength'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'i2c-open-drain', 'soc': '', 'kind': 'signal', 'mechanisms': ('capacitive-crosstalk',),
     'character': 'fast falling edges, slow (pull-up RC) rising edges: a weak aggressor', 'driven_by': ('pull-up value', 'bus capacitance'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'adc-sample-kickback', 'soc': '', 'kind': 'signal', 'mechanisms': ('common-impedance',),
     'character': 'a charge step back onto the ADC pin each time the sample capacitor connects',
     'driven_by': ('source impedance', 'sample time', 'channel switching'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'radio-tx-burst', 'soc': '', 'kind': 'signal', 'mechanisms': ('supply-ripple', 'radiated-pickup'),
     'character': 'supply current bursts while transmitting; RF energy at the radio band',
     'driven_by': ('TX power', 'duty cycle of transmissions'), 'basis': 'unverified', 'provenance': 'unverified'},
    # ---- component originating
    {'name': 'switching-regulator', 'soc': '', 'kind': 'component', 'mechanisms': ('supply-ripple', 'radiated-pickup', 'inductive-crosstalk'),
     'character': 'ripple at the switching frequency and harmonics', 'driven_by': ('switching frequency', 'load current', 'output capacitance'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'linear-regulator', 'soc': '', 'kind': 'component', 'mechanisms': ('supply-ripple',),
     'character': 'low own noise; passes some input ripple (finite PSRR)', 'driven_by': ('input ripple', 'PSRR at that frequency'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'brushed-dc-motor', 'soc': '', 'kind': 'component', 'mechanisms': ('inductive-crosstalk', 'supply-ripple', 'radiated-pickup', 'common-impedance'),
     'character': 'commutator arcing (broadband), inrush, back-EMF spikes', 'driven_by': ('motor current', 'speed', 'suppression capacitors'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'relay-or-solenoid-coil', 'soc': '', 'kind': 'component', 'mechanisms': ('inductive-crosstalk', 'common-impedance', 'supply-ripple'),
     'character': 'a flyback spike at turn-off; contact bounce on the switched side', 'driven_by': ('coil current', 'flyback diode present'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'mechanical-button-bounce', 'soc': '', 'kind': 'component', 'mechanisms': (),
     'character': 'a burst of edges for a few to tens of milliseconds after each press / release (direct on the input; no coupling path)',
     'driven_by': ('switch construction', 'wear'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'led-switching-load', 'soc': '', 'kind': 'component', 'mechanisms': ('common-impedance', 'supply-ripple'),
     'character': 'a current step each time the LED switches or is PWM-dimmed', 'driven_by': ('LED current', 'PWM'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'usb-or-mains-supply', 'soc': '', 'kind': 'component', 'mechanisms': ('supply-ripple', 'radiated-pickup'),
     'character': 'VBUS noise and droop; 50 / 60 Hz hum from mains wiring nearby', 'driven_by': ('the host / adapter', 'cable length'), 'basis': 'unverified', 'provenance': 'unverified'},
    # ---- chip facts (cited)
    {'name': 'c3-gpio-drive-strength', 'soc': 'esp32c3', 'kind': 'signal', 'mechanisms': ('capacitive-crosstalk', 'common-impedance', 'reflection'),
     'character': 'IO_MUX_GPIOn_FUN_DRV 0-3 selects the output drive current: on GPIO2-5 / GPIO18 / GPIO19 0 ~5 mA, 1 ~20 mA, 2 ~10 mA, 3 ~40 mA; '
                  'other GPIOs 0 ~5 mA, 1 ~10 mA (the TRM lists these as approximate); a stronger drive gives faster edges into the same load',
     'driven_by': ('IO_MUX_GPIOn_FUN_DRV (a register field the HAL can set)',), 'basis': '%s section 5.12 "Drive Strength", p.174' % C3_TRM, 'provenance': 'cited'},
    {'name': 'c3-power-up-glitch', 'soc': 'esp32c3', 'kind': 'signal', 'mechanisms': (),
     'character': 'at power-up, MTCK / MTDO / GPIO10 / U0RXD show a low-level glitch (typical 5 ns) and GPIO18 a high-level glitch (typical '
                  '50000 ns): anything wired to those pins sees it before firmware runs (direct on the net; no coupling path)',
     'driven_by': ('power-up',), 'basis': '%s Table 5.12-2 "Power-Up Glitches on Pins", p.175' % C3_TRM, 'provenance': 'cited'},
]

RECEIVERS = [
    {'name': 'floating-digital-input', 'soc': '', 'input_kind': 'digital', 'susceptible_to': ('radiated-pickup', 'capacitive-crosstalk', 'contact-noise'),
     'margin': 'none: nothing holds the level', 'failure': 'random reads, phantom interrupts',
     'mitigations': ('a pull-up or pull-down', 'drive the pin'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'weak-pull-up-input', 'soc': '', 'input_kind': 'digital', 'susceptible_to': ('capacitive-crosstalk', 'common-impedance', 'radiated-pickup'),
     'margin': 'the threshold margin, recovered only as fast as the weak pull recharges the node', 'failure': 'false edges, extra button presses',
     'mitigations': ('a stronger external pull', 'an RC filter', 'firmware debounce'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'edge-interrupt-input', 'soc': '', 'input_kind': 'digital', 'susceptible_to': ('capacitive-crosstalk', 'inductive-crosstalk', 'common-impedance', 'contact-noise', 'reflection'),
     'margin': 'one crossing of the threshold is a whole event', 'failure': 'extra counts / extra interrupts (button bounce counted as presses)',
     'mitigations': ('firmware debounce (CFG_INT0_DEBOUNCE_MS)', 'hysteresis', 'an input filter', 'polling instead of edges'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'schmitt-trigger-input', 'soc': '', 'input_kind': 'digital', 'susceptible_to': ('common-impedance',),
     'margin': 'the hysteresis band: noise smaller than it is rejected', 'failure': 'only large spikes or ground shifts get through',
     'mitigations': (), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'adc-input', 'soc': '', 'input_kind': 'analog', 'susceptible_to': ('supply-ripple', 'common-impedance', 'capacitive-crosstalk', 'intrinsic', 'quantisation'),
     'margin': 'a fraction of one LSB for a stable reading', 'failure': 'wandering readings, LSB jitter, offset',
     'mitigations': ('an RC anti-alias filter', 'a low source impedance', 'averaging', 'a quiet reference'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'analog-reference', 'soc': '', 'input_kind': 'analog', 'susceptible_to': ('supply-ripple', 'common-impedance'),
     'margin': 'scales every ADC reading', 'failure': 'all ADC readings shift together', 'mitigations': ('a decoupling capacitor on the reference',), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'uart-rx', 'soc': '', 'input_kind': 'digital', 'susceptible_to': ('capacitive-crosstalk', 'common-impedance'),
     'margin': 'the start-bit edge and the sample point in each bit', 'failure': 'framing errors, wrong bytes (the twin\'s --rx-noise / --uart-ber model the result)',
     'mitigations': ('a shared ground between the two ends', 'a lower baud rate', 'short wires'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'i2c-bus', 'soc': '', 'input_kind': 'digital', 'susceptible_to': ('capacitive-crosstalk', 'common-impedance'),
     'margin': 'slow rising edges spend a long time near the threshold', 'failure': 'NACKs, a stuck bus, corrupt bytes',
     'mitigations': ('stronger pull-ups', 'a shorter bus', 'a lower bus clock'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'spi-clock-input', 'soc': '', 'input_kind': 'digital', 'susceptible_to': ('reflection', 'capacitive-crosstalk'),
     'margin': 'one extra edge is one extra bit', 'failure': 'shifted data', 'mitigations': ('series termination', 'short wires', 'a lower clock'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'crystal-oscillator-pins', 'soc': '', 'input_kind': 'analog', 'susceptible_to': ('capacitive-crosstalk',),
     'margin': 'small-signal oscillator amplitude', 'failure': 'clock jitter; at worst the oscillator stops',
     'mitigations': ('keep aggressors away', 'short crystal leads'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'reset-pin', 'soc': '', 'input_kind': 'digital', 'susceptible_to': ('capacitive-crosstalk', 'common-impedance', 'supply-ripple'),
     'margin': 'one low-going spike resets the chip', 'failure': 'random reboots', 'mitigations': ('a pull-up plus a small capacitor',), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'brown-out-detector', 'soc': '', 'input_kind': 'supply', 'susceptible_to': ('supply-ripple', 'common-impedance'),
     'margin': 'the distance between the supply and the brown-out threshold', 'failure': 'resets under load (motor start, radio TX)',
     'mitigations': ('bulk + local decoupling', 'a separate supply for loads'), 'basis': 'unverified', 'provenance': 'unverified'},
    {'name': 'analog-sensor-output', 'soc': '', 'input_kind': 'analog', 'susceptible_to': ('common-impedance', 'inductive-crosstalk', 'supply-ripple', 'radiated-pickup'),
     'margin': 'the sensor\'s own small output swing (millivolts per unit)', 'failure': 'an offset and noisy readings (TMP36 on a long lead)',
     'mitigations': ('a short lead', 'a local ground return', 'filtering'), 'basis': 'unverified', 'provenance': 'unverified'},
    # ---- chip facts (cited)
    {'name': 'c3-gpio-input-filter', 'soc': 'esp32c3', 'input_kind': 'digital', 'susceptible_to': ('capacitive-crosstalk', 'contact-noise'),
     'margin': 'with IO_MUX_GPIOn_FILTER_EN set, only input pulses longer than two clock cycles are sampled: narrower spikes are rejected',
     'failure': 'without the filter, a narrow spike reaches the GPIO matrix as a real edge',
     'mitigations': ('IO_MUX_GPIOn_FILTER_EN (a register field the HAL can set)',), 'basis': '%s section 5.4, Figure 5.4-2 "Filter Timing of GPIO Input Signals", p.162' % C3_TRM, 'provenance': 'cited'},
]
