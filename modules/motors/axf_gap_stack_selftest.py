"""
@module motors.axf_gap_stack_selftest

arc gdt, gdt-4: the axial-flux air gap from a tolerance stack (motors-axf-gap-stack). The seeded v1909 gap pair, per
manufacturing level: worst case and RSS gap ranges as the stack arithmetic gives them, holding torque bands that
bracket the nominal and narrow from worst case to RSS, an undetermined level with no band, a stack that disagrees
with the design failing, and a stack whose worst case closes the gap failing.

Run: PYTHONPATH=.:modules python3 -m motors.axf_gap_stack_selftest
"""
import json
import math
import sys
from types import SimpleNamespace as NS

from motors.axial_flux_selftest import _mgr
from motors.custom.axf_gap_stack import axf_gap_stack
from motors.custom.axf_levels import level_bands

R = []


def check(name, ok, detail=''):
    R.append(bool(ok))
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  [%s]' % (detail,)) if not ok and detail else ''))


m = _mgr()
r = axf_gap_stack(m)
lv = {x['level']: x for x in r['levels']}
fdm, resin, bladed = lv['P1-fdm'], lv['P1-resin'], lv['P2-bladed-fdm']
wc, rs = fdm['methods']['worst-case'], fdm['methods']['rss']
check('FDM worst case: both links at 0.20 mm -> sum 2.0 +/- 0.4, each gap 0.80 .. 1.20 mm',
      wc['gap_range_mm'] == [0.8, 1.2], wc['gap_range_mm'])
h = 0.2 * math.sqrt(2) / 2
check('FDM RSS: each gap 1 +/- 0.2 sqrt(2) / 2 = +/- %.4f mm' % h,
      abs(rs['gap_range_mm'][0] - (1 - h)) < 1e-4 and abs(rs['gap_range_mm'][1] - (1 + h)) < 1e-4, rs['gap_range_mm'])
ht_w, ht_r = wc['band']['holding_torque_nm'], rs['band']['holding_torque_nm']
check('the torque band brackets the nominal (%.4g .. %.4g N*m)' % (ht_w['min'], ht_w['max']),
      ht_w['min'] < ht_w['nominal'] < ht_w['max'])
check('RSS is narrower than worst case (%s %% < %s %%)' % (ht_r['spread_pct'], ht_w['spread_pct']),
      ht_r['spread_pct'] < ht_w['spread_pct'])
lb = {x['level']: x for x in level_bands(m, 'axf-v1909-n50-2ph', ['P1-resin'])['levels']}
check('two links, halved, worst case = the single tolerance on each gap: resin band equals level-bands (%s %%)' %
      lb['P1-resin']['band']['holding_torque_nm']['spread_pct'],
      resin['methods']['worst-case']['band']['holding_torque_nm'] == lb['P1-resin']['band']['holding_torque_nm'])
check('an undetermined level (bladed FDM) gives no band and says why', bladed['verdict'] == 'unknown'
      and 'undetermined' in bladed['why'] and 'methods' not in bladed)
check('the link sources name the level\'s limit', all('P1-fdm' in s for s in fdm['link_sources']))
check('the assumptions are stated', len(r['assumptions']) == 4)


def stack_mgr(links):
    mm = _mgr()
    mm.objectTables['TolStack'] = {'s': NS(name='s', links_json=json.dumps(links), method='worst-case',
                                           requirement_min_mm='', requirement_max_mm='', from_datum_ref='')}
    return mm


bad = axf_gap_stack(stack_mgr([{'sign': 1, 'nominal_mm': 8.0, 'plus_mm': 0.1, 'minus_mm': 0.1},
                               {'sign': -1, 'nominal_mm': 6.4, 'plus_mm': 0.1, 'minus_mm': 0.1}]), stack='s',
                    levels='P1-resin')
check('a stack that closes on 1.6 mm when the design has 2 x 1.0 fails', bad['levels'][0]['verdict'] == 'fails'
      and '2 x 1.0000' in bad['levels'][0]['why'])
rub = axf_gap_stack(stack_mgr([{'sign': 1, 'nominal_mm': 8.4, 'plus_mm': 1.2, 'minus_mm': 1.2},
                               {'sign': -1, 'nominal_mm': 6.4, 'plus_mm': 1.2, 'minus_mm': 1.2}]), stack='s',
                    levels='P1-resin')
row = rub['levels'][0]
check('a worst case that closes the gap fails (rub), RSS still says its range', row['verdict'] == 'fails'
      and row['methods']['worst-case']['gap_closes'] and not row['methods']['rss']['gap_closes'])
check('no such stack: unknown', axf_gap_stack(m, stack='nope').get('verdict') == 'unknown')

print('%d/%d checks passed' % (sum(R), len(R)))
sys.exit(0 if all(R) else 1)
