"""
@module motors.clock_power_selftest

Selftest of the clock cells, the no-microcontroller drives and the battery-life analysis (arc cjg).
Run from polari-framework/: PYTHONPATH=.:modules python3 -m motors.clock_power_selftest
"""
import json
import sys

from motors.clock_power_data import SEED_CLOCK_CELLS, SEED_CLOCK_DRIVERS
from motors.custom import clock_power as CP

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s %s' % ('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m', label, extra if not cond else ''))


print('== cells: every value cited ==')
er = CP.cell('cell:er14505-bobbin')
b = json.loads(er['basis_json'])
check('the bobbin AA row carries the datasheet values, each with its quote (OCV 3.65, CCV 3.0-3.4, 2400 mAh at 1 mA '
      'to 2.0 V, 1400-2000 mAh over 0-60 C, 48 mA continuous, <1 %/year)',
      er['ocv_v'] == 3.65 and (er['ccv_low_v'], er['ccv_high_v']) == (3.0, 3.4) and er['capacity_mah'] == 2400
      and er['capacity_low_mah'] == 1400 and er['max_continuous_ma'] == 48 and er['self_discharge_frac_per_year']
      == 0.01 and all(v.get('quote') for v in b.values()) and json.loads(er['source_json'])['part']
      == 'UHE-ER14505-X')
check('both cell variants are rows (bobbin and spiral), none rechargeable, every source names the kept PDF',
      len(SEED_CLOCK_CELLS) == 2 and not any(c['rechargeable'] for c in SEED_CLOCK_CELLS)
      and all('clock-electronics' in json.loads(c['source_json'])['kept'] for c in SEED_CLOCK_CELLS))

print('== drives: no microcontroller, crystal-exact timing ==')
lav, sol = CP.driver('drv:lavet-hc-hbridge'), CP.driver('drv:solenoid-hc-lowside')
check('neither drive uses a microcontroller; both run from a 32.768 kHz crystal',
      not lav['uses_microcontroller'] and not sol['uses_microcontroller']
      and lav['crystal_hz'] == sol['crystal_hz'] == 32768.0)
check('the divide chain is exact: Q14 = 2 Hz, one flip-flop to 1 Hz, the pulse ends on Q10 at 2^9 / 32768 s',
      32768.0 / 2 ** 14 == 2.0 and abs(2 ** 9 / 32768.0 * 1e3 - lav['pulse_ms']) < 1e-12
      and 'Q10' in json.loads(lav['timing_json'])['pulse_ms_derivation'])
check('the solenoid drive divides by 60 with a counter and a 4-input AND (32 + 16 + 8 + 4)',
      32 + 16 + 8 + 4 == 60 and abs(sol['rate_hz'] - 1 / 60.0) < 1e-15
      and any('74HC21' in p['part'] for p in json.loads(sol['parts_json'])))
check('the drive\'s minimum supply (2.5 V, the HC4060 oscillator) sits under the cell\'s lowest stated CCV (3.0 V); '
      'the 4000-series parts (3.0 V minimum) were not used, and the reason is stated',
      lav['min_supply_v'] == 2.5 < er['ccv_low_v'] and '3.0 V' in json.loads(lav['basis_json'])['why_hc_not_4000'])

print('== switch drop, base drive, coil current ==')
check('the bridge drop is the cited VCE(sat) sum: 0.45 V at 10 mA, 0.70 V at 50 mA, linear between, held below',
      CP.drop_v(lav, 0.010) == (0.45, True) and abs(CP.drop_v(lav, 0.030)[0] - 0.575) < 1e-12
      and CP.drop_v(lav, 0.004) == (0.45, False) and CP.drop_v(lav, 0.06)[1] is False)
i, d, _ = CP.coil_current(3.0, 304.0, lav)
check('coil current solves i = (V - drop(i)) / R', abs(i - (3.0 - d) / 304.0) < 1e-12, (i, d))
check('base drive: IB = IC / 10 per conducting transistor, against the 2.4 mA a logic output gives at 3.0 V',
      CP.base_drive(lav, 0.020)['ok'] and not CP.base_drive(lav, 0.030)['ok']
      and abs(CP.base_drive(lav, 0.020)['ib_ma'] - 2.0) < 1e-12)

print('== battery life ==')
r = CP.battery_life(None, 'cell:er14505-bobbin', 'drv:lavet-hc-hbridge', 304.0)
lo = r['corners']['ccv_low']
q = lo['i_supply_a'] * lo['on_s'] * 1.0 + lo['standing_bound_ua'] * 1e-6
check('the mean current is the pulse charge (coil + bases) per second plus the bounded standing current',
      abs(lo['mean_current_ua'] - round(q * 1e6, 3)) < 1e-3 and lo['standing_bound_ua'] > 4.0)
c_ah = 1.4
check('life = C / (I x 8766 h + C s) at the maker\'s capacity range, self-discharge included',
      abs(lo['life_years']['capacity_low_mah'] - round(c_ah / (q * 8766 + c_ah * 0.01), 3)) < 2e-3)
check('the 3164-turn Lavet coil (304 ohm) passes every drive gate and the result is labelled an UPPER bound, '
      'naming the oscillator bias it omits',
      r['all_gates_pass'] and 'UPPER' in r['bound'] and any('oscillator' in u for u in r['unstated_standing']))
r1 = CP.battery_life(None, 'cell:er14505-bobbin', 'drv:lavet-hc-hbridge', 76.3)
check('a 76 ohm coil is refused: its transistors need more base current than a logic output gives',
      not r1['all_gates_pass'] and any(g['gate'].startswith('base drive') and not g['ok'] for g in r1['gates']))
check('the analysis restores blank parameters and refuses a missing coil resistance',
      not CP.clock_battery_life(None, '', '', '')['ok'] and CP.clock_battery_life(None, '', '', '304')['ok'])

print('== seeded ==')
from motors.stepper_seed import MOTORS_SEED_PAIRS  # noqa: E402
names = {p[0] for p in MOTORS_SEED_PAIRS}
an = [r for p in MOTORS_SEED_PAIRS if p[0] == 'AnalysisDefinition' for r in p[2]]
check('the cell and driver rows and the motors-clock-battery-life analysis are in the motors seed pairs',
      {'ClockCellDefinition', 'ClockDriverCircuitDefinition'} <= names
      and any(a['name'] == 'motors-clock-battery-life' for a in an))

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
