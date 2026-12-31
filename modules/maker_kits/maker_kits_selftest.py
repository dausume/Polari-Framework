"""
@module maker_kits.maker_kits_selftest

maker-kit-derive (arc kit-1): a maker kit derived from an assembly, packed in a printed shelving box with Gridfinity
bins (the same tree the shelving Gridfinity selftest builds).

  PYTHONPATH=.:modules python3 -m maker_kits.maker_kits_selftest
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


def row(cls, name):
    return next((r for r in (T.get(cls) or {}).values() if g(r, 'name') == name), None)


from shelving.shelving_seed import shelving_seed_pairs  # noqa: E402
from maker_kits import maker_kits_seed as KS  # noqa: E402
from maker_kits.custom import kit_derive as K  # noqa: E402
for n, _c, rws in list(shelving_seed_pairs()) + list(KS.MAKER_KITS_SEED_PAIRS):
    if n in ('AnalysisDefinition', 'SolutionDefinition'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rws})
_seed = importlib.import_module('supplychain.mech_parts_sourcing_seed')
m.objectTables['PriceCitation'] = {c['name']: types.SimpleNamespace(**c) for c in _seed.SEED_MECH_PART_CITATIONS}

print('== 1. a kit for a three-way cubby, in a generated kit box ==')
dc = run('shelving-design-record', design='cubby-three-way', generator='cubby',
         parameters_json=json.dumps(dict(corner='three-way')), profile='dustin')
ASM = g(row('ShelvingDesign', dc['design']), 'assembly_ref')
r = quiet(K.derive, m, title='Three-way cubby', assembly=ASM, capability=CAP)
print('     ' + str(r.get('words', r.get('error')))[:700])
KIT = row('MakerKit', 'kit:three-way-cubby')
LINES = [x for x in T.get('MakerKitLine', {}).values() if g(x, 'kit_ref') == g(KIT, 'current_ref')]
rep = run('mech-manufacturing-report', assembly=ASM, profile='dustin', scenarios='now')
check('one MakerKit (kit:three-way-cubby, current_ref <kit>@r<rev>) and one line per variant of the assembly\'s bill '
      'of materials, same counts (%d lines, %d pieces)' % (len(LINES), sum(g(x, 'count') for x in LINES)),
      r.get('ok') and KIT is not None and g(KIT, 'current_ref').startswith('kit:three-way-cubby@r')
      and sorted((g(x, 'variant_ref'), g(x, 'count')) for x in LINES)
      == sorted((p['variant'], p['count']) for p in rep['parts']) and g(KIT, 'part_count') == sum(
          p['count'] for p in rep['parts']))
scr = next((x for x in LINES if g(x, 'variant_ref').startswith('iso7380-1-M8x12')), None)
check('the M8x12 button-head screw is sized from its ISO 7380 dims held on the catalogue row: dk 14 x 14 x (L 12 + '
      'k 4.4) = 16.4 mm, and goes in a bin', scr is not None and json.loads(g(scr, 'size_mm_json')) == [16.4, 14.0, 14.0]
      and g(scr, 'packing') == 'bin', str(scr and g(scr, 'size_mm_json')))
binned = [x for x in LINES if g(x, 'packing') == 'bin']
ok_bins = all(any(c.get('kind') == g(x, 'variant_ref') for ref in json.loads(g(x, 'bin_refs_json'))
                  for c in json.loads(g(row('ShelvingBinPlacement', ref), 'contents_json') or '[]')) for x in binned)
check('each binned line names shelving ShelvingBinPlacement rows that really hold it (%d binned lines)' % len(binned),
      binned and ok_bins)
BOX = g(KIT, 'container_design_ref')
check('the box is a shelving design (%s) and the grid is shelving\'s own ShelvingGridLayout rows' % BOX,
      row('ShelvingDesign', BOX) is not None and json.loads(g(KIT, 'layout_refs_json'))
      and all(row('ShelvingGridLayout', n) is not None for n in json.loads(g(KIT, 'layout_refs_json'))))
loose = [x for x in LINES if g(x, 'packing') == 'loose']
clear = K._clear_box(m, BOX)
too_big = [g(x, 'variant_ref') for x in loose if any(a > b for a, b in zip(json.loads(g(x, 'size_mm_json')), clear))]
gl = json.loads(g(KIT, 'gaps_json'))
check('loose parts are checked one by one against the box\'s clear interior %s: each one too big (%d) is a named gap'
      % (clear, len(too_big)), clear is not None and all(any(v in x and 'does not fit' in x for x in gl) for v in too_big))
cost = json.loads(g(KIT, 'cost_json'))
check('cost per currency, never converted, raw materials only: parts %s, container %s; complete = no unpriced line'
      % (cost['parts'], cost['container']), set(cost['parts']) | set(cost['container']) and
      cost['complete'] == (not cost['unpriced_lines']) and 'raw materials only' in cost['excluded'])
n_lines = len(T['MakerKitLine'])
r2 = quiet(K.derive, m, title='Three-way cubby', assembly=ASM, capability=CAP)
check('deriving again with the same inputs rewrites the same kit revision and lines (no duplicates)',
      r2.get('current_ref') == g(KIT, 'current_ref') and len(T['MakerKitLine']) == n_lines)
check('a preview (write=no) writes nothing', quiet(K.derive, m, title='Preview', assembly=ASM, capability=CAP,
                                                    container_design=BOX, write='no').get('ok')
      and row('MakerKit', 'kit:preview') is None)

PIECES = [x for x in T.get('MakerKitContainerPart', {}).values() if g(x, 'kit_ref') == g(KIT, 'current_ref')]
kinds = sorted({g(x, 'piece_kind') for x in PIECES})
nbins = sum(len(json.loads(g(row('ShelvingGridLayout', n), 'placement_refs_json'))) for n in json.loads(
    g(KIT, 'layout_refs_json')))
check('one container piece per box, baseplate and bin (%d pieces: %s; %d bins placed)' % (len(PIECES), kinds, nbins),
      kinds == ['baseplate', 'bin', 'box'] and sum(1 for x in PIECES if g(x, 'piece_kind') == 'bin') == nbins)
check('every printed piece is labelled printed-in (text in the same print), with what it holds and how it was made',
      all(g(x, 'label_method') == 'printed-in' and 'pla' in g(x, 'label_text') for x in PIECES
          if g(x, 'made_by') == 'print') and all(g(x, 'label_text').startswith('Three-way cubby |') for x in PIECES))
box = next(x for x in PIECES if g(x, 'piece_kind') == 'box')
check('the box (printed cubby) is labelled printed-in; its bought screws add no label gap',
      g(box, 'label_method') == 'printed-in' and not any('no label method' in y for y in json.loads(g(box, 'gaps_json'))),
      g(box, 'gaps_json'))
check('a plywood part is laser-engraved; a part of another material has no label method (a gap, not a guess)',
      K._label_method('buy', 'birch plywood 6 mm')[1] == 'laser-engraved' and K._label_method('buy', 'steel')[1] == '')
check('handling for human and robotic hands is named on every piece and never assumed: grip options are chosen but no '
      'grip geometry exists, so every piece says geometry missing; bins keep their Gridfinity stacking lip, the box and '
      'baseplate have no lid',
      all(g(x, 'handling_status') == 'grip options chosen, geometry missing' and not g(x, 'human_grip')
          and not g(x, 'robot_grip') and any('no grip geometry' in y for y in json.loads(g(x, 'gaps_json')))
          for x in PIECES)
      and all(g(x, 'lid_or_lip') == 'Gridfinity stacking lip' for x in PIECES if g(x, 'piece_kind') == 'bin')
      and any('lid or lip' in y for x in PIECES if g(x, 'piece_kind') == 'box' for y in json.loads(g(x, 'gaps_json'))))

print('\n== 1e. access per part (D-kit-9) and grip options (D-kit-7) ==')
from maker_kits.custom import kit_handlers as H  # noqa: E402
LIM, BY = H.side_drawer_limit_g()
check('the side-drawer limit is the lightest stated payload of an arm whose licence is open by our rule: %s g (%s); '
      'arms with no stated payload and software-only licences do not set it' % (LIM, BY),
      (LIM, BY) == (150.0, 'handler-so-101'))
ok_access, seen = True, set()
for x in binned:
    loads_ = [g(row('ShelvingBinPlacement', ref), 'bin_mass_g') + g(row('ShelvingBinPlacement', ref), 'parts_mass_g')
              for ref in json.loads(g(x, 'bin_refs_json'))]
    seen.add(g(x, 'access'))
    if g(x, 'mass_each_g') < 0:
        ok_access = ok_access and g(x, 'access') == 'unknown' and 'no mass held' in g(x, 'access_basis')
        continue
    want = 'top-lift' if any(v > LIM for v in loads_) else 'side-drawer'
    ok_access = ok_access and g(x, 'access') == want and 'rated payload' in g(x, 'access_basis')
check('each binned line\'s access follows its loaded bins (bin + parts mass) against %s g: heavier = top-lift, '
      'else side-drawer; a part with no mass held is unknown, never guessed (seen %s)' % (LIM, sorted(seen)),
      binned and ok_access and seen == {'side-drawer', 'top-lift', 'unknown'})
check('loose (too big for any bin) lines are top-lift: bulky parts are lifted from above',
      all(g(x, 'access') == 'top-lift' for x in loose))
check('the kit words count the access modes', 'side-drawer' in g(KIT, 'words') and 'top-lift' in g(KIT, 'words'))
box_p = next(x for x in PIECES if g(x, 'piece_kind') == 'box')
bins_p = [x for x in PIECES if g(x, 'piece_kind') == 'bin']
base_p = [x for x in PIECES if g(x, 'piece_kind') == 'baseplate']
check('grip options follow access: the box gets a top bail, every bin a pinch block, a drawer baseplate a front hook '
      'slot, a top-tray baseplate a bail; every piece a fiducial face',
      json.loads(g(box_p, 'grip_options_json')) == ['grip-bail', 'grip-fiducial-face']
      and all(json.loads(g(x, 'grip_options_json')) == ['grip-pinch-block', 'grip-fiducial-face'] for x in bins_p)
      and all(json.loads(g(x, 'grip_options_json'))[0] == ('grip-hook-slot' if g(x, 'access_mode') == 'side-drawer'
                                                           else 'grip-bail') for x in base_p))
HS = {h['name']: h for h in KS.SEED_KIT_HANDLERS}
GO = {o['name']: json.loads(o['handlers_json']) for o in KS.SEED_KIT_GRIP_OPTIONS}
check('the handlers are 8 open-source arms and the human hand; NC designs (AR4, Arctos, Yale OpenHand) are not '
      'handlers; OpenManipulator-X hardware is CC BY 4.0 (ROBOTIS page), so open', len(HS) == 9
      and 'handler-human-hand' in HS and HS['handler-openmanipulator-x']['open_by_rule'] == 'yes'
      and 'CC BY 4.0' in HS['handler-openmanipulator-x']['licence']
      and not any(k in str(HS) for k in ('AR4', 'Arctos', 'OpenHand')))
check('grip fit is computed, unknown where a number is not stated: the bail fits every arm with a stated jaw or '
      'finger (OpenArm unknown); the pinch block (30 mm) fits SO-ARM-102, PAROL6+SSG-48, OpenManipulator-X and the hand, '
      'and is unknown for arms with no stated jaw span',
      GO['grip-bail']['handler-openarm'] == 'unknown' and all(v == 'yes' for k, v in GO['grip-bail'].items()
                                                                if k != 'handler-openarm')
      and sorted(k for k, v in GO['grip-pinch-block'].items() if v == 'yes') == [
          'handler-human-hand', 'handler-openmanipulator-x', 'handler-parol6-ssg48', 'handler-so-arm-102']
      and GO['grip-pinch-block']['handler-so-101'] == 'unknown')
check('handler and grip rows converge from code (seeding is add-only)',
      all('_converge' in h for h in KS.SEED_KIT_HANDLERS) and all('_converge' in o for o in KS.SEED_KIT_GRIP_OPTIONS))

print('\n== 2. kits of kits, status and validation ==')
r3 = quiet(K.derive, m, title='Corner set', assembly=ASM, capability=CAP, container_design=BOX,
           parent_kit='kit:three-way-cubby', destination='assembly-microfactory')
check('a sub-assembly kit names its parent kit and goes to an assembly microfactory; it packs into a given shelving '
      'design without generating a new one', r3.get('ok') and g(row('MakerKit', 'kit:corner-set'), 'parent_kit_ref')
      == 'kit:three-way-cubby' and r3['container_design'] == BOX)
check('unknown assembly -> 404; unknown parent kit -> 404; bad destination -> 400; unknown container -> 404',
      K.derive(m, assembly='nope')['status'] == 404 and K.derive(m, assembly=ASM, parent_kit='kit:nope')['status'] == 404
      and K.derive(m, assembly=ASM, destination='mars')['status'] == 400
      and K.derive(m, assembly=ASM, container_design='nope')['status'] == 404)
check('status moves along planned -> kitted -> shipped; a bad status is refused',
      K.set_status(m, kit='kit:three-way-cubby', status='kitted')['ok'] and g(KIT, 'status') == 'kitted'
      and K.set_status(m, kit='kit:three-way-cubby', status='lost')['status'] == 400)
quiet(K.derive, m, title='Three-way cubby', assembly=ASM, capability=CAP)
check('re-deriving keeps the kit\'s status', g(row('MakerKit', 'kit:three-way-cubby'), 'status') == 'kitted')

print('\n== 3. the module ==')
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, 'custom', 'kit_derive.py')).read()
check('maker_kits calls shelving and mech by analysis name: it imports no shelving code',
      not re.search(r'^\s*(from|import)\s+shelving', src, re.M))
names = {r['name'] for r in KS.SEED_KIT_ANALYSES}
check('seeded analyses maker-kit-derive / -set-status with maker-kit-run-* solutions and the maker-kits page',
      names == {'maker-kit-derive', 'maker-kit-set-status', 'kit-storage-search', 'kit-storage-keep'} and {s['name'] for s in KS.SEED_KIT_SOLUTIONS}
      == {'maker-kit-run-derive', 'maker-kit-run-set-status', 'kit-run-storage-search', 'kit-run-storage-keep'})

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
