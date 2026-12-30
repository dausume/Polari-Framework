"""
@module motors.clock_power_data

Arc cjg (Dustin 2026-12-22): "how long they would last using the 3.5 volt batteries directly" and "these should both be
solved for using normal electronics without needing a microcontroller". The cells a clock runs from directly, and the
discrete-logic drives (crystal + counter + flip-flops + transistors, no microcontroller), every value cited to the maker
datasheet kept under ~/mech-app/incoming/clock-electronics (SOURCES.md there). A value the datasheet does not state is
-1 or a named gap, never a guess.

"3.5 V" is Dustin's knob (sol-task:clock-minute-tick-3v5 basis). The nearest primary cell is the 3.6 V lithium thionyl
chloride AA, whose stated closed-circuit range (3.0 to 3.4 V) replaces the knob's 10 % sag for the campaign corners.

@consumers motors.custom.clock_power, motors.stepper_seed (seed pairs), motors.clock_power_selftest
"""
import json

PROV = 'cjg-power'
_ER_X = {'document': 'Ultralife UHE-ER14505-X Technical Datasheet, UBM-0142 Rev C (03 Jul 2025)',
         'where': 'Technical Specifications table, page 1', 'maker': 'Ultralife', 'part': 'UHE-ER14505-X',
         'kept': 'mech-app/incoming/clock-electronics/ultralife-UHE-ER14505-X.pdf', 'fetched': '2026-12-22',
         'url': 'https://ultralifecorporation.com/wp-content/uploads/2025/12/TDS_UHE-ER14505-X.pdf'}
_ER_H = {'document': 'Ultralife UHR-ER14505-H Technical Datasheet', 'where': 'Technical Specifications table, page 1',
         'maker': 'Ultralife', 'part': 'UHR-ER14505-H',
         'kept': 'mech-app/incoming/clock-electronics/ultralife-UHR-ER14505-H.pdf', 'fetched': '2026-12-22'}


def _c(quote, where='Technical Specifications'):
    return {'kind': 'cited', 'quote': quote, 'where': where}


SEED_CLOCK_CELLS = [
    dict(name='cell:er14505-bobbin', display_name='AA lithium thionyl chloride, bobbin (Ultralife UHE-ER14505-X)',
         chemistry='Li-SOCl2', form='AA (14505)', rechargeable=False, ocv_v=3.65, ccv_low_v=3.0, ccv_high_v=3.4,
         cutoff_v=2.0, capacity_mah=2400.0, capacity_rate_ma=1.0, capacity_low_mah=1400.0,
         capacity_high_mah=2400.0, max_continuous_ma=48.0, max_pulse_ma=200.0, max_pulse_s=1.0,
         self_discharge_frac_per_year=0.01, operating_low_c=-55.0, operating_high_c=85.0, mass_g=18.0,
         source_json=json.dumps(_ER_X),
         basis_json=json.dumps({
             'ocv_v': _c('Open Circuit Voltage 3.65V'),
             'ccv': _c('Voltage CCV 3.4 to 3.0V (temperature and load dependent)'),
             'capacity_mah': _c('Nominal Capacity at 1mA 2400mAh to 2.0V @ 23°C'),
             'capacity_range': _c('Capacity Range 1400 - 2000mAh 0–60°C (temperature and load dependent)'),
             'capacity_high_mah': {'kind': 'cited', 'quote': 'the 2400 mAh nominal (1 mA, 23 °C); the stated '
                                   '0–60 °C range tops out at 2000 mAh, so 2400 holds near room temperature only'},
             'max_continuous_ma': _c('Max. Constant Discharge Current 48mA'),
             'max_pulse': _c('Pulse Capability Up to 200mA, 1.0 second pulse'),
             'self_discharge': _c('Low self-discharge rate (less than 1% after 1 year of storage at 23°C)',
                                  'Features'),
             'voltage_delay': _c('Operation at extreme ranges (temperature or current) may lead to reduced capacity '
                                 'and lower voltage readings at beginning of pulses', 'Note 2')}),
         is_prior=True, provenance_id=PROV,
         notes='Bobbin cells passivate in storage; the first pulses after a rest read low (Note 2). The clock pulses '
               'every second (Lavet) or minute (solenoid), so the passivation depth at that rate is a bench question.'),
    dict(name='cell:er14505-spiral', display_name='AA lithium thionyl chloride, spiral power cell (Ultralife '
                                                  'UHR-ER14505-H)',
         chemistry='Li-SOCl2', form='AA (14505)', rechargeable=False, ocv_v=-1.0, ccv_low_v=2.0, ccv_high_v=3.7,
         cutoff_v=2.0, capacity_mah=2000.0, capacity_rate_ma=-1.0, capacity_low_mah=-1.0, capacity_high_mah=2000.0,
         max_continuous_ma=400.0, max_pulse_ma=800.0, max_pulse_s=-1.0, self_discharge_frac_per_year=0.02,
         operating_low_c=-55.0, operating_high_c=85.0, mass_g=19.0, source_json=json.dumps(_ER_H),
         basis_json=json.dumps({
             'voltage': _c('Voltage Range 2.0 to 3.7V; Nominal Voltage 3.6V'),
             'capacity_mah': _c('Nominal Capacity 2Ah (the test rate is in a footnote not read)'),
             'max_continuous_ma': _c('Max. Continuous Discharge 400mA'),
             'max_pulse': _c('Max. Pulse Discharge Up to 800mA (life, temperature and application dependent)'),
             'self_discharge': _c('Low self-discharge rate (less than 2% after 1 year of storage at 23°C)',
                                  'Features'),
             'ccv': {'kind': 'cited', 'quote': 'the stated 2.0 to 3.7 V range; no closed-circuit range is given, so '
                     'the corners span the whole range'}}),
         is_prior=True, provenance_id=PROV,
         notes='Kept as a variant: more current headroom, less capacity, wider stated voltage range.'),
]

