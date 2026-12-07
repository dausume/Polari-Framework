"""
@module shelving.shelving_gridfinity_selftest

shelving-gridfinity-record (custom/shelving_gridfinity): mech's Gridfinity layout and fill kept as ShelvingGridLayout
and ShelvingBinPlacement rows.

  1  mech runs without shelving: mech-gridfinity-layout evaluates on a tree with no Shelving table and the shelving
     package not imported; no mech file imports shelving; the shelving Gridfinity code imports nothing from mech
  2  rows written for a recorded three-way cubby (the example parts are TEST INPUTS): one layout row, one placement
     row per bin, the row values equal mech's result
  3  re-running with the same inputs rewrites the same rows (no duplicate)
  4  a changed input (one more motor) makes a new revision beside the old rows; nothing deleted

  PYTHONPATH=.:modules python3 -m shelving.shelving_gridfinity_selftest
"""
import contextlib
import copy
import importlib
import io
import json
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


# ---- the tree (as shelving_selftest: core materials, mech seeds, extrusion presets, machine rows by manifest) ----
with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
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
CAP = 'novalabs-prusa-core-one-fdm'


def g(row, k, d=None):
    return row.get(k, d) if isinstance(row, dict) else getattr(row, k, d)


def run(name, **p):
    return quiet(call_analysis, m, name, p)


def rows(cls):
    return list((T.get(cls) or {}).values())


def row(cls, name):
    return next((r for r in rows(cls) if g(r, 'name') == name), None)


def jl(r, k):
    return json.loads(g(r, k) or 'null')


# ---------------------------------------------------------------------------------------------------------------------
print('== 1. mech runs without shelving ==')
here = os.path.dirname(os.path.abspath(__file__))
mech_dir = os.path.join(os.path.dirname(here), 'mech')
hits = []
for root, _d, files in os.walk(mech_dir):
    for f in files:
        if f.endswith('.py'):
            txt = open(os.path.join(root, f), encoding='utf-8', errors='replace').read()
            if re.search(r'^\s*(from|import)\s+shelving(\.|\s|$)', txt, re.M):
                hits.append(os.path.join(root, f))
check('no mech file imports shelving', not hits, str(hits))
mine = [os.path.join(here, 'custom', 'shelving_gridfinity.py'), os.path.join(here, 'shelving_gridfinity_seed.py')] + [
    os.path.join(here, 'objects', 'shelving', x + '.py') for x in ('ShelvingGridLayout', 'ShelvingBinPlacement')]
mi = [p for p in mine if re.search(r'^\s*(from|import)\s+mech(\.|\s|$)', open(p).read(), re.M)]
check('the shelving Gridfinity files import nothing from mech (it is run by analysis name)', not mi, str(mi))
probe = run('mech-gridfinity-layout', floor_json=json.dumps(dict(size_mm=[180, 140], clear_height_mm=150)),
            capability=CAP)
check('mech-gridfinity-layout evaluates with shelving absent (no Shelving* table, the shelving package not imported): '
      '%s' % probe.get('words', probe.get('error')),
      probe.get('ok') and probe['cells'] == [4, 3] and not any(k.startswith('Shelving') for k in T)
      and not [k for k in sys.modules if k.split('.')[0] == 'shelving'
               and k not in ('shelving', 'shelving.shelving_gridfinity_selftest')])

from shelving.shelving_seed import shelving_seed_pairs  # noqa: E402
_pairs = shelving_seed_pairs()
for n, _c, rws in _pairs:
    if n in ('AnalysisDefinition', 'SolutionDefinition'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rws})
