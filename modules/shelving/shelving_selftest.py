"""
@module shelving.shelving_selftest

The shelving module (custom/shelving_records): mech's cubby / shelf-unit results kept as shelving rows.

  1  mech knows nothing of shelving: no mech file imports it, and mech's analyses run on a tree with no shelving rows
     and without the shelving package imported
  2  both cubby options (the 7.6 mm floor default) and the 600 x 300 x 800 shelf unit recorded: ShelvingDesign +
     ShelvingInterior with the numbers mech returns (a few hand-checked as in the mech selftests)
  3  the load study: ShelvingLoadCheck (hand formula), ShelvingOptionStudy + ShelvingOptionResult (options, ladder
     steps; a not-evaluated option kept with its missing value named)
  4  stowage and cost rows
  5  revisions: the same inputs do not duplicate rows; floor_thickness_mm=4 makes a new revision and the old rows stay
  6  shelving-evaluate returns the row names

Tree: as the mech selftests (core materials, mech seeds, extrusion presets, voron + shopprofiles machine rows by
manifest), plus the shelving analyses, plus the supplychain price rows read by module name.

  PYTHONPATH=.:modules python3 -m shelving.shelving_selftest
"""
import contextlib
import copy
import importlib
import io
import json
import math
import os
import re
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


G = 9.80665

# ---------------------------------------------------------------------------------------------------------------------
print('== 1. mech knows nothing of shelving ==')
mech_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'mech')
hits = []
for root, _d, files in os.walk(mech_dir):
    for f in files:
        if f.endswith('.py'):
            txt = open(os.path.join(root, f), encoding='utf-8', errors='replace').read()
            if re.search(r'^\s*(from|import)\s+shelving(\.|\s|$)', txt, re.M):
                hits.append(os.path.join(root, f))
check('no mech file imports shelving', not hits, str(hits))
probe = gen(corner='three-way')
pr = run('mech-panel-load-check', assembly=probe['assembly'], load_kg=1.0)
print('     (shelving tables %s, shelving modules loaded %s)' % (
    [k for k in T if k.startswith('Shelving')], [k for k in sys.modules if k.split('.')[0] == 'shelving']))
check('mech runs with the shelving module absent: no Shelving* table, the shelving package not imported, '
      'mech-panel-load-check evaluates (allowable %s kg)' % pr.get('allowable_udl_kg'),
      pr.get('ok') and pr.get('status') == 'evaluated' and not any(k.startswith('Shelving') for k in T)
      # running `python -m shelving.shelving_selftest` itself imports the bare package and this file; nothing else
      and not [k for k in sys.modules if k.split('.')[0] == 'shelving'
               and k not in ('shelving', 'shelving.shelving_selftest')])