_HC4060 = 'onsemi MC74HC4060A datasheet (kept: onsemi-MC74HC4060A.pdf)'
_N3904 = 'onsemi 2N3903 / 2N3904 datasheet, ON CHARACTERISTICS (kept: onsemi-2N3903-2N3904.pdf)'
_P3906 = 'onsemi 2N3906 datasheet Rev 1.2.2, electrical characteristics (kept: onsemi-2N3906.pdf)'
_GAP = 'not cited: the sheet is not fetched yet (SOURCES.md gap list)'

#: the switch drop vs coil current: one NPN + one PNP in series in an H-bridge leg pair (Lavet), one NPN (solenoid),
#: each at the datasheet's forced gain of 10 (IB = IC / 10), which is what the VCE(sat) maxima are stated at
_HBRIDGE_DROP = [
    {'i_ma': 10.0, 'drop_v': 0.45, 'basis': '2N3904 VCE(sat) max 0.2 V (IC 10 mA, IB 1.0 mA) + 2N3906 0.25 V '
                                            '(IC -10 mA, IB -1.0 mA)'},
    {'i_ma': 50.0, 'drop_v': 0.70, 'basis': '2N3904 VCE(sat) max 0.3 V (IC 50 mA, IB 5.0 mA) + 2N3906 0.40 V '
                                            '(IC -50 mA, IB -5.0 mA)'}]
_LOWSIDE_DROP = [
    {'i_ma': 10.0, 'drop_v': 0.20, 'basis': '2N3904 VCE(sat) max 0.2 V (IC 10 mA, IB 1.0 mA)'},
    {'i_ma': 50.0, 'drop_v': 0.30, 'basis': '2N3904 VCE(sat) max 0.3 V (IC 50 mA, IB 5.0 mA)'}]

_TIMEBASE = {
    'part': 'MC74HC4060A', 'role': 'oscillator + 14-stage ripple counter on a 32.768 kHz watch crystal',
    'quantity': 1,
    'ratings': {'min_supply_v': {'value': 2.5, 'quote': 'The oscillator is guaranteed to function at 2.5 V minimum',
                                 'where': _HC4060 + ', Recommended Operating Conditions note'},
                'icc_quiescent_ua': {'value': 4.0, 'quote': 'ICC Maximum Quiescent Supply Current (per Package) '
                                     '6.0 V: 4 (−55 to 25 °C), 40 (≤85 °C), 160 (≤125 °C)',
                                     'where': _HC4060 + ', DC characteristics (the 6.0 V row: an upper bound at '
                                     '3.4 V)'},
                'icc_quiescent_85c_ua': {'value': 40.0, 'where': _HC4060 + ', the same row at ≤85 °C'},
                'cpd_pf': {'value': 35.0, 'quote': 'CPD Power Dissipation Capacitance (Per Package) 35 pF; '
                           'PD = CPD VCC² f + ICC VCC', 'where': _HC4060 + ', AC characteristics'},
                'out_drive_ma_at_3v': {'value': 2.4, 'quote': 'VOH 2.48 V min / VOL 0.26 V max at VCC 3.0 V, '
                                       '|Iout| ≤ 2.4 mA (Q4−Q10, Q12−Q14)', 'where': _HC4060 + ', DC '
                                       'characteristics'}}}


def _part(part, role, qty, ratings=None):
    return {'part': part, 'role': role, 'quantity': qty, 'ratings': ratings or {'all': _GAP}}


