"""
@module mech.mech_bom_cost_selftest

mech-bom-cost (custom/bom_cost) on the cubby, both corner options (mech-parametric-assembly generator 'cubby'):
hand arithmetic on TEST FIXTURE price rows defined in this file (clearly labelled, never seeded: round numbers so
the sums can be checked by eye), then both options end to end on the SEEDED prices (supplychain.mech_parts_sourcing_
seed, read by module name like the machine rows; mech code imports nothing from supplychain).

  1  printed cost = mass x price per kg; spools rounded up; the volume = mass / density
  2  bought: count x pack price / pack amount; whole packs; an unpriced line is a named gap, the grade drops to invalid
  3  an is_estimate price grades provisional; two currencies are reported apart, never summed
  4  the print-time account: time = mass / rate; the money is unchanged by it; a missing rate is a gap (provisional);
     a device rate row (fixture) is preferred to the knob
  5  both cubby options on the seeded prices: the real totals printed

  PYTHONPATH=.:modules python3 -m mech.mech_bom_cost_selftest
"""
import contextlib
import copy
import importlib
import io
import json
import math
import os
import sys
import types

from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
SKIP = '\033[93mSKIP\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def close(a, b, tol):
    return a is not None and b is not None and abs(a - b) <= tol


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def manifest_seed_pairs(module):
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), module, 'polari-app.json')
    if not os.path.exists(path):
        return None
    ref = json.load(open(path)).get('seedPairs') or ''
    mod, _, attr = ref.partition(':')
    return list(getattr(importlib.import_module(mod), attr))


# ---- the tree (as mech_cubby_selftest: core materials, mech seeds, extrusion presets, machine rows by manifest) ----
with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from materialsScience import material_view as mv  # noqa: E402
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402

MACHINES = [manifest_seed_pairs(x) for x in ('voron', 'shopprofiles')]
m = types.SimpleNamespace(objectTables={}, idList=[])
for c, rows in CORE.objectTables.items():
    m.objectTables[c] = dict(rows)