from shelving.shelving_seed import shelving_seed_pairs  # noqa: E402
for n, _c, rows in shelving_seed_pairs():
    if n in ('AnalysisDefinition', 'SolutionDefinition'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
_seed = importlib.import_module('supplychain.mech_parts_sourcing_seed')
m.objectTables['PriceCitation'] = {c['name']: types.SimpleNamespace(**c) for c in _seed.SEED_MECH_PART_CITATIONS}
CAP = 'novalabs-prusa-core-one-fdm'
RHO = float(mv.value(m, 'pla', 'density')['value']) * 1e-6        # g/mm^3
E = float(mv.value(m, 'pla', 'youngsModulus', condition='printed-XY')['value']) / 1e6


def rows(cls):
    return list((T.get(cls) or {}).values())


def row(cls, name):
    return next((r for r in rows(cls) if g(r, 'name') == name), None)


def jl(r, k):
    return json.loads(g(r, k) or 'null')


# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. designs and interiors ==')
dc = run('shelving-design-record', design='cubby-three-way', generator='cubby',
         parameters_json=json.dumps(dict(corner='three-way')), profile='dustin')
db = run('shelving-design-record', design='cubby-bracket', generator='cubby',
         parameters_json=json.dumps(dict(corner='bracket')), profile='dustin')
DC, DB = row('ShelvingDesign', dc['design']), row('ShelvingDesign', db['design'])
print('     %s\n     %s' % (g(DC, 'summary'), g(DB, 'summary')))
c4 = gen(corner='three-way', floor_thickness_mm=4)
hand_c = c4['mass_g'] + 180 * 150 * 3.6 * RHO
check('three-way design row: the 7.6 mm floor default, %d instances (25 printed + 24 bought), printed mass = the 4 mm '
      'assembly %.2f g + 180 x 150 x 3.6 x rho = %.2f g (row %.2f)' % (
          g(DC, 'part_count'), c4['mass_g'], hand_c, g(DC, 'printed_mass_g')),
      jl(DC, 'parameters_json')['floor_thickness_mm'] == 7.6 and g(DC, 'part_count') == 49
      and g(DC, 'printed_count') == 25 and g(DC, 'bought_count') == 24 and close(g(DC, 'printed_mass_g'), hand_c, 0.05)
      and g(DC, 'assembly_ref').startswith('pa-cubby@') and g(DC, 'name').startswith('cubby-three-way@r'))
check('bracket design row: 285 instances, printed volume %.1f cm3 = mass / rho' % g(DB, 'printed_volume_cm3'),
      g(DB, 'part_count') == 285 and close(g(DB, 'printed_volume_cm3'), g(DB, 'printed_mass_g') / (RHO * 1e3), 0.1))
ic = row('ShelvingInterior', dc['interiors'][0])
ib = row('ShelvingInterior', db['interiors'][0])
check('three-way interior row: clear box 180 x 183 x 190 = 6.2586 L; floor well 180 x 140 x (30 - 18.8 = 11.2)',
      jl(ic, 'clear_box_json')['size'] == [180, 183, 190] and close(g(ic, 'clear_volume_l'), 6.2586, 1e-4)
      and close(jl(ic, 'floor_well_json')['size'][2], 11.2, 1e-6))
check('bracket interior row: opening 170 x (220 - 5 - 87.6 = 127.4) (the top-ring brackets as their two 5 mm legs); '
      'no floor well (empty JSON)',
      close(jl(ib, 'opening_json')['height_mm'], 127.4, 1e-6) and jl(ib, 'opening_json')['width_mm'] == 170
      and jl(ib, 'floor_well_json') == {})
ds = run('shelving-design-record', design='shelf-600', generator='shelf-unit',
         parameters_json=json.dumps(dict(tile_capability=CAP, split_capability=CAP)), profile='dustin')
DS = row('ShelvingDesign', ds['design']) if ds.get('ok') else None
check('shelf unit 600 x 300 x 800 recorded: kind shelf-unit, two ShelvingInterior rows (one per shelf space)',
      ds.get('ok') and g(DS, 'kind') == 'shelf-unit' and len(ds['interiors']) == 2
      and all(row('ShelvingInterior', x) is not None for x in ds['interiors']), str(ds.get('error')))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. load study ==')
ls = run('shelving-load-study', design_ref=dc['design'], panel='bottom', load_kg=2.0, masses_kg_json='[11.2]',
         capability=CAP)
LC, ST = row('ShelvingLoadCheck', ls['load_check']), row('ShelvingOptionStudy', ls['study'])
L7, I7 = 145.0, 180 * 7.6 ** 3 / 12
a_hand = (L7 / 200) / (5 * G * L7 ** 3 / (384 * E * I7))
print('     %s' % g(LC, 'words'))
check('ShelvingLoadCheck: 7.6 mm PLA printed-XY, L = 140 + 2 x min(3.8, 2.5) = 145, allowable by deflection = (L / '
      '200) / (5 x 1 kg x g x L^3 / (384 E I)) = %.4f kg (row %s, %s)' % (a_hand, g(LC, 'allowable_kg'),
                                                                          g(LC, 'governing')),
      close(g(LC, 'allowable_kg'), a_hand, 1e-3) and g(LC, 'governing') == 'deflection' and g(LC, 'thickness_mm') == 7.6
      and g(LC, 'grade') == 'provisional' and 'creep' in g(LC, 'gaps_json'))
res = [row('ShelvingOptionResult', x) for x in jl(ST, 'result_refs_json')]
tiers = {g(r, 'tier') for r in res}
pa6 = [r for r in res if g(r, 'material') == 'pa6-gf30']
lad = sorted((r for r in res if g(r, 'tier') == 'hybrid'), key=lambda r: g(r, 'rank'))
print('     %s' % g(ST, 'words')[:400])
for r in lad:
    print('       ladder %s: %s -> %.2f kg, governs %s; next %s' % (g(r, 'rank'), g(r, 'change'), g(r, 'allowable_kg'),
                                                                   g(r, 'governing'), g(r, 'governs_next')[:60]))
check('ShelvingOptionStudy with %d result rows in the three tiers (printed, non-printed, hybrid ladder steps); the '
      'as-generated row equals the load check' % len(res),
      tiers == {'printed', 'non-printed', 'hybrid'} and len(lad) >= 2
      and close(g(ST, 'as_generated_kg'), g(LC, 'allowable_kg'), 1e-3) and g(ST, 'rail_study_ref'))
check('pa6-gf30 options are kept as rows with status not-evaluated and the missing modulus named; rank -1',
      pa6 and all(g(r, 'status') == 'not-evaluated' and 'youngsModulus' in g(r, 'missing_json') and g(r, 'rank') == -1
                  for r in pa6))
pla = next(r for r in res if g(r, 'key') == 'pla-t7.6')
check('the PLA 7.6 mm option row carries its feedstock cost: panel %.1f g x 29.99 / 1000 = %.4f USD (row %s)' % (
    g(pla, 'panel_mass_g'), g(pla, 'panel_mass_g') * 0.02999, g(pla, 'cost')),
      close(g(pla, 'cost'), g(pla, 'panel_mass_g') * 0.02999, 1e-3) and g(pla, 'cost_grade') == 'priced')

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. stowage and cost ==')
nema = dict(name='NEMA 17 motor', l_mm=42.3, w_mm=42.3, h_mm=72.0, mass_g=350.0)
sr = run('shelving-stowage-record', design_ref=dc['design'], item_json=json.dumps(nema))
SR = row('ShelvingStowageResult', sr['row'])
check('stowage row: 32 NEMA 17 (4 x 4 x 2, as mech-stowage-count), 11.2 kg, floor pass, safe count 32; the item '
      'marked as an input', g(SR, 'count') == 32 and g(SR, 'safe_count') == 32 and g(SR, 'floor_verdict') == 'pass'
      and g(SR, 'item_is_input') is True and g(SR, 'total_mass_g') == 11200)
cr = run('shelving-cost-record', design_ref=dc['design'], profile='dustin')
CR = row('ShelvingCostResult', cr['rows'][0])
cites = jl(CR, 'citations_json')
check('cost row (USD): consumed %.2f = printed %.2f + bought %.2f; grade provisional (the screw price is an estimate); '
      'the citations named with their dates; print hours = printed mass / 8 g/h (the stated default, Dustin '
      '2026-11-29)' % (
          g(CR, 'consumed_total'), g(CR, 'printed_cost'), g(CR, 'bought_cost')),
      g(CR, 'currency') == 'USD' and close(g(CR, 'consumed_total'), g(CR, 'printed_cost') + g(CR, 'bought_cost'), 1e-3)
      and g(CR, 'grade') == 'provisional' and close(g(CR, 'print_hours'), g(CR, 'printed_mass_g') / 8.0, 1e-2)
      and {c['citation'] for c in cites} == {'prusament-pla-galaxy-black-1kg-2026-11-29',
                                             'aspen-iso7380-1-m8x12-a4-box500-2026-11-29'}
      and all(c['observed_at'].startswith('2026-11-29') for c in cites))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 5. revisions ==')
counts0 = {c: len(rows(c)) for c in T if c.startswith('Shelving')}
dc2 = run('shelving-design-record', design='cubby-three-way', generator='cubby',
          parameters_json=json.dumps(dict(corner='three-way')), profile='dustin')
ls2 = run('shelving-load-study', design_ref=dc['design'], panel='bottom', load_kg=2.0, masses_kg_json='[11.2]',
          capability=CAP)
sr2 = run('shelving-stowage-record', design_ref=dc['design'], item_json=json.dumps(nema))
counts1 = {c: len(rows(c)) for c in T if c.startswith('Shelving')}
check('re-running the design, load study and stowage with the same inputs: the same row names, no new row (%s)' % (
    counts1), counts1 == counts0 and dc2['design'] == dc['design'] and ls2['study'] == ls['study']
      and sr2['row'] == sr['row'] and all('created' not in w for w in dc2['written']))
d4 = run('shelving-design-record', design='cubby-three-way', generator='cubby',
         parameters_json=json.dumps(dict(corner='three-way', floor_thickness_mm=4)), profile='dustin')
D4 = row('ShelvingDesign', d4['design'])
revs = [r for r in rows('ShelvingDesign') if g(r, 'design') == 'cubby-three-way']
check('floor_thickness_mm=4: a new revision of cubby-three-way (sequence 2, printed mass %.2f = the 4 mm assembly), '
      'and the 7.6 mm revision and its rows remain' % g(D4, 'printed_mass_g'),
      d4['design'] != dc['design'] and len(revs) == 2 and g(D4, 'sequence') == 2
      and close(g(D4, 'printed_mass_g'), c4['mass_g'], 0.05) and row('ShelvingDesign', dc['design']) is not None
      and row('ShelvingLoadCheck', ls['load_check']) is not None)
l4 = run('shelving-load-study', design_ref=d4['design'], panel='bottom', load_kg=2.0, capability=CAP)
check('its load study is a separate row set: 4 mm, allowable %s kg (as mech-panel-load-check on the 4 mm floor)' % (
    g(row('ShelvingLoadCheck', l4['load_check']), 'allowable_kg')),
      l4['load_check'] != ls['load_check'] and close(g(row('ShelvingLoadCheck', l4['load_check']), 'allowable_kg'),
                                                     4.1695, 1e-3))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 6. shelving-evaluate ==')
ITEMS = [nema, dict(name='Arduino Uno board', l_mm=68.6, w_mm=53.4, h_mm=15.0, mass_g=25.0)]
ev = run('shelving-evaluate', design='cubby-bracket', generator='cubby', parameters_json=json.dumps(dict(corner='bracket')),
         profile='dustin', capability=CAP, items_json=json.dumps(ITEMS))
print('     %s' % (ev.get('words') or ev.get('error'))[:500])
check('shelving-evaluate on the bracket cubby returns every row name, each row present (design, interior, cost, 2 '
      'stowage, load check, study, results); the design row is the one recorded in 2 (same revision)',
      ev.get('ok') and ev['design'] == db['design'] and len(ev['rows']['stowage']) == 2
      and all(row(c, n) is not None for c, n in (
          [('ShelvingDesign', ev['rows']['design']), ('ShelvingLoadCheck', ev['rows']['load_check']),
           ('ShelvingOptionStudy', ev['rows']['option_study'])]
          + [('ShelvingInterior', x) for x in ev['rows']['interiors']]
          + [('ShelvingCostResult', x) for x in ev['rows']['cost']]
          + [('ShelvingStowageResult', x) for x in ev['rows']['stowage']]
          + [('ShelvingOptionResult', x) for x in ev['rows']['option_results']])), str(ev.get('error'))[:300])
if DS is not None:
    lsh = run('shelving-load-study', design_ref=ds['design'], panel='tile-0-00', load_kg=2.0, capability=CAP)
    if lsh.get('ok'):
        LS = row('ShelvingLoadCheck', lsh['load_check'])
        print('     shelf unit tile-0-00 (information): %s' % g(LS, 'words'))
        print('       ladder: %s' % ('ok' if lsh['ladder_ok'] else 'not run: %s' % lsh['ladder_error']))
    check('shelf-unit tile load study recorded (tile-0-00: the tiles stay as they are; information)',
          lsh.get('ok') and row('ShelvingLoadCheck', lsh['load_check']) is not None, str(lsh.get('error'))[:300])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 7. scenarios: shelving-design-for-scenario (an ordered list of the generators\' support options) ==')


def scen(**p):
    r = run('shelving-design-for-scenario', **p)
    print('     %s' % (r.get('words') or r.get('error')))
    for x in r.get('tried') or []:
        print('       %d %-8s %-26s %-9s %-10s %s %s' % (x['order'], x['tier'], x['option'], x['corner'], x['status'],
                                                       x['allowable_level_kg'], '; '.join(x['why'])[:120]))
    return r


def ribbed_I(b_, t_, n, rw, rh):
    A1, y1, A2, y2 = b_ * t_, rh + t_ / 2, n * rw * rh, rh / 2
    yc = (A1 * y1 + A2 * y2) / (A1 + A2)
    return b_ * t_ ** 3 / 12 + A1 * (y1 - yc) ** 2 + n * rw * rh ** 3 / 12 + A2 * (y2 - yc) ** 2


s20 = scen(scenario='cubby-20kg', kind='cubby', target_load_kg=20, corner='three-way', profile='dustin')
check('20 kg on the default three-way cubby: met by the first candidate, the as-generated 7.6 mm floor (%.4f kg by hand '
      '= (L/200) / (5 g L^3 / (384 E I)), L 145, I 180 x 7.6^3 / 12); ShelvingScenario points to the search; the '
      'design, cost (print hours at the stated 8 g/h default) and load-check rows recorded' % a_hand,
      s20.get('met') and len(s20['tried']) == 1 and s20['selected']['option'] == 'as generated'
      and close(s20['selected']['allowable_level_kg'], a_hand, 1e-3)
      and g(row('ShelvingScenario', 'cubby-20kg'), 'search_ref') == s20['rows']['search']
      and row('ShelvingDesign', s20['rows']['design']) is not None and s20['rows']['cost']
      and close(s20['print_hours'], g(row('ShelvingDesign', s20['rows']['design']), 'printed_mass_g') / 8.0, 1e-2)
      and row('ShelvingLoadCheck', s20['rows']['load_check']) is not None, str(s20.get('error')))
s60 = scen(scenario='cubby-60kg', kind='cubby', target_load_kg=60, corner='three-way', profile='dustin')
a_rib = (L7 / 200) / (5 * G * L7 ** 3 / (384 * E * ribbed_I(180, 7.6, 3, 4, 10)))
lc60 = row('ShelvingLoadCheck', s60['rows'].get('load_check')) if s60.get('ok') else None
check('60 kg all printed: the 7.6 mm floor (%.2f kg) fails, so the next printed option, 3 ribs 4 x 10 (room 11.2 - 1 = '
      '10.2 -> min(10, 10.2)), is generated: by hand (L/200) / (5 g L^3 / (384 E I_ribbed)) = %.3f kg >= 60; the '
      'generated design\'s own check row says %s kg' % (a_hand, a_rib, g(lc60, 'allowable_kg')),
      s60.get('met') and [x['option'] for x in s60['tried']] == ['as generated', 'ribs 3 x 4 x 10']
      and s60['tried'][0]['status'] == 'failed' and close(s60['selected']['allowable_level_kg'], a_rib, 1e-2)
      and g(lc60, 'allowable_kg') >= 60 and s60['selected']['params'].get('rib_count') == 3)
s150 = scen(scenario='cubby-150kg', kind='cubby', target_load_kg=150, corner='three-way', profile='dustin')
best = s150.get('selected') or {}
check('150 kg all printed on the three-way cubby: NOT met; every printed option tried in order (as generated, ribs 10, '
      'ribs 10.2, four-edge: invalid cube-key joints, 1 and 2 joists: refused, no room), each with why it failed; the '
      'best found is named (%s, %s kg) and recorded' % (best.get('option'), best.get('allowable_level_kg')),
      s150.get('ok') and not s150['met'] and [x['option'] for x in s150['tried']] == [
          'as generated', 'ribs 3 x 4 x 10', 'ribs 3 x 4 x 10.2', 'four-edge capture', '1 support joist',
          '2 support joists'] and all(x['why'] for x in s150['tried'])
      and best.get('option', '').startswith('ribs') and best.get('why_not_met')
      and g(row('ShelvingScenario', 'cubby-150kg'), 'status') == 'not-met'
      and 'invalid joint' in ' '.join(s150['tried'][3]['why']) and 'room under the panel' in
      ' '.join(s150['tried'][4]['why']))
s150h = scen(scenario='cubby-150kg-hybrid', kind='cubby', target_load_kg=150, corner='three-way',
             constraint='hybrid allowed', profile='dustin')
check('150 kg, hybrid allowed: the printed options fail as above, then only the governing element (the floor panel) is '
      'swapped: the first sheet in order, aluminium-6061-t6 at 7.6 mm, %s kg >= 150 (as the study\'s tier-2 row); the '
      'floor line routes procure, unpriced (named)' % (s150h.get('selected') or {}).get('allowable_level_kg'),
      s150h.get('met') and s150h['selected']['tier'] == 'hybrid'
      and s150h['selected']['params'].get('support_material') == 'aluminium-6061-t6'
      and s150h['selected']['allowable_level_kg'] >= 150
      and any(c_['unpriced'] for c_ in s150h.get('cost') or []))
if DS is not None:
    ssh = scen(scenario='shelf-10kg', kind='shelf-unit', target_load_kg=10, corner='three-way', capability=CAP,
               profile='dustin')
    sel = ssh.get('selected') or {}
    t0 = ssh['tried'][0] if ssh.get('tried') else {}
    check('shelf unit, 10 kg per level: met by the as-generated 4 mm tiles; per level = the governing tile (%s, %s kg) x '
          '%s tiles = %s kg; the shelf beams are named as not checked by the search (mech-shelf-unit-check does)' % (
              sel.get('panel'), t0.get('allowable_panel_kg'), t0.get('tiles_per_level'), sel.get('allowable_level_kg')),
          ssh.get('met') and sel.get('option') == 'as generated' and sel.get('allowable_level_kg') >= 10
          and t0.get('tiles_per_level') == 6 and abs(t0['allowable_panel_kg'] * 6 - sel['allowable_level_kg']) < 1e-3
          and any('shelf beams' in x for x in ssh['not_checked']), str(ssh.get('error')))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