def _quiescent(extra_parts):
    return {
        'bounded_ua': {'timebase_icc_max': 4.0, 'timebase_dynamic_cpd': 'CPD x VCC x f = 35 pF x V x 32768 Hz '
                       '(3.9 uA at 3.4 V)'},
        'not_stated': ['the crystal oscillator inverter runs biased in its linear region; no datasheet line states '
                       'that bias current (a bench measurement)'] +
                      ['%s quiescent ICC: %s' % (p, _GAP) for p in extra_parts],
        'basis': 'what the fetched datasheets bound; the rest is listed and the battery life is an UPPER bound '
                 'until it is measured'}


SEED_CLOCK_DRIVERS = [
    dict(name='drv:lavet-hc-hbridge', display_name='Lavet drive: 32.768 kHz crystal, HC logic, BJT H-bridge (no '
                                                   'microcontroller)',
         clock_kind='lavet', topology='h-bridge', uses_microcontroller=False, crystal_hz=32768.0, rate_hz=1.0,
         pulse_ms=15.625, polarity='alternating',
         timing_json=json.dumps({
             'chain': ['32768 Hz crystal on the HC4060 oscillator',
                       'HC4060 Q14 = 32768 / 2^14 = 2 Hz',
                       'FF1 (74HC74 half) toggles on Q14 rising: 1 Hz; its rising edge every 1 s is the step instant',
                       'FF2 (other half) toggles on FF1 rising: 0.5 Hz, the polarity (each pulse the opposite way)',
                       'FF3 (second 74HC74) D = 1, clocked by FF1, reset by HC4060 Q10: the pulse',
                       'at FF1 rising the ripple counter has just wrapped (Q4..Q13 = 0), so Q10 = 32768 / 2^10 = 32 '
                       'Hz first rises 2^9 / 32768 s = 15.625 ms later: the pulse ends crystal-exact',
                       '74HC00: four NAND gates steer the pulse by polarity to one diagonal of the bridge'],
             'pulse_ms_derivation': '2^9 / 32768 s = 15.625 ms (Q10 half period)',
             'other_pulse_ms_available': {'Q9': 7.8125, 'Q10': 15.625, 'Q12': 62.5,
                                          'note': 'Q11 is not brought out on the HC4060'}}),
         parts_json=json.dumps([
             _TIMEBASE,
             _part('32.768 kHz watch crystal', 'timebase', 1),
             _part('crystal load capacitors + feedback / series resistors', 'oscillator network', 4),
             _part('74HC74', 'dual D flip-flop: FF1 divide-by-2, FF2 polarity', 1),
             _part('74HC74', 'FF3 the pulse latch (one half used)', 1),
             _part('74HC00', 'quad NAND: bridge steering', 1),
             _part('2N3904', 'bridge low-side NPN', 2, {'vce_sat': _HBRIDGE_DROP, 'where': _N3904}),
             _part('2N3906', 'bridge high-side PNP', 2, {'vce_sat': _HBRIDGE_DROP, 'where': _P3906}),
             _part('base resistors', 'set IB = IC / 10 at the design coil current', 4),
             _part('decoupling capacitor', 'logic supply', 1)]),
         drop_table_json=json.dumps(_HBRIDGE_DROP),
         quiescent_json=json.dumps(_quiescent(['74HC74 x2', '74HC00'])),
         base_drive_json=json.dumps({'forced_gain': 10, 'transistors_on': 2,
                                     'basis': 'the VCE(sat) maxima are stated at IB = IC / 10, so the drop table '
                                              'holds only at that base current',
                                     'logic_out_limit_ma': 2.4,
                                     'logic_out_basis': 'the HC4060A output rating at 3.0 V, applied to the 74HC00 '
                                                        'gates until their own sheet is cited'}),
         min_supply_v=2.5,
         source_json=json.dumps([_HC4060, _N3904, _P3906]),
         basis_json=json.dumps({'min_supply_v': 'the highest cited minimum of the parts (HC4060 oscillator 2.5 V); '
                                                'the 74HC74 / 74HC00 minimums are not cited yet',
                                'why_hc_not_4000': 'the 4000-series MC14060B / MC14013B are rated from 3.0 V only '
                                                   '(their datasheets), which is the cell\'s lowest stated CCV'}),
         is_prior=True, provenance_id=PROV,
         notes='The pattern of a quartz clock movement before single-chip clock ICs; no microcontroller.'),
    dict(name='drv:solenoid-hc-lowside', display_name='Solenoid minute-impulse drive: 32.768 kHz crystal, HC '
                                                      'logic, divide by 60, BJT low-side switch (no '
                                                      'microcontroller)',
         clock_kind='solenoid-impulse', topology='low-side switch', uses_microcontroller=False, crystal_hz=32768.0,
         rate_hz=1.0 / 60.0, pulse_ms=15.625, polarity='single',
         timing_json=json.dumps({
             'chain': ['32768 Hz crystal on the HC4060 oscillator; Q14 = 2 Hz',
                       'FF1 (74HC74 half) toggles on Q14: 1 Hz',
                       '74HC4040 counts FF1 rising edges; 60 = 32 + 16 + 8 + 4, so Q3.Q4.Q5.Q6 high = count 60',
                       '74HC21 (4-input AND) decodes 60: sets the pulse latch (FF2) and resets the 4040 to 0',
                       'FF2 is reset by HC4060 Q10 (15.625 ms) or Q12 (62.5 ms): the pulse length is a jumper',
                       'one 2N3904 low-side switch; a flyback diode across the coil'],
             'pulse_ms_derivation': '2^9 / 32768 s = 15.625 ms (Q10) or 2^11 / 32768 s = 62.5 ms (Q12)',
             'other_pulse_ms_available': {'Q10': 15.625, 'Q12': 62.5}}),
         parts_json=json.dumps([
             _TIMEBASE,
             _part('32.768 kHz watch crystal', 'timebase', 1),
             _part('crystal load capacitors + feedback / series resistors', 'oscillator network', 4),
             _part('74HC74', 'FF1 divide-by-2, FF2 the pulse latch', 1),
             _part('74HC4040', '12-stage counter: seconds to minutes', 1),
             _part('74HC21', 'decode 60', 1),
             _part('2N3904', 'low-side switch', 1, {'vce_sat': _LOWSIDE_DROP, 'where': _N3904}),
             _part('flyback diode (1N4148 class)', 'clamps the coil when the switch opens', 1),
             _part('base resistor', 'IB = IC / 10', 1),
             _part('decoupling capacitor', 'logic supply', 1)]),
         drop_table_json=json.dumps(_LOWSIDE_DROP),
         quiescent_json=json.dumps(_quiescent(['74HC74', '74HC4040', '74HC21'])),
         base_drive_json=json.dumps({'forced_gain': 10, 'transistors_on': 1,
                                     'basis': 'as the Lavet drive', 'logic_out_limit_ma': 2.4,
                                     'logic_out_basis': 'the HC4060A output rating at 3.0 V (the 74HC74 sheet is '
                                                        'not cited yet)'}),
         min_supply_v=2.5, source_json=json.dumps([_HC4060, _N3904]),
         basis_json=json.dumps({'min_supply_v': 'as the Lavet drive'}), is_prior=True, provenance_id=PROV,
         notes='Divide-by-60 by a counter and an AND decode, the slave-clock master pattern in discrete logic.'),
]