_seed = importlib.import_module('supplychain.mech_parts_sourcing_seed')
m.objectTables['PriceCitation'] = {c['name']: types.SimpleNamespace(**c) for c in _seed.SEED_MECH_PART_CITATIONS}
check('shelving seed pairs: shelving-gridfinity-record and its solution appended to the one AnalysisDefinition / '
      'SolutionDefinition entry; ShelvingGridLayout and ShelvingBinPlacement as class entries',
      'shelving-gridfinity-record' in T['AnalysisDefinition'] and 'shelving-run-gridfinity-record' in
      T['SolutionDefinition'] and sum(1 for n, _c, _r in _pairs if n == 'AnalysisDefinition') == 1
      and {'ShelvingGridLayout', 'ShelvingBinPlacement'} <= {n for n, _c, _r in _pairs})

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. rows for a recorded cubby ==')
PARTS = [dict(name='NEMA 17 motor', l_mm=42.3, w_mm=42.3, h_mm=72.0, mass_g=350.0, count=6),
         dict(name='Arduino Uno board', l_mm=68.6, w_mm=53.4, h_mm=15.0, mass_g=25.0, count=10),
         dict(name='608 bearing', l_mm=22.0, w_mm=22.0, h_mm=7.0, mass_g=12.0, count=40)]
dc = run('shelving-design-record', design='cubby-three-way', generator='cubby',
         parameters_json=json.dumps(dict(corner='three-way')), profile='dustin')
check('design recorded (shelving-design-record): %s' % dc.get('design'), dc.get('ok'), str(dc.get('error')))
r1 = run('shelving-gridfinity-record', design_ref=dc['design'], capability=CAP, parts_json=json.dumps(PARTS))
print('     ' + str(r1.get('words', r1.get('error')))[:600])
GL = row('ShelvingGridLayout', (r1.get('layouts') or [''])[0])
direct = run('mech-gridfinity-fill', assembly=g(row('ShelvingDesign', dc['design']), 'assembly_ref'), capability=CAP,
             parts_json=json.dumps(PARTS))
check('one ShelvingGridLayout (space 0, well mode) named <design>:grid:0@r<rev>, values equal mech\'s own result: '
      'cells %s, height units %s, baseplate %.1f g, total %.1f g, floor %s' % (
          [g(GL, 'cells_x'), g(GL, 'cells_y')], g(GL, 'height_units'), g(GL, 'baseplate_mass_g') or -1,
          g(GL, 'total_mass_g') or -1, g(GL, 'floor_verdict')),
      r1.get('ok') and GL is not None and g(GL, 'name').startswith(dc['design'] + ':grid:0@r')
      and g(GL, 'mode') == 'well' and [g(GL, 'cells_x'), g(GL, 'cells_y')] == direct['layout']['cells']
      and g(GL, 'height_units') == direct['layout']['height_units']
      and close(g(GL, 'total_mass_g'), direct['mass']['total_g'], 1e-6)
      and g(GL, 'floor_verdict') == direct['floor']['verdict'] and jl(GL, 'parts_json')[0]['input'] is True)
refs = jl(GL, 'placement_refs_json') if GL is not None else []
PL = [row('ShelvingBinPlacement', x) for x in refs]
check('one ShelvingBinPlacement per bin placed (%d), each naming its layout, variant, cell, contents and masses' % len(PL),
      len(PL) == len(direct['bins']) and all(p is not None and g(p, 'layout_ref') == g(GL, 'name')
                                             and g(p, 'variant_ref').startswith('gen-gridfinity-bin@') for p in PL)
      and close(sum(g(p, 'bin_mass_g') for p in PL), direct['mass']['bins_g'], 1e-3))
bpj = jl(GL, 'baseplate_json') or {}
clj = bpj.get('clearance') or {}
check('the layout row keeps what the clearance is (in baseplate_json): bin to plate the standard\'s own, (42 - 41.5) / 2 '
      '= 0.25 per side at the walls and 0 on the 45 deg faces; extra allowance fit_clearance_mm 0 (none set), so the '
      'plate meets the floor edges with 0 per side; the words say so',
      clj.get('bin_to_plate_per_side_at_walls_mm') == 0.25 and clj.get('bin_to_plate_on_chamfers_mm') == 0.0
      and clj.get('extra_fit_clearance_mm') == 0 and clj.get('plate_to_floor_per_side_mm') == 0
      and 'none set' in (g(GL, 'words') or ''), str(clj))