for n, _c, rows in mech_seed_pairs():
    if n in ('AnalysisDefinition', 'SolutionDefinition', 'MechMaterialOption', 'MechPartFamily', 'DimensionSource'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
m.objectTables['MechPartVariant'] = {v['name']: types.SimpleNamespace(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
m.objectTables['MechFeature'] = {f['name']: types.SimpleNamespace(**copy.deepcopy(f)) for f in SEED_FEATURES}
with contextlib.redirect_stdout(io.StringIO()):
    if None not in MACHINES:
        for n, cls, rows in MACHINES[0] + MACHINES[1]:
            if n in ('ManufacturingCapability', 'ManufacturingLimit', 'AccessProfile', 'ToolAccess'):
                m.objectTables.setdefault(n, {}).update({r['name']: cls(**r) for r in rows})
    ops.extrusion_refresh(m)
T = m.objectTables
if None in MACHINES:
    print(f'{SKIP}: the machine modules (voron, shopprofiles) are not present: this test needs machine rows')
    sys.exit(0)


def g(row, k, d=None):
    return row.get(k, d) if isinstance(row, dict) else getattr(row, k, d)


def gen(**p):
    return quiet(call_analysis, m, 'mech-parametric-assembly', dict(generator='cubby', **p))


def run(name, **p):
    return quiet(call_analysis, m, name, p)


CUBE = gen(corner='three-way')
BRK = gen(corner='bracket')
OPTIONS = (('three-way', CUBE['assembly']), ('bracket', BRK['assembly']))


def pc(name, item, price, amount, unit, currency='USD', estimate=False, url='https://example.invalid/test-fixture'):
    """A TEST FIXTURE PriceCitation row (not a real price; never seeded)."""
    return types.SimpleNamespace(name=name, source_ref='test-fixture', item_ref=item, price=price, currency=currency,
                                 amount=amount, amount_unit=unit, observed_at='2026-11-29T00:00:00',
                                 citation_url=url, citation_note='TEST FIXTURE', is_estimate=estimate, is_prior=True)


def prices(*rows):
    m.objectTables['PriceCitation'] = {r.name: r for r in rows}


def bom(asm, **p):
    return run('mech-bom-cost', assembly=asm, profile='dustin', **p)


RHO = float(mv.value(m, 'pla', 'density')['value']) / 1000.0          # g/cm^3, read from the core
print('     pla density read from the core: %g g/cm^3' % RHO)

# ---------------------------------------------------------------------------------------------------------------------
print('== 1. printed: mass x price per kg (fixture: filament-pla 20.00 USD per 1 kg spool) ==')
prices(pc('fx-pla', 'filament-pla', 20.0, 1.0, 'kg'), pc('fx-m8', 'iso7380-1-M8x12', 10.0, 50.0, 'pcs'))
r = bom(CUBE['assembly'])
pl = [x for x in r['lines'] if x['route'] == 'print']
mass = sum(x['mass_g'] for x in pl)
check('three-way: printed cost = %.3f g x 20.00 / 1000 = %.4f USD (sum of lines %.4f)' % (
    mass, mass * 0.02, sum(x['cost'] for x in pl)),
      close(r['totals']['USD']['printed_cost'], mass * 0.02, 1e-3) and close(sum(x['cost'] for x in pl), mass * 0.02,
                                                                            1e-3), str(r.get('totals')))
check('every printed line: cost = mass_g x 20 / 1000 and volume = mass / %g' % RHO,
      all(close(x['cost'], x['mass_g'] * 0.02, 1e-3) and close(x['volume_cm3'], x['mass_g'] / RHO, 1e-3)
          for x in pl))
sp = r['totals']['USD']['spools'][0]
check('spools: ceil(%.4f kg / 1 kg) = %d x 20.00 = %.2f in the purchase cost' % (
    mass / 1000, math.ceil(mass / 1000), 20 * math.ceil(mass / 1000)),
      sp['spools'] == math.ceil(mass / 1000) and close(sp['cost'], 20.0 * math.ceil(mass / 1000), 1e-9))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. bought: pack price / pack amount; whole packs; an unpriced line is a gap ==')
m8 = next(x for x in r['lines'] if x['variant'] == 'iso7380-1-M8x12')
check('24 x M8x12 at 10.00 / 50: cost 24 x 0.20 = 4.80; packs ceil(24 / 50) = 1 -> purchase 10.00',
      m8['count'] == 24 and close(m8['cost'], 4.8, 1e-9) and m8['packs'] == 1 and close(m8['purchase_cost'], 10.0, 1e-9))
check('three-way totals: materials %.4f = printed + 4.80; purchase = %d spool(s) x 20 + 10.00; grade valid' % (
    mass * 0.02 + 4.8, math.ceil(mass / 1000)),
      close(r['totals']['USD']['materials_cost'], mass * 0.02 + 4.8, 1e-3)
      and close(r['totals']['USD']['purchase_cost'], 20 * math.ceil(mass / 1000) + 10.0, 1e-6)
      and r['grade'] == 'valid' and not r['unpriced'], str((r['grade'], r['unpriced'], r['gaps'][:3])))
prices(pc('fx-pla', 'filament-pla', 20.0, 1.0, 'kg'), pc('fx-m5', 'iso7380-1-M5x12', 5.0, 100.0, 'pcs'))
rb = bom(BRK['assembly'])
m5 = next(x for x in rb['lines'] if x['variant'] == 'iso7380-1-M5x12')
check('bracket (7.6 mm floor): 80 x M5x12 at 5.00 / 100 = 4.00; packs ceil(80 / 100) = 1 -> 5.00; the 4 floor screws '
      'are M5x16 (no fixture row: unpriced)',
      m5['count'] == 80 and close(m5['cost'], 4.0, 1e-9) and m5['packs'] == 1 and close(m5['purchase_cost'], 5.0, 1e-9)
      and 'iso7380-1-M5x16' in rb['unpriced'])
BRK4 = gen(corner='bracket', floor_thickness_mm=4)
rb4 = bom(BRK4['assembly'])
m54 = next(x for x in rb4['lines'] if x['variant'] == 'iso7380-1-M5x12')
p4 = sum(x['mass_g'] for x in rb4['lines'] if x['route'] == 'print')
pb7 = sum(x['mass_g'] for x in rb['lines'] if x['route'] == 'print')
check('the 4 mm floor (floor_thickness_mm=4): 84 x M5x12 = 4.20; printed %.2f g; the 7.6 mm floor adds (180 x 200 - 4 x '
      'pi/4 x 5.5^2) x 3.6 mm^3 x %g / 1000 g/mm^3 = %.3f g of PLA = %.4f USD at 20/kg' % (
          p4, RHO, (180 * 200 - 4 * math.pi / 4 * 5.5 ** 2) * 3.6 * RHO / 1000,
          (180 * 200 - 4 * math.pi / 4 * 5.5 ** 2) * 3.6 * RHO / 1000 * 0.02),
      m54['count'] == 84 and close(m54['cost'], 4.2, 1e-9)
      and close(pb7 - p4, (180 * 200 - 4 * math.pi / 4 * 5.5 ** 2) * 3.6 * RHO / 1000, 0.05)
      and close(rb['totals']['USD']['printed_cost'] - rb4['totals']['USD']['printed_cost'],
                (180 * 200 - 4 * math.pi / 4 * 5.5 ** 2) * 3.6 * RHO / 1000 * 0.02, 2e-3))
check('bracket: the ISO 4035 M5 nut has no price row: a named gap, the line cost is None (never 0), grade invalid',
      'iso4035-M5' in rb['unpriced'] and any('iso4035-M5' in x and 'unpriced' in x for x in rb['gaps'])
      and next(x for x in rb['lines'] if x['variant'] == 'iso4035-M5')['cost'] is None and rb['grade'] == 'invalid',
      str((rb['unpriced'], rb['grade'])))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. estimates and currencies ==')
prices(pc('fx-pla', 'filament-pla', 20.0, 1.0, 'kg'), pc('fx-m8e', 'iso7380-1-M8x12', 10.0, 50.0, 'pcs',
                                                           estimate=True))
r3 = bom(CUBE['assembly'])
check('an is_estimate screw price: every line priced, grade provisional, the line named',
      r3['grade'] == 'provisional' and not r3['unpriced'] and any('iso7380-1-M8x12' in x for x in r3['provisional']))
prices(pc('fx-pla-eur', 'filament-pla', 18.0, 1.0, 'kg', currency='EUR'), pc('fx-m8', 'iso7380-1-M8x12', 10.0, 50.0,
                                                                            'pcs'))
r4 = bom(CUBE['assembly'])
check('filament in EUR, screws in USD: two totals (EUR printed %.4f, USD 4.80), never summed; named as a gap' % (
    mass * 0.018),
      set(r4['totals']) == {'EUR', 'USD'} and close(r4['totals']['EUR']['materials_cost'], mass * 0.018, 1e-3)
      and close(r4['totals']['USD']['materials_cost'], 4.8, 1e-9) and any('currencies' in x for x in r4['gaps'])
      and r4['grade'] == 'provisional')
r5 = bom(CUBE['assembly'], currency='USD')
check('currency=USD: the EUR filament row is not used, the printed lines are unpriced gaps (no conversion)',
      r5['grade'] == 'invalid' and all(x['cost'] is None for x in r5['lines'] if x['route'] == 'print'))
r6 = bom(CUBE['assembly'], infill_fraction=0.5)
prices(pc('fx-pla', 'filament-pla', 20.0, 1.0, 'kg'), pc('fx-m8', 'iso7380-1-M8x12', 10.0, 50.0, 'pcs'))
r6 = bom(CUBE['assembly'], infill_fraction=0.5)
check('infill_fraction 0.5 (a stated knob): printed cost halves to %.4f, grade provisional' % (mass * 0.01),
      close(r6['totals']['USD']['printed_cost'], mass * 0.01, 1e-3) and r6['grade'] == 'provisional')

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. the print-time account (separate from money) ==')
check('no machine rate and no knob: the stated default 8 g/h (Dustin 2026-11-29) is used: time = %.3f g / 8 = %.4f '
      'h, every printed line at level "default", time graded provisional; the money is still computed' % (
          mass, mass / 8.0),
      close(r['print_time']['total_h'], mass / 8.0, 1e-2) and r['print_time']['grade'] == 'provisional'
      and all(x['print_time']['level'] == 'default' for x in r['lines'] if x['route'] == 'print')
      and len(r['print_time']['default_rate_lines']) == sum(1 for x in r['lines'] if x['route'] == 'print')
      and r['totals']['USD']['materials_cost'] > 0, str(r['print_time'].get('total_h')))
from mech.custom.bom_cost import time_display  # noqa: E402
td = {h: time_display(h) for h in (24.0, 24.01, 268.11, 7.5)}
check('time display (Dustin: "over 24 hours, convert the units to days"; a day = 24 h of continuous printing): 24 h -> '
      '"24 h"; 24.01 h -> 24.01 / 24 = 1.00 days; 268.11 h -> 268.11 / 24 = 11.17 days; 7.5 h stays hours',
      td[24.0]['text'] == '24 h' and td[24.0]['unit'] == 'h' and td[24.01]['unit'] == 'days'
      and td[24.01]['value'] == 1.0 and td[268.11]['text'] == '11.17 days' and td[7.5]['text'] == '7.5 h')
check('the run\'s print time is stored in hours (total_h %.4f = mass / 8) and shown as %s beside it; each line too' % (
    r['print_time']['total_h'], r['print_time']['display']['text']),
      close(r['print_time']['total_h'], mass / 8.0, 1e-2)
      and r['print_time']['display'] == time_display(r['print_time']['total_h'])
      and r['print_time']['display']['unit'] == ('days' if r['print_time']['total_h'] > 24 else 'h')
      and r['print_time']['display']['text'] in r['words']
      and all(x['print_time']['display'] == time_display(x['print_time']['hours']) or
              abs(x['print_time']['display']['value'] - time_display(x['print_time']['hours'])['value']) <= 0.01
              for x in r['lines'] if x['route'] == 'print'))
rk = bom(CUBE['assembly'], rate_g_per_h_json=json.dumps({'pla': 100.0}))
check('knob 100 g/h (TEST INPUT): time = %.3f g / 100 = %.4f h; money identical to the run without a rate' % (
    mass, mass / 100),
      close(rk['print_time']['total_h'], mass / 100.0, 1e-3) and rk['totals'] == r['totals']
      and all(x['print_time']['level'] == 'knob' for x in rk['lines'] if x['route'] == 'print'))
cap = next(x['print_time']['capability'] for x in rk['lines'] if x['route'] == 'print')
m.objectTables.setdefault('ManufacturingLimit', {})['fx-rate'] = types.SimpleNamespace(
    name='fx-rate', capability_ref=cap, group='scale', key='deposition_rate_g_per_h', kind='value', value=50.0,
    unit='g/h', material_scope='pla', condition_scope='', basis='knob', source='TEST FIXTURE', is_prior=True)
rd = bom(CUBE['assembly'], rate_g_per_h_json=json.dumps({'pla': 100.0}))
del m.objectTables['ManufacturingLimit']['fx-rate']
check('a device rate row (fixture, 50 g/h on %s) is preferred to the knob: time = mass / 50 = %.4f h' % (
    cap, mass / 50), close(rd['print_time']['total_h'], mass / 50.0, 1e-3)
      and all(x['print_time']['level'] == 'device' for x in rd['lines'] if x['route'] == 'print'))
m.objectTables['ManufacturingLimit']['fx-rate'] = types.SimpleNamespace(
    name='fx-rate', capability_ref=cap, group='scale', key='deposition_rate_g_per_h', kind='value', value=50.0,
    unit='g/h', material_scope='pla', condition_scope='', basis='knob', source='TEST FIXTURE', is_prior=True)
m.objectTables['ManufacturingLimit']['fx-rate-g'] = types.SimpleNamespace(
    name='fx-rate-g', capability_ref=cap, group='rate', key='deposition_rate_g_per_h', kind='value', value=25.0,
    unit='g/h', material_scope='', condition_scope='', basis='knob', source='TEST FIXTURE', is_prior=True)
rg = bom(CUBE['assembly'])
del m.objectTables['ManufacturingLimit']['fx-rate'], m.objectTables['ManufacturingLimit']['fx-rate-g']
check('the limit group `rate` is preferred: a rate-group row (25 g/h, any material) beside the old scale-group row (50 '
      'g/h, pla) gives time = mass / 25 = %.4f h, level device, group rate; with no row the default 8 g/h' % (mass / 25),
      close(rg['print_time']['total_h'], mass / 25.0, 1e-3)
      and all(x['print_time']['level'] == 'device' and x['print_time']['basis']['group'] == 'rate'
              for x in rg['lines'] if x['route'] == 'print'))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 5. both cubby options on the SEEDED prices ==')
seed = importlib.import_module('supplychain.mech_parts_sourcing_seed')
m.objectTables['PriceCitation'] = {c['name']: types.SimpleNamespace(**c) for c in seed.SEED_MECH_PART_CITATIONS}
for label, asm in OPTIONS:
    rr = bom(asm)
    print('     %s: %s' % (label, rr['words']))
    for x in rr['lines']:
        print('       %-44s x%3d %-6s %9s g %9s cm3  cost %s %s' % (
            x['variant'][:44], x['count'], x['route'], '%.1f' % x['mass_g'] if x['mass_g'] is not None else '-',
            '%.1f' % x['volume_cm3'] if x.get('volume_cm3') is not None else '-',
            '%.4f' % x['cost'] if x.get('cost') is not None else 'UNPRICED', x.get('currency', '')))
    for c, t in rr['totals'].items():
        print('       totals %s: materials %.2f (printed %.2f + bought %.2f), purchase %.2f; spools %s' % (
            c, t['materials_cost'], t['printed_cost'], t['bought_cost'], t['purchase_cost'],
            [(s_['spools'], s_['spool_price']) for s_ in t['spools']]))
    for c in rr['citations']:
        print('       cited: %s %s %s / %s, observed %s, estimate %s, %s' % (
            c['citation'], c['currency'], c['price'], c['amount'], c['observed_at'][:10], c['is_estimate'], c['url']))
    expect = 'provisional' if label == 'three-way' else 'invalid'
    check('%s on the seeded prices: grade %s (%s)' % (label, expect, 'the M8 screw price is an estimate' if
                                                       label == 'three-way' else 'the ISO 4035 M5 nut and the M5x16 '
                                                       'floor screw have no price'),
          rr['grade'] == expect and 'USD' in rr['totals'] and rr['totals']['USD']['printed_cost'] > 0,
          str((rr['grade'], rr['unpriced'])))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