def _with_predrivers(row, name, display, extra_parts, n_pre, note):
    """the same drive with a pre-driver transistor per switch: the logic output then gives IB / gain (cited forced
    gain again), so a coil current the logic cannot switch directly becomes switchable; the drop is unchanged (the
    switch still saturates at IB = IC / 10)"""
    r = dict(row, name=name, display_name=display)
    parts = json.loads(row['parts_json']) + extra_parts
    r['parts_json'] = json.dumps(parts)
    b = json.loads(row['base_drive_json'])
    b.update(pre_driver_stages=1, pre_driver_basis='each switch\'s base current comes from a small transistor '
             'saturated at the same forced gain of 10 (its own VCE(sat) rows, the same datasheets), so the logic '
             'output gives IC / 100; %d pre-driver(s)' % n_pre)
    r['base_drive_json'] = json.dumps(b)
    r['notes'] = note
    return r


SEED_CLOCK_DRIVERS += [
    _with_predrivers(SEED_CLOCK_DRIVERS[0], 'drv:lavet-hc-hbridge-predriver',
                     'Lavet drive: crystal, HC logic, BJT H-bridge with pre-drivers (no microcontroller)',
                     [_part('2N3906', 'pre-driver for each low-side NPN (base current from the supply)', 2,
                            {'vce_sat': _HBRIDGE_DROP, 'where': _P3906}),
                      _part('2N3904', 'pre-driver for each high-side PNP (base current to ground)', 2,
                            {'vce_sat': _HBRIDGE_DROP, 'where': _N3904}),
                      _part('pre-driver base resistors', 'IB = IC / 10 of the pre-driver', 4)], 4,
                     'A variant row: four more small transistors let a lower-resistance (fewer-turn) coil run from '
                     'logic outputs.'),
    _with_predrivers(SEED_CLOCK_DRIVERS[1], 'drv:solenoid-hc-lowside-predriver',
                     'Solenoid minute-impulse drive: crystal, HC logic, divide by 60, BJT low-side switch with a '
                     'pre-driver (no microcontroller)',
                     [_part('2N3906', 'pre-driver: sources the switch base current from the supply', 1,
                            {'vce_sat': _HBRIDGE_DROP, 'where': _P3906}),
                      _part('pre-driver base resistor', 'IB = IC / 10 of the pre-driver', 1)], 1,
                     'A variant row: the 40 to 80 mA solenoid coils need about 4 to 8 mA of base current, more than '
                     'a logic output gives; one PNP pre-driver supplies it.'),
]
