"""
@module mech.mech_stowage_selftest

The cubby interior (furniture_units: layout['interior'], searched among the generated bodies) and mech-stowage-count
(custom/stowage) with the floor checked by mech-panel-load-check.

  1  the interior of both corner options from the geometry: opening, clear box, floor well, volumes, bounding bodies
  2  packing by hand on a TEST box (100 x 90 x 50, item 45 x 30 x 20): the best of 6 orientations, upright only,
     the entry opening
  3  the floor: the counted mass against the floor panel, the safe count capped at the allowable load, creep named
  4  the four example items in both options. ITEM DIMENSIONS ARE TEST INPUTS (typical figures, not catalogue facts):
     NEMA 17 motor 42.3 x 42.3 x 72 mm incl. shaft, 350 g; Arduino Uno board 68.6 x 53.4 x 15 mm, 25 g; 330 ml can
     66 x 66 x 115 mm upright only, 350 g; 1 kg filament spool 200 x 200 x 67 mm, 1250 g
  5  the shelf unit: one interior per shelf space (if the shelf generator runs here)

  PYTHONPATH=.:modules python3 -m mech.mech_stowage_selftest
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

ITEMS = [dict(name='NEMA 17 motor', l_mm=42.3, w_mm=42.3, h_mm=72.0, mass_g=350.0),
         dict(name='Arduino Uno board', l_mm=68.6, w_mm=53.4, h_mm=15.0, mass_g=25.0),
         dict(name='330 ml can', l_mm=66.0, w_mm=66.0, h_mm=115.0, mass_g=350.0, upright_only=True),
         dict(name='1 kg filament spool', l_mm=200.0, w_mm=200.0, h_mm=67.0, mass_g=1250.0)]


def stow(item, **p):
    return run('mech-stowage-count', item_json=json.dumps(item), **p)


# ---------------------------------------------------------------------------------------------------------------------
print('== 1. the interior from the generated geometry ==')
ic, ib = CUBE['layout']['interior'], BRK['layout']['interior']
for label, it in (('three-way', ic), ('bracket', ib)):
    print('     %s: opening %g x %g; clear box %s (%.3f L) bounded by %s; well %s; recess %s; total %.3f L' % (
        label, it['opening']['width_mm'], it['opening']['height_mm'], it['clear_box']['size'],
        it['clear_box']['volume_l'], it['clear_box']['bounded_by'], (it.get('floor_well') or {}).get('size'),
        (it.get('ceiling_recess') or {}).get('size'), it['volume_l']['total']))
check('three-way, by hand from the members: opening between the front posts (x 30 .. 210 = 180) and between the '
      'front rails (z 30 .. 220 = 190); clear box 180 x 183 x 190 (depth to the back panel\'s inner face at y = '
      '200 - 15 - 2 = 183) = 6.2586 L',
      ic['opening']['width_mm'] == 180 and ic['opening']['height_mm'] == 190 and ic['clear_box']['size'] == [180, 183, 190]
      and close(ic['clear_box']['volume_l'], 180 * 183 * 190 / 1e6, 1e-6)
      and ic['clear_box']['bounded_by']['+y'] == ['panel-back'] and 'post-00' in ic['clear_box']['bounded_by']['-x'])
check('three-way floor well inside the lip: the 7.6 mm floor is centred in the rail slots (top at 15 + 3.8 = 18.8), the '
      'rails rise to 30: 180 x 140 x (30 - 18.8 = 11.2) = 0.28224 L',
      ic['floor_well']['size'][:2] == [180, 140] and close(ic['floor_well']['size'][2], 11.2, 1e-6) and ic['floor_well']['bounded_by']['-z'] == ['panel-bottom']
      and close(ic['floor_well']['volume_l'], 180 * 140 * 11.2 / 1e6, 1e-4))
CUBE4 = gen(corner='three-way', floor_thickness_mm=4)       # the 4 mm floor of before the ruling, kept covered
BRK4 = gen(corner='bracket', floor_thickness_mm=4)
check('the 4 mm floor (floor_thickness_mm=4): well 180 x 140 x (30 - 17 = 13); bracket clear box 170 x 200 x (220 - '
      '5 - 84 = 131) (the brackets as their two 5 mm legs, 2026-11-29)',
      CUBE4['layout']['interior']['floor_well']['size'] == [180, 140, 13]
      and BRK4['layout']['interior']['clear_box']['size'] == [170, 200, 131])
leg = BRK['layout']['bracket_leg_mm']
foot = BRK['layout']['foot_mm']
tb = 5.0                                                     # the bracket thickness (= the M5 screw d, frame_brackets)
check('bracket, by hand: floor = foot %g + 30 + 7.6 = %g (the panel rests on the bottom rails); each top-ring bracket '
      'is an L of two %g mm plates (rail leg under the top rail at z 220 - %g, post leg on the post face, %g long): the '
      'clear box open to the front is 170 (x 35 .. 205, inside the post legs) x 200 x (220 - %g - %g = %g); the full '
      'width 180 reaches only up to the post legs\' ends (220 - %g - %g = %g)' % (
          foot, foot + 37.6, tb, tb, leg, tb, foot + 37.6, 220 - tb - foot - 37.6, leg, foot + 37.6,
          220 - leg - foot - 37.6),
      close(ib['clear_box']['lo'][2], foot + 37.6, 1e-6)
      and close(ib['clear_box']['size'][2], 220 - tb - foot - 37.6, 1e-6)
      and ib['clear_box']['size'][:2] == [170, 200] and any(x.startswith('bracket-1') for x in
                                                            ib['clear_box']['bounded_by']['+z'])
      and ib['opening']['width_mm'] == 170 and close(ib['opening']['height_mm'], 220 - tb - foot - 37.6, 1e-6))
check('bracket: the largest box anywhere (the enclosed box) is now the open-front clear box itself, 170 x 200 x 127.4 = '
      '%.4f L, larger than the box between the rails up to the top panel, 180 x 140 x (250 - %g) = %.4f L' % (
          170 * 200 * 127.4 / 1e6, foot + 37.6, 180 * 140 * (250 - foot - 37.6) / 1e6),
      ib['enclosed_box']['size'] == ib['clear_box']['size']
      and 170 * 200 * 127.4 > 180 * 140 * (250 - foot - 37.6))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. packing by hand (TEST box 100 x 90 x 50, TEST item 45 x 30 x 20) ==')
box = json.dumps(dict(size_mm=[100, 90, 50], opening_mm=[100, 50]))
it = dict(name='test item', l_mm=45, w_mm=30, h_mm=20, mass_g=10)
s = stow(it, interior_json=box)
by = {tuple(r['dims']): r['count'] for r in s['packing']['all']}
check('orientations by hand: (45,30,20) 2x3x2 = 12, (45,20,30) 2x4x1 = 8, (30,45,20) 3x2x2 = 12, (30,20,45) 3x4x1 = 12, '
      '(20,45,30) 5x2x1 = 10, (20,30,45) 5x3x1 = 15 -> best 15, 1 layer',
      by == {(45, 30, 20): 12, (45, 20, 30): 8, (30, 45, 20): 12, (30, 20, 45): 12, (20, 45, 30): 10, (20, 30, 45): 15}
      and s['count'] == 15 and s['layers'] == 1, str(by))
s2 = stow(dict(it, upright_only=True), interior_json=box)
check('upright only (20 stays vertical): (45,30,20) and (30,45,20) -> 12', s2['count'] == 12 and
      len(s2['packing']['all']) == 2)
s3 = stow(dict(it, upright_only=True), interior_json=json.dumps(dict(size_mm=[100, 90, 50], opening_mm=[25, 60])))
s4 = stow(it, interior_json=json.dumps(dict(size_mm=[100, 90, 50], opening_mm=[25, 60])))
check('entry 25 x 60: upright only, the item is 30 or 45 wide: it does not pass, count 0 (named); free, it passes '
      'turned (20 wide, 30 or 45 high)', s3['count'] == 0 and not s3['packing']['passes_entry']
      and any('entry' in x for x in s3['gaps']) and s4['packing']['passes_entry'] and s4['count'] == 15)
check('a given box has no floor: "floor load not checked" is named; total mass 15 x 10 g = 150 g',
      any('floor load not checked' in x for x in s['gaps']) and s['total_mass_g'] == 150 and s['floor'] is None)

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. + 4. the four example items (TEST INPUT dimensions) in both options, the floor checked ==')
table = {}
for label, asm in OPTIONS:
    for item in ITEMS:
        r = stow(item, assembly=asm)
        table[(label, item['name'])] = r
        f = r['floor'] or {}
        print('     %-9s %-20s fit %3d (%s, %d layer(s)), %7.0f g; floor %s at that mass (allowable %s kg, %s), one '
              'at the centre %s; safe count %s' % (
                  label, item['name'], r['count'], 'x'.join(str(r['packing']['best'][k]) for k in ('nx', 'ny', 'nz')),
                  r['layers'], r['total_mass_g'] or 0, f.get('verdict_at_count'), f.get('allowable_udl_kg'),
                  f.get('governing'), f.get('one_item_at_centre'), r['safe_count']))
c = table[('three-way', 'NEMA 17 motor')]
check('three-way NEMA 17 by hand: floor(180 / 42.3) = 4, floor(183 / 42.3) = 4, floor(190 / 72) = 2 -> 32 (every '
      'orientation gives 32), 32 x 350 = 11200 g', c['count'] == 32 and c['total_mass_g'] == 11200)
a = table[('three-way', 'Arduino Uno board')]
check('three-way Arduino by hand: 2 x 3 x 12 = 72 (180/68.6, 183/53.4, 190/15)', a['count'] == 72)
cn = table[('three-way', '330 ml can')]
check('three-way can upright by hand: floor(180/66) = 2, floor(183/66) = 2, floor(190/115) = 1 -> 4',
      cn['count'] == 4)
sp = [table[(lb, '1 kg filament spool')] for lb, _ in OPTIONS]
check('the 200 x 200 x 67 spool fits neither option: two of its sides are 200 and no two clear-box sides reach 200 '
      '(three-way 180 x 183 x 190; bracket 180 x 200 x %g)' % ib['clear_box']['size'][2],
      all(x['count'] == 0 for x in sp))
bn = table[('bracket', 'NEMA 17 motor')]
check('bracket NEMA 17 by hand in 170 x 200 x 127.4: standing (42.3, 42.3, 72) 4 x 4 x 1 = 16; lying along y '
      '(42.3, 72, 42.3) 4 x 2 x 3 = 24; lying along x (72, 42.3, 42.3) 2 x 4 x 3 = 24 -> 24, 8.4 kg',
      bn['count'] == 24 and sorted(r['count'] for r in bn['packing']['all']) == [16, 24, 24]
      and bn['total_mass_g'] == 8400)
cb = table[('bracket', '330 ml can')]
check('bracket: the upright can (115 tall) fits under the 127.4 mm top-bracket rail legs: floor(170/66) = 2, '
      'floor(200/66) = 3, floor(127.4/115) = 1 -> 6 (upright only)', cb['count'] == 6)
fl = c['floor']
check('three-way NEMA 17 on the 7.6 mm floor: 11.2 kg passes (allowable %.3f kg, %s): safe count 32 = the geometric '
      'count; creep named' % (fl['allowable_udl_kg'], fl['governing']),
      fl['verdict_at_count'] == 'pass' and c['safe_count'] == 32 and fl['allowable_udl_kg'] > 11.2
      and any('creep' in x for x in c['gaps']))
c4 = stow(ITEMS[0], assembly=CUBE4['assembly'])
f4 = c4['floor']
check('the same 32 motors on the 4 mm floor: 11.2 kg fails (allowable %.3f kg, %s); safe count = floor(%.4f / 0.35) = '
      '%d' % (f4['allowable_udl_kg'], f4['governing'], f4['allowable_udl_kg'], int(f4['allowable_udl_kg'] / 0.35)),
      c4['count'] == 32 and f4['verdict_at_count'] == 'fail'
      and c4['safe_count'] == int(math.floor(f4['allowable_udl_kg'] / 0.35 + 1e-9)))
check('three-way cans: 4 x 350 = 1.4 kg passes the floor: safe count 4 = the geometric count',
      cn['floor']['verdict_at_count'] == 'pass' and cn['safe_count'] == 4)

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 5. the shelf unit: one interior per shelf space ==')
cap = 'novalabs-prusa-core-one-fdm'
sh = quiet(call_analysis, m, 'mech-parametric-assembly', dict(generator='shelf-unit', tile_capability=cap,
                                                             split_capability=cap))
if not sh.get('ok'):
    print(f'{SKIP}: shelf-unit did not generate here ({sh.get("error")})')
else:
    spaces = sh['layout']['interior']['spaces']
    for s_ in spaces:
        print('     space %d: opening %s x %s, clear box %s (%.3f L) bounded below by %s, above by %s' % (
            s_['space'], s_['opening']['width_mm'], s_['opening']['height_mm'], s_['clear_box']['size'],
            s_['clear_box']['volume_l'], s_['clear_box']['bounded_by']['-z'][:3], s_['clear_box']['bounded_by']['+z'][:3]))
    check('shelf unit (3 levels): 2 shelf spaces, each with an opening and a clear box bounded below by tiles',
          len(spaces) == 2 and all(s_['clear_box'] and any(x.startswith('tile-') for x in
                                                           s_['clear_box']['bounded_by']['-z']) for s_ in spaces))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