# explicit fit_clearance_mm: 0 gives the default's row (the old numbers); 0.1 a new revision, by hand: the well 180 x 140
# keeps 4 x 3 cells and the height units, the padding 6 / 7 -> 5.9 / 6.9, the plate 180 x 140 -> 179.8 x 139.8
r0 = run('shelving-gridfinity-record', design_ref=dc['design'], capability=CAP, parts_json=json.dumps(PARTS),
         fit_clearance_mm=0)
GL0 = row('ShelvingGridLayout', (r0.get('layouts') or [''])[0])
check('fit_clearance_mm=0 given explicitly: the same numbers as the default (cells, height units, baseplate, masses; '
      'the row revision hashes the inputs as given, so it may differ: %s)' % (r0.get('layouts') or ['?'])[0],
      GL0 is not None and all(g(GL0, k) == g(GL, k) for k in ('cells_x', 'cells_y', 'height_units', 'baseplate_json',
                                                               'baseplate_mass_g', 'total_mass_g', 'stored_json')))
r01 = run('shelving-gridfinity-record', design_ref=dc['design'], capability=CAP, parts_json=json.dumps(PARTS),
          fit_clearance_mm=0.1)
GL01 = row('ShelvingGridLayout', (r01.get('layouts') or [''])[0])
bp01 = jl(GL01, 'baseplate_json') if GL01 is not None else {}
check('fit_clearance_mm=0.1 (a parameter run, not the default): a new revision; cells %s and %s height units as at 0; '
      'padding %s (was %s); plate %s (was %s)' % (
          [g(GL01, 'cells_x'), g(GL01, 'cells_y')] if GL01 is not None else '?', g(GL01, 'height_units'),
          (bp01 or {}).get('pad_mm'), bpj.get('pad_mm'), (bp01 or {}).get('outer_mm'), bpj.get('outer_mm')),
      GL01 is not None and r01['layouts'] != r1['layouts']
      and [g(GL01, 'cells_x'), g(GL01, 'cells_y')] == [g(GL, 'cells_x'), g(GL, 'cells_y')]
      and g(GL01, 'height_units') == g(GL, 'height_units')
      and all(close(a - b, 0.1, 1e-9) for a, b in zip(bpj['pad_mm'], bp01['pad_mm']))
      and all(close(a - b, 0.2, 1e-9) for a, b in zip(bpj['outer_mm'], bp01['outer_mm']))
      and bp01['clearance']['plate_to_floor_per_side_mm'] == 0.1
      and bp01['clearance']['bin_to_plate_per_side_at_walls_mm'] == 0.25)
n_layout, n_place = len(rows('ShelvingGridLayout')), len(rows('ShelvingBinPlacement'))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. the same inputs again ==')
r2 = run('shelving-gridfinity-record', design_ref=dc['design'], capability=CAP, parts_json=json.dumps(PARTS))
check('same inputs: the same row names, every write "unchanged", no new rows (%d layout, %d placement)' % (
    n_layout, n_place), r2.get('layouts') == r1.get('layouts') and len(rows('ShelvingGridLayout')) == n_layout
      and len(rows('ShelvingBinPlacement')) == n_place and all(w.endswith('(unchanged)') for w in r2['written']))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. a changed input ==')
P2 = [dict(PARTS[0], count=7)] + PARTS[1:]
r3 = run('shelving-gridfinity-record', design_ref=dc['design'], capability=CAP, parts_json=json.dumps(P2))
GL3 = row('ShelvingGridLayout', (r3.get('layouts') or [''])[0])
check('7 motors instead of 6: a new revision %s beside %s; the old layout and placement rows stay' % (
    (r3.get('layouts') or ['?'])[0].rsplit('@', 1)[-1], r1['layouts'][0].rsplit('@', 1)[-1]),
      r3.get('ok') and r3['layouts'] != r1['layouts'] and GL3 is not None and row('ShelvingGridLayout',
                                                                                  r1['layouts'][0]) is not None
      and len(rows('ShelvingGridLayout')) == n_layout + 1 and all(row('ShelvingBinPlacement', x) is not None
                                                                   for x in refs)
      and json.loads(g(GL3, 'stored_json'))['NEMA 17 motor']['asked'] == 7)

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
