"""
@module mech.mech_gridfinity_selftest

Gridfinity in shelf spaces (custom/families/gridfinity, custom/gridfinity_layout; mech-gridfinity-part,
mech-gridfinity-layout, mech-gridfinity-fill). Every expectation is hand arithmetic written here, or the interior the
generator returns at run time plus hand arithmetic (the cubby openings are never typed in).

  1  the cited table: the values equal the held gridfinity-rebuilt standard.scad constants (S2, MIT, parsed from the
     verbatim file) and the gridfinity-baseplate.scad constants (S2B, MIT); only commercial-use open-source sources; the
     source rows and families seeded
  2  cells, margins and height units on a given floor, by hand
  3  bin pockets by hand
  4  volume / mass of a 1 x 1 baseplate cell and a 1 x 1 x 3 bin by the hand formula (exact chamfer stack)
  5  the fill rules on a given floor: a part too big for any bin is reported, bulk without a packing fraction is
     skipped, with one it is counted by volume, two small kinds share a divided bin
  6  real runs: both cubby options and shelf space 0 of the 600 x 300 x 800 shelf unit with the example parts (TEST
     INPUTS, typical figures): NEMA 17 42.3 x 42.3 x 72 mm 350 g x 6; Arduino Uno 68.6 x 53.4 x 15 mm 25 g x 10;
     608 bearing 22 x 22 x 7 mm 12 g x 40; M3x8 screw box 3 x 3 x 8 x 100, bulk (skipped without a packing fraction;
     counted with the uncited knob 0.3); and a 1 kg filament spool 200 x 200 x 67 that fits no bin
  7  the total over the floor allowable is a fail with both numbers

  PYTHONPATH=.:modules python3 -m mech.mech_gridfinity_selftest            (several minutes: the shelf unit)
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


# ---- the tree (as mech_stowage_selftest: core materials, mech seeds, extrusion presets, machine rows by manifest) ----
with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from materialsScience import material_view as mv  # noqa: E402
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom.families import gridfinity as gf  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402

MACHINES = [manifest_seed_pairs(x) for x in ('voron', 'shopprofiles')]
m = types.SimpleNamespace(objectTables={}, idList=[])
for c, rows in CORE.objectTables.items():
    m.objectTables[c] = dict(rows)
PAIRS = mech_seed_pairs()
for n, _c, rows in PAIRS:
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
_seed = importlib.import_module('supplychain.mech_parts_sourcing_seed')     # the seeded prices, read by module name
m.objectTables['PriceCitation'] = {c['name']: types.SimpleNamespace(**c) for c in _seed.SEED_MECH_PART_CITATIONS}
CAP = 'novalabs-prusa-core-one-fdm'


def g(row, k, d=None):
    return row.get(k, d) if isinstance(row, dict) else getattr(row, k, d)


def run(name, **p):
    return quiet(call_analysis, m, name, p)


RHO = float(mv.value(m, 'pla', 'density')['value']) * 1e-6        # g/mm^3, read now
K = 4 - math.pi
print('     pla density read from the core: %g g/mm^3' % RHO)

# ---------------------------------------------------------------------------------------------------------------------
print('== 1. the cited table (commercial-use open-source sources only; here MIT) ==')
from mech.custom.catalog_import import GF_DIR, UPSTREAM, parse_scad_constants  # noqa: E402
sc = parse_scad_constants(os.path.join(UPSTREAM, GF_DIR, 'src', 'core', 'standard.scad'))
bp = sc['BASE_PROFILE']
lipl = sc['STACKING_LIP_LINE']
s2 = dict(pitch_mm=sc['GRID_DIMENSIONS_MM'][0], height_unit_mm=sc['BASE_HEIGHT'], bin_cell_mm=sc['BASE_TOP_DIMENSIONS'][0],
          bin_gap_mm=sc['GRID_DIMENSIONS_MM'][0] - sc['BASE_TOP_DIMENSIONS'][0],
          bin_corner_r_mm=sc['BASE_TOP_RADIUS'], foot_height_mm=bp[3][1],
          foot_profile_mm=[bp[1][0], bp[2][1] - bp[1][1], bp[3][0] - bp[2][0]],
          foot_bottom_mm=sc['BASE_TOP_DIMENSIONS'][0] - 2 * bp[3][0],                 # base_bottom_dimensions()
          foot_radii_mm=[sc['BASE_TOP_RADIUS'], sc['BASE_TOP_RADIUS'] - bp[3][0] + bp[1][0],
                         sc['BASE_TOP_RADIUS'] - bp[3][0]],                            # BASE_BOTTOM_RADIUS = 3.75 - 2.95
          lip_height_mm=lipl[3][1], lip_profile_mm=[lipl[1][0], lipl[2][1] - lipl[1][1], lipl[3][0] - lipl[2][0]],
          lip_support_mm=sc['STACKING_LIP_SUPPORT_HEIGHT'], magnet_height_mm=sc['MAGNET_HEIGHT'],
          magnet_hole_d_mm=sc['MAGNET_HOLE_RADIUS'] * 2, screw_hole_d_mm=sc['SCREW_HOLE_RADIUS'] * 2,
          hole_from_cell_edge_mm=sc['d_hole_from_side'], magnet_hole_depth_mm=sc['MAGNET_HOLE_DEPTH'],
          wall_mm=sc['d_wall'], divider_mm=sc['d_div'])
# gridfinity-baseplate.scad at 910e22d (read 2026-11-29, not stored): the constants as written in the file
s2b = dict(plate_cell_mm=42, plate_corner_r_mm=8 / 2, plate_profile_mm=[0.7, 1.8, 2.15], plate_height_mm=5)


def _eq(a, b):
    if isinstance(a, list):
        return all(close(float(x), float(y), 1e-9) for x, y in zip(a, b))
    return close(float(a), float(b), 1e-9)


bad2 = [k for k, x in s2.items() if not _eq(gf.GF[k][0], x)]
check('the held standard.scad (S2, MIT, parsed from the verbatim file at 910e22d) gives the same %d values, each cited '
      'to it alone' % len(s2), not bad2 and all(gf.GF[k][1] == [gf.S2] for k in s2), str(bad2))
bad3 = [k for k, x in s2b.items() if not _eq(gf.GF[k][0], x)]
check('gridfinity-baseplate.scad (S2B, MIT) constants BASEPLATE_DIMENSIONS 42, BASEPLATE_OUTER_DIAMETER 8, '
      '_BASEPLATE_PROFILE 0.7 / 1.8 / 2.15, BASEPLATE_HEIGHT 5 equal the table, cited to it alone',
      not bad3 and all(gf.GF[k][1] == [gf.S2B] for k in s2b), str(bad3))
check('every table entry is covered by those two MIT files (no other source; %d entries); the magnet diameter, which '
      'neither states, is not held and is a named gap' % len(gf.GF),
      set(gf.GF) == set(s2) | set(s2b) and 'magnet_mm' not in gf.GF and any('magnet diameter' in x for x in gf.SPEC_GAPS))
src = {g(r, 'name'): r for r in T['DimensionSource'].values()}
s2br, s2r = src.get(gf.S2B), src.get(gf.S2)
check('DimensionSource rows: gridfinity-baseplate.scad (MIT, LICENSE fetched at 910e22d with its sha256, obligations '
      'recorded: attribution, no copyleft; file not stored) and the held standard.scad (MIT); no non-commercial source',
      s2br is not None and g(s2br, 'license_spdx') == 'MIT' and gf.MIT_LICENSE_SHA256 in g(s2br, 'license_statement')
      and 'attribution' in g(s2br, 'notes') and g(s2br, 'commit').startswith('910e22d') and g(s2br, 'path') == ''
      and s2r is not None and g(s2r, 'license_spdx') == 'MIT'
      and not any('NC' in str(g(r, 'license_spdx') or '').upper().split('-') for r in src.values()))
fams = {g(r, 'name'): r for r in T['MechPartFamily'].values()}
check('families gridfinity-bin-gen and gridfinity-baseplate-gen carry the cited table (value + sources per key), '
      'source standard.scad',
      all(k in fams and json.loads(g(fams[k], 'dimension_table_json'))['pitch_mm']['value'] == 42
          and g(fams[k], 'dimension_source_ref') == gf.S2 for k in ('gridfinity-bin-gen', 'gridfinity-baseplate-gen')))
for k in ('mech-gridfinity-part', 'mech-gridfinity-layout', 'mech-gridfinity-fill'):
    assert k in T['AnalysisDefinition'], k
from mech.mech_gridfinity_seed import gridfinity_seed_pairs  # noqa: E402
_gp = gridfinity_seed_pairs()
check('the three analyses and their mech-run-* solutions are seeded, riding existing class entries of the mech pairs '
      '(the Gridfinity pairs add no class entry: %s)' % ', '.join(n for n, _c, _r in _gp),
      all(k in T['AnalysisDefinition'] and k.replace('mech-', 'mech-run-') in T['SolutionDefinition']
          for k in ('mech-gridfinity-part', 'mech-gridfinity-layout', 'mech-gridfinity-fill'))
      and all(any(n == n2 for n2, _c2, r2 in PAIRS if any(x['name'] == rr['name'] for x in r2 for rr in r[:1]))
              for n, _c, r in _gp))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. cells, margins, height units on a given floor (hand) ==')
L = run('mech-gridfinity-layout', floor_json=json.dumps(dict(size_mm=[200, 150], clear_height_mm=100,
                                                             opening_height_mm=100)), capability=CAP)
print('     ' + L['words'])
check('200 x 150: cells floor(200 / 42) = 4, floor(150 / 42) = 3; leftover 200 - 168 = 32, 150 - 126 = 24; margins 16 '
      'and 12 each side; padding (fill) 16 and 12',
      L['cells'] == [4, 3] and close(L['x']['leftover_mm'], 32, 1e-9) and close(L['y']['leftover_mm'], 24, 1e-9)
      and close(L['x']['margin_each_side_mm'], 16, 1e-9) and close(L['y']['margin_each_side_mm'], 12, 1e-9)
      and L['baseplate']['outer_mm'] == [200, 150])
# seated: 5 + (7u - 4.75) + 4.4 <= 100 -> u <= 95.35 / 7 = 13.62 -> 13; entry (carried at the plate top 5):
# 7u + 4.4 <= 100 - 5 -> u <= 90.6 / 7 = 12.94 -> 12
check('height units by hand: seated floor((100 - 5 + 4.75 - 4.4) / 7) = 13, entry floor((100 - 5 - 4.4) / 7) = 12: 12 '
      '(entry governs)', L['height_detail']['seated']['u'] == 13 and L['height_detail']['entry']['u'] == 12
      and L['height_units'] == 12 and L['height_detail']['governs'] == 'entry')
L2 = run('mech-gridfinity-layout', floor_json=json.dumps(dict(size_mm=[200, 150], clear_height_mm=100)), capability=CAP,
         pad='none', fit_clearance_mm=1.0)
check('pad none + fit_clearance 1 (a knob): cells floor((200 - 2) / 42) = 4; no padding, gap 16 each side; no opening: '
      'only the seated check (13), named', L2['cells'] == [4, 3] and L2['baseplate']['pad_mm'] == [0, 0, 0, 0]
      and L2['height_units'] == 13 and any('opening' in x for x in L2['gaps']) and L2['knobs'])
# the standard's own bin-to-plate clearance, by hand from the cited constants (insets inward from the 42 cell outline,
# bin bottom on the support): foot inset = (42 - 41.5) / 2 + profile inset: 0.25 + 2.95 = 3.2 at z 0, 0.25 + 2.15 = 2.4
# at z 0.8 .. 2.6, 0.25 at z 4.75; socket inset 0.7 + 2.15 = 2.85 at z 0 .. 0.35 (5 - 4.65), 2.15 at z 1.05 .. 2.85, 0 at
# z 5. Gap = foot - socket: 0.35 at z 0; 3.2 - 0.35 - 2.85 = 0 at z 0.35; 2.4 - 2.4 = 0 at z 0.8; 2.4 - 2.15 = 0.25 at
# z 1.05 .. 2.6; 2.15 - 2.15 = 0 at z 2.85; 0.25 - 0.25 = 0 at z 4.75; 0.25 - 0 = 0.25 at z 5.
BC = gf.builtin_clearance(0.0)
hand_gap = {0.0: 0.35, 0.35: 0.0, 0.8: 0.0, 1.05: 0.25, 2.6: 0.25, 2.85: 0.0, 4.75: 0.0, 5.0: 0.25}
check('built-in bin-to-plate clearance from the cited profiles (hand): 0.25 per side at the walls and the plate top '
      '((42 - 41.5) / 2), 0 on both 45 deg faces (z 0.35..0.8 and 2.85..4.75: foot and socket chamfers coincide), '
      '0.35 at the bottom; foot 4.75 vs socket 0.7 + 1.8 + 2.15 = 4.65 + 0.35 = 5, foot top 0.25 below the plate top; '
      'extra allowance none set; reported in the layout result and words',
      all(close(x['gap_mm'], hand_gap[x['z_mm']], 1e-9) for x in BC['profile']) and len(BC['profile']) == 8
      and BC['lateral_per_side_at_walls_mm'] == 0.25 and BC['zero_gap_bands_z_mm'] == [[0.35, 0.8], [2.85, 4.75]]
      and close(BC['socket_profile_height_mm'], 4.65, 1e-9) and close(BC['socket_bottom_clearance_mm'], 0.35, 1e-9)
      and close(BC['foot_top_below_plate_top_mm'], 0.25, 1e-9) and BC['min_gap_mm'] >= 0
      and L['clearance']['extra_fit_clearance_mm'] == 0 and 'standard\'s own' in L['words']
      and 'none set' in L['words'])
# an explicit extra allowance of 0.1 (a parameter test, not the default): cells floor((200 - 0.2) / 42) = 4,
# floor((150 - 0.2) / 42) = 3 (unchanged); padding (32 - 0.2) / 2 = 15.9 and (24 - 0.2) / 2 = 11.9 (was 16 / 12);
# plate 199.8 x 149.8 (was 200 x 150), shifted 0.1 in from each floor edge; height units unchanged (12); plate volume
# down by 5 x (200 x 150 - 199.8 x 149.8) = 5 x 69.96 = 349.8 mm3 (the rounded corners and sockets unchanged)
L01 = run('mech-gridfinity-layout', floor_json=json.dumps(dict(size_mm=[200, 150], clear_height_mm=100,
                                                               opening_height_mm=100)), capability=CAP,
          fit_clearance_mm=0.1)
check('fit_clearance_mm = 0.1 (explicit): cells 4 x 3 and 12 units as at 0; padding 15.9 / 11.9 (was 16 / 12); plate '
      '199.8 x 149.8 (was 200 x 150) starting 0.1 in from the floor edge; volume %.1f -> %.1f mm3 (-349.8 by hand); the '
      'socket clearance is unchanged (the extra applies plate to floor only)' % (L['baseplate']['volume_mm3'],
                                                                              L01['baseplate']['volume_mm3']),
      L01['cells'] == [4, 3] and L01['height_units'] == 12
      and close(L01['x']['padding_each_side_mm'], 15.9, 1e-9) and close(L01['y']['padding_each_side_mm'], 11.9, 1e-9)
      and close(L01['baseplate']['outer_mm'][0], 199.8, 1e-9) and close(L01['baseplate']['outer_mm'][1], 149.8, 1e-9)
      and close(L01['baseplate']['plate_rect_mm'][0][0], 0.1, 1e-9)
      and close(L['baseplate']['volume_mm3'] - L01['baseplate']['volume_mm3'], 349.8, 1e-3)
      and L01['clearance']['lateral_per_side_at_walls_mm'] == 0.25
      and L01['clearance']['total_plate_to_floor_per_side_mm'] == 0.1 and L01['knobs'])
check('the 200 x 150 plate prints in one piece on %s (its bed is 250 x 220): one tile, verdict feasible' % CAP,
      L['print']['verdict'] == 'one piece' and len(L['print']['tiles']) == 1)
Lb = run('mech-gridfinity-layout', floor_json=json.dumps(dict(size_mm=[540, 300], clear_height_mm=300)), capability=CAP)
check('540 x 300 (12 x 7 cells) does not print whole on a 250 x 220 bed: split into %s tiles, every tile feasible, '
      'tile masses sum to the whole plate' % Lb['print'].get('split'),
      Lb['cells'] == [12, 7] and Lb['print']['verdict'] == 'split'
      and all(t['verdict'] == 'feasible' for t in Lb['print']['tiles'])
      and close(sum(t['volume_mm3'] for t in Lb['print']['tiles']), gf.plate_geometry(12, 7, Lb['baseplate']['pad_mm'])
                ['volume_mm3'], 1e-6))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. bin pockets (hand) ==')
d_lip = (3.75 - 2.6) * (1 - 1 / math.sqrt(2))          # the corner arc at the lip tip, radius 1.15
b113 = gf.bin_geometry(1, 1, 3)
check('1x1x3 with lip: pocket (41.5 - 2 x 2.6 - 2 x %.4f) = %.4f square, 3 x 7 - 7 - 0.35 = 13.65 high' % (
    d_lip, 41.5 - 5.2 - 2 * d_lip), close(b113['pocket_mm'][0], 41.5 - 5.2 - 2 * d_lip, 1e-5)
      and close(b113['pocket_mm'][1], b113['pocket_mm'][0], 1e-9) and close(b113['pocket_mm'][2], 13.65, 1e-9))
b226 = gf.bin_geometry(2, 2, 6, dividers_x=1)
check('2x2x6, one divider across x: (83.5 - 5.2 - 1.2) / 2 - %.4f = %.4f by 83.5 - 5.2 - 2 x %.4f = %.4f, 34.65 high' % (
    d_lip, 38.55 - d_lip, d_lip, 78.3 - 2 * d_lip),
      close(b226['pocket_mm'][0], 38.55 - d_lip, 1e-5) and close(b226['pocket_mm'][1], 78.3 - 2 * d_lip, 1e-5)
      and close(b226['pocket_mm'][2], 34.65, 1e-9) and b226['pockets'] == 2)
d_w = (3.75 - 0.95) * (1 - 1 / math.sqrt(2))
bnl = gf.bin_geometry(1, 1, 3, lip=False)
check('1x1x3 without lip: pocket 41.5 - 2 x 0.95 - 2 x %.4f = %.4f, 14 high (open top)' % (d_w, 39.6 - 2 * d_w),
      close(bnl['pocket_mm'][0], 39.6 - 2 * d_w, 1e-5) and close(bnl['pocket_mm'][2], 14, 1e-9))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. volume and mass by hand ==')


def A(side, r, s):                                      # a rounded square at inset s
    return (side - 2 * s) ** 2 - K * (r - s) ** 2


def simpson(f, a, b):
    return abs(b - a) / 6 * (f(a) + 4 * f((a + b) / 2) + f(b))


# baseplate cell: 42 sq. r 4, 5 high, minus the through socket: 0.35 at inset 2.85; 45 deg 2.85 -> 2.15 over 0.7;
# 1.8 at 2.15; 45 deg 2.15 -> 0 over 2.15
Ac = (lambda s: A(42, 4, s))
sock = 0.35 * Ac(2.85) + simpson(Ac, 2.85, 2.15) + 1.8 * Ac(2.15) + simpson(Ac, 2.15, 0)
v_plate = 5 * (42 ** 2 - K * 16) - sock
print('     socket %.3f mm3 (A(2.85) = %.3f, A(2.15) = %.3f, A(0) = %.3f); plate cell %.3f mm3' % (
    sock, Ac(2.85), Ac(2.15), Ac(0), v_plate))
P1 = run('mech-gridfinity-part', kind='baseplate', nx=1, ny=1)
check('1 x 1 baseplate: 5 x (42^2 - (4 - pi) 16) - socket = %.3f mm3; mass x rho = %.3f g (variant %s %.3f g)' % (
    v_plate, v_plate * RHO, P1.get('variant'), P1.get('mass_g') or -1),
      close(P1['volume_mm3'], v_plate, 1e-6) and close(P1['mass_g'], v_plate * RHO, 2e-3)
      and P1['bbox_mm'] == [42, 42, 5])
# bin 1x1x3, wall 0.95, lip: feet + bridge + walls + lip + lip support
Ab = (lambda s: A(41.5, 3.75, s))
feet = simpson(Ab, 2.95, 2.15) + 1.8 * Ab(2.15) + simpson(Ab, 2.15, 0)
bridge = (7 - 4.75) * Ab(0)
walls = (21 - 7) * (Ab(0) - Ab(0.95))
lip_a = 0.7 ** 2 / 2 + 2.5 * 1.9 + 1.9 ** 2 / 2                     # under the lip line, x 0 .. 2.6: 6.8
lip_mx = 0.7 ** 3 / 3 + 1.8 * (2.6 ** 2 - 0.7 ** 2) / 2 + (2.6 ** 3 - 0.7 ** 3) / 3   # moment about the tip
lip_s = 2.6 - lip_mx / lip_a                                         # centroid inset from the outer face
a_ = 2.6 - 0.95
sup_a = 1.2 * a_ + a_ ** 2 / 2
sup_s = 2.6 - (1.2 * a_ ** 2 / 2 + a_ ** 3 / 3) / sup_a


def Pm(s):
    return 4 * 41.5 - 8 * 3.75 + 2 * math.pi * (3.75 - s)


v_bin = feet + bridge + walls + lip_a * Pm(lip_s) + sup_a * Pm(sup_s)
print('     feet %.3f + bridge %.3f + walls %.3f + lip %.3f (area %.4f at inset %.5f) + support %.3f (area %.5f at %.5f) '
      '= %.3f mm3' % (feet, bridge, walls, lip_a * Pm(lip_s), lip_a, lip_s, sup_a * Pm(sup_s), sup_a, sup_s, v_bin))
B1 = run('mech-gridfinity-part', kind='bin', nx=1, ny=1, u=3)
check('1 x 1 x 3 bin = %.3f mm3, mass %.3f g (variant %.3f g), bbox 41.5 x 41.5 x (21 + 4.4)' % (
    v_bin, v_bin * RHO, B1.get('mass_g') or -1),
      close(B1['volume_mm3'], v_bin, 1e-6) and close(B1['mass_g'], v_bin * RHO, 2e-3)
      and B1['bbox_mm'] == [41.5, 41.5, 25.4] and close(lip_a, 6.8, 1e-9))
ref = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'reference', 'gridfinity-gui',
                                  'COMPARE.json')))
fc = next((c['original_headless']['volume_mm3'] for c in ref['cases'] if c['name'] == 'Bin1x1x3'), None)
print('     information: the FreeCAD Gridfinity workbench (LGPL-2.1) 1x1x3 (held reference, its own lip 4.0, wall 1.0, magnet '
      'holes) is %.1f mm3: %+.2f %% from this bin' % (fc, (fc / v_bin - 1) * 100))
check('information cross-check: within 1 % of the FreeCAD workbench bin (LGPL-2.1, a different design; not a source)',
      fc is not None and abs(fc / v_bin - 1) < 0.01)
check('the approximation is stated, none of fillets: chamfers exact, corners exact offset arcs, no internal fillet; a '
      '1x1x3 with magnets loses 4 x pi/4 x 6.5^2 x 2.4 = %.3f mm3' % (4 * math.pi / 4 * 6.5 ** 2 * 2.4),
      close(gf.bin_geometry(1, 1, 3, magnets=True)['volume_mm3'], v_bin - 4 * math.pi / 4 * 6.5 ** 2 * 2.4, 1e-6))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 5. the fill rules on a given floor ==')
GIVEN = json.dumps(dict(size_mm=[200, 150], clear_height_mm=120, opening_height_mm=120))
spool = dict(name='1 kg filament spool', l_mm=200, w_mm=200, h_mm=67, mass_g=1250, count=1)
bear = dict(name='608 bearing', l_mm=22, w_mm=22, h_mm=7, mass_g=12, count=4)
nut = dict(name='M5 nut box', l_mm=8, w_mm=8, h_mm=4, mass_g=1, count=6)
screws = dict(name='M3x8 screw', l_mm=3, w_mm=3, h_mm=8, count=100, bulk=True)
F1 = run('mech-gridfinity-fill', floor_json=GIVEN, capability=CAP, parts_json=json.dumps([spool, screws, bear, nut]))
print('     ' + F1['words'])
check('the spool (200 x 200 x 67) fits no standard bin on a 4 x 3 grid: reported in did_not_fit with why, not dropped',
      any(x['name'] == spool['name'] and 'no standard bin' in x['why'] for x in F1['did_not_fit'])
      and F1['stored'][spool['name']]['stored'] == 0)
check('the bulk screws without a packing fraction are skipped and named (no count by guess)',
      any(x['name'] == 'M3x8 screw' and 'packing_fraction' in x['why'] for x in F1['skipped']))
sh = [b for b in F1['bins'] if len(b['contents']) == 2]
check('the two small single-bin kinds (bearings x 4, nuts x 6) share ONE bin with one divider, each compartment holding '
      'its whole count (mech-stowage-count per compartment)',
      len(sh) == 1 and sorted(c['kind'] for c in sh[0]['contents']) == ['608 bearing', 'M5 nut box']
      and sum(sh[0]['dividers']) == 1 and all(c['per_pocket'] >= c['count'] for c in sh[0]['contents']))
F2 = run('mech-gridfinity-fill', floor_json=GIVEN, capability=CAP, parts_json=json.dumps(
    [dict(screws, packing_fraction=0.3)]))
b0 = F2['bins'][0]
pk = b0['pocket_mm']
n_hand = int(math.floor(pk[0] * pk[1] * pk[2] * 0.3 / 72))
check('with packing_fraction 0.3 (an UNCITED knob, listed): per bin floor(%.2f x %.2f x %.2f x 0.3 / (3 x 3 x 8)) = %d'
      ' by hand; 100 screws stored' % (pk[0], pk[1], pk[2], n_hand),
      b0['contents'][0]['per_pocket'] == n_hand and F2['stored']['M3x8 screw']['stored'] == 100
      and any('packing_fraction' in k for k in F2['knobs']))
check('a given floor is not load-checked (no assembly): named, never a pass', F1['floor']['verdict'] == 'not checked'
      and any('floor load not checked' in x for x in F1['gaps']))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 6. the cubbies and a shelf space, with the example parts (TEST INPUTS) ==')
PARTS = [dict(name='NEMA 17 motor', l_mm=42.3, w_mm=42.3, h_mm=72.0, mass_g=350.0, count=6),
         dict(name='Arduino Uno board', l_mm=68.6, w_mm=53.4, h_mm=15.0, mass_g=25.0, count=10),
         dict(name='608 bearing', l_mm=22.0, w_mm=22.0, h_mm=7.0, mass_g=12.0, count=40),
         dict(name='M3x8 screw', l_mm=3.0, w_mm=3.0, h_mm=8.0, count=100, bulk=True)]
CUBE = run('mech-parametric-assembly', generator='cubby', corner='three-way')
BRK = run('mech-parametric-assembly', generator='cubby', corner='bracket')
H = 7.0


def hand_units(fl_lo_z, plate_top, clear_top, op):
    seated = int(math.floor((clear_top - fl_lo_z - 5 + 4.75 - 4.4) / H + 1e-9))
    carry = max(op['z_mm'][0], plate_top)
    entry = int(math.floor((op['z_mm'][1] - carry - 4.4) / H + 1e-9))
    return seated, entry


def show(label, F):
    print('     %s: %s' % (label, F['words']))
    for b in F['bins']:
        print('        bin %dx%dx%du dividers %s at cell %s%s: %s; bin %.1f g' % (
            b['nx'], b['ny'], b['u'], b['dividers'], b['cell'], ' (turned)' if b['turned'] else '',
            ', '.join('%s %d (%d per pocket)' % (c['kind'], c['count'], c['per_pocket']) for c in b['contents']),
            b['bin_mass_g']))
    for x in F['did_not_fit'] + F['skipped']:
        print('        not stored: %s x %d: %s' % (x['name'], x['count'], x['why']))


RUNS = {}
it = CUBE['layout']['interior']
well, cb, op = it['floor_well'], it['clear_box'], it['opening']
LW = run('mech-gridfinity-layout', assembly=CUBE['assembly'], capability=CAP)
print('     three-way (well): ' + LW['words'])
nx_h, ny_h = int(well['size'][0] // 42), int(well['size'][1] // 42)
se, en = hand_units(well['lo'][2], well['lo'][2] + 5, cb['hi'][2], op)
check('three-way, auto -> well: the floor is the well %g x %g read from the interior; cells %d x %d by hand, leftover '
      '%g / %g; units seated %d, entry %d -> %d' % (well['size'][0], well['size'][1], nx_h, ny_h,
                                                     well['size'][0] - 42 * nx_h, well['size'][1] - 42 * ny_h, se, en,
                                                     min(se, en)),
      LW['floor']['mode'] == 'well' and LW['cells'] == [nx_h, ny_h]
      and close(LW['x']['leftover_mm'], well['size'][0] - 42 * nx_h, 1e-6)
      and close(LW['y']['leftover_mm'], well['size'][1] - 42 * ny_h, 1e-6) and LW['height_units'] == min(se, en)
      and LW['height_detail']['seated']['u'] == se and LW['height_detail']['entry']['u'] == en)
LW01 = run('mech-gridfinity-layout', assembly=CUBE['assembly'], capability=CAP, fit_clearance_mm=0.1)
print('     three-way (well), fit_clearance_mm 0.1: ' + LW01['words'])
check('three-way well with an explicit 0.1 allowance: cells and units as at 0 (%d x %d, %d u); the plate %g x %g -> %g '
      'x %g (0.2 less per axis), volume -%.1f mm3 = 5 x (0.2 x (%g + %g) - 0.04) by hand' % (
          LW['cells'][0], LW['cells'][1], LW['height_units'], LW['baseplate']['outer_mm'][0],
          LW['baseplate']['outer_mm'][1], LW01['baseplate']['outer_mm'][0], LW01['baseplate']['outer_mm'][1],
          LW['baseplate']['volume_mm3'] - LW01['baseplate']['volume_mm3'], well['size'][0], well['size'][1]),
      LW01['cells'] == LW['cells'] and LW01['height_units'] == LW['height_units']
      and close(LW['baseplate']['outer_mm'][0] - LW01['baseplate']['outer_mm'][0], 0.2, 1e-9)
      and close(LW['baseplate']['volume_mm3'] - LW01['baseplate']['volume_mm3'],
                5 * (0.2 * (well['size'][0] + well['size'][1]) - 0.04), 1e-3))
LF = run('mech-gridfinity-layout', assembly=CUBE['assembly'], capability=CAP, mode='flat')
print('     three-way (flat on the rail tops): ' + LF['words'])
check('three-way, mode flat: the plate on the clear box floor %g x %g spans the floor well, so it is reported '
      'unsupported and not load-checked' % (cb['size'][0], cb['size'][1]),
      LF['floor']['supported'] is False and LF['cells'] == [int(cb['size'][0] // 42), int(cb['size'][1] // 42)]
      and any('spans' in x for x in LF['gaps']))
itb = BRK['layout']['interior']
cbb, opb = itb['clear_box'], itb['opening']
LB = run('mech-gridfinity-layout', assembly=BRK['assembly'], capability=CAP)
print('     bracket (flat): ' + LB['words'])
se_b, en_b = hand_units(cbb['lo'][2], cbb['lo'][2] + 5, cbb['hi'][2], opb)
check('bracket, auto -> flat (no well): floor %g x %g, cells %d x %d; units seated %d, entry %d (opening %g high) -> %d'
      % (cbb['size'][0], cbb['size'][1], cbb['size'][0] // 42, cbb['size'][1] // 42, se_b, en_b, opb['height_mm'],
         min(se_b, en_b)),
      LB['floor']['mode'] == 'flat' and LB['floor']['supported'] and LB['height_units'] == min(se_b, en_b)
      and LB['cells'] == [int(cbb['size'][0] // 42), int(cbb['size'][1] // 42)])
for label, asm, lay in (('three-way', CUBE['assembly'], LW), ('bracket', BRK['assembly'], LB)):
    F = run('mech-gridfinity-fill', layout_json=json.dumps(lay), capability=CAP, parts_json=json.dumps(PARTS))
    RUNS[label] = F
    show(label, F)
    fl = F['floor']
    ok_mass = close(F['mass']['total_g'], F['mass']['parts_g'] + F['mass']['bins_g'] + F['mass']['baseplate_g'], 1e-3)
    hand_parts = sum(c['count'] * next(p for p in PARTS if p['name'] == c['kind']).get('mass_g', 0)
                     for b in F['bins'] for c in b['contents'])
    check('%s fill: parts mass %.0f g = sum of count x input mass by hand; total = parts + bins + plate; floor %s at '
          '%.2f kg against %.2f kg (mech-panel-load-check on the bottom panel, creep named); priced by mech-bom-cost on '
          '%s' % (label, hand_parts, fl.get('verdict'), F['mass']['total_g'] / 1000, fl.get('allowable_kg') or -1,
                  F['cost'].get('assembly')),
          ok_mass and close(F['mass']['parts_g'], hand_parts, 1e-6) and fl.get('verdict') in ('pass', 'fail')
          and fl['panels'][0]['panel'] == 'bottom' and any('creep' in x for x in F['gaps'])
          and F['cost'].get('ok') and F['cost']['printed_mass_g'] is not None
          and close(F['cost']['printed_mass_g'], F['mass']['bins_g'] + F['mass']['baseplate_g'], 0.05))
    check('%s: the screws (bulk, no packing fraction) are skipped and named; every other kind is either stored or '
          'reported' % label, any(x['name'] == 'M3x8 screw' for x in F['skipped'])
          and all(F['stored'][p['name']]['stored'] == p['count'] or any(
              x['name'] == p['name'] for x in F['did_not_fit']) for p in PARTS if not p.get('bulk')))

CAP_S = CAP
SH = run('mech-parametric-assembly', generator='shelf-unit', tile_capability=CAP_S, split_capability=CAP_S)
if not SH.get('ok'):
    print(f'{SKIP}: shelf-unit did not generate here ({SH.get("error")})')
else:
    sp0 = SH['layout']['interior']['spaces'][0]
    cbs, ops_ = sp0['clear_box'], sp0['opening']
    LS = run('mech-gridfinity-layout', assembly=SH['assembly'], space=0, capability=CAP)
    print('     shelf space 0: ' + LS['words'])
    se_s, en_s = hand_units(cbs['lo'][2], cbs['lo'][2] + 5, cbs['hi'][2], ops_)
    nxs, nys = int(cbs['size'][0] // 42), int(cbs['size'][1] // 42)
    check('shelf space 0: floor %g x %g (clear box), cells %d x %d, units seated %d entry %d -> %d; the plate is split '
          'into tiles that each print' % (cbs['size'][0], cbs['size'][1], nxs, nys, se_s, en_s, min(se_s, en_s)),
          LS['floor']['mode'] in ('flat', 'well') and LS['cells'] == [nxs, nys] and LS['height_units'] == min(se_s, en_s)
          and LS['print']['verdict'] == 'split' and all(t['verdict'] == 'feasible' for t in LS['print']['tiles']))
    FS = run('mech-gridfinity-fill', layout_json=json.dumps(LS), capability=CAP, parts_json=json.dumps(
        PARTS + [dict(PARTS[3], name='M3x8 screw (pf 0.3)', packing_fraction=0.3)]))
    RUNS['shelf space 0'] = FS
    show('shelf space 0', FS)
    shares = FS['floor'].get('panels') or []
    check('shelf space 0: the load is shared over the level-0 tiles under the plate by plan overlap (shares sum to 1), '
          'each tile checked; verdict %s' % FS['floor'].get('verdict'),
          shares and close(sum(x['share'] for x in shares), 1.0, 1e-6)
          and all(x['panel'].startswith('tile-0-') for x in shares) and FS['floor']['verdict'] in ('pass', 'fail'))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 7. over the floor allowable ==')
heavy = dict(name='steel test block (TEST INPUT)', l_mm=30, w_mm=30, h_mm=30, mass_g=3000.0, count=12)
FH = run('mech-gridfinity-fill', layout_json=json.dumps(LW), capability=CAP, parts_json=json.dumps([heavy]))
print('     ' + FH['words'])
st = FH['stored'][heavy['name']]['stored']
check('three-way: %d x 3 kg blocks + bins + plate = %.2f kg on a floor allowing %.2f kg -> fail, both numbers in the '
      'result and the words' % (st, FH['mass']['total_g'] / 1000, FH['floor'].get('allowable_kg') or -1),
      FH['floor']['verdict'] == 'fail' and FH['mass']['total_g'] / 1000 > FH['floor']['allowable_kg']
      and ('%.2f kg' % (FH['mass']['total_g'] / 1000)) in FH['words']
      and ('%.2f kg' % FH['floor']['allowable_kg']) in FH['words'])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
