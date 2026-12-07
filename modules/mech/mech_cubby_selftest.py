"""
@module mech.mech_cubby_selftest

pfp-2 (EMBEDDED_PLAN_SET_REVIEW_R1 §4): the cubby (mech-parametric-assembly generator 'cubby', custom/furniture_units)
with the ruled construction (Dustin 2026-11-28: four-slot posts printed standing, two-slot flat-printable rails
`30-2-flat` printed lying flat, both corner options), whether it assembles from the feature rows, the manufacturing
report (custom/manufacturing_report) under `dustin` and `starter-voron-0.2`, mobility, and mech-joint-fastening on each
fastened joint kind.

Tree: core materials, the mech seeds (catalogue screws, nuts, T-nuts), the extrusion presets, and the machine rows of
voron + shopprofiles read through their manifests' seedPairs (as mech_beam_strategy_selftest: mech names no machine
module in an import). MATERIAL VALUES ARE READ FROM THE CORE, never written here: the expected masses are computed
from the core density by the hand formula.

The cubby: 240 x 200 x 250 mm outside, P = 30 (chosen so every part prints in ONE piece on a 250 x 220 x 270 machine,
the Prusa CORE One of `dustin` now):
  three-way cubes   posts 250 - 2 x 30 = 190 mm (30-4, standing), x-rails 240 - 60 = 180, y-rails 200 - 60 = 140
                    (30-2-flat, lying); 8 cubes (4 + their mirror image at the 4 left-handed corners), 3 M8x12 screws
                    each = 24; panels captured in slots: bottom and top 180 x (140 + 2 x 5) = 180 x 150, back
                    (180 + 10) x 190 = 190 x 190, sides 150 x (190 + 10) = 150 x 200, all 4 mm
  brackets          posts 250 (30-4-sloped, standing), rails as above, 16 brackets under the rails (bottom ring raised by
                    the bracket leg + 1 mm, rounded up), 4 screws each; panels screwed into T-nuts: bottom 180 x 200 and
                    top 240 x 200 (4 screws each, into the x-rails' top slots), sides 200 x 200 and back 240 x 200 (4
                    screws each, into the posts' outer slots): 16 x 4 + 2 x 4 + 3 x 4 = 84 screws, each with a printed
                    sloped T-nut and its captive ISO 4035 M5

  PYTHONPATH=.:modules python3 -m mech.mech_cubby_selftest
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


with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from materialsScience import material_view as mv  # noqa: E402
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom import furniture_units as fu  # noqa: E402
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


def g(row, k, d=None):
    return row.get(k, d) if isinstance(row, dict) else getattr(row, k, d)


def gen(**p):
    return quiet(call_analysis, m, 'mech-parametric-assembly', dict(generator='cubby', **p))


def dof(name):
    return quiet(call_analysis, m, 'mech-assembly-dof', dict(assembly=name))


RHO = float(mv.value(m, 'pla', 'density')['value']) * 1e-6        # g/mm^3, read now
print('     pla density read from the core: %g g/mm^3' % RHO)

# ---------------------------------------------------------------------------------------------------------------------
print('== 1. the ruled construction, as stated, does not assemble: the invalid joints and why ==')
cr = gen(corner='three-way', x_rail_slots='top-bottom', cube_mirror='no')
inv = cr['invalid']
blocked = [x for x in inv if 'COVERED face' in x['why']]
check('three-way cubes, rails slots top and bottom (the ruling\'s words), the one cube design: 8 corners x 1 blocked '
      'rail end (the cyclic key on the x-rail face points along y at the right-handed corners, on the y-rail face '
      'along x at the left-handed ones; both are covered faces of 30-2-flat) x 2 joints (screw + key) = 16, + the '
      'bottom and top panels not held (the x-rails\' sides are covered) = 18 invalid joints',
      cr['ok'] and cr['counts']['invalid_joints'] == 18 and len(blocked) == 16
      and sum(1 for x in inv if 'not held' in x['why']) == 2
      and {x['member'] for x in blocked} == {'rail-x-00', 'rail-x-01', 'rail-x-10', 'rail-x-11', 'rail-y-00',
                                              'rail-y-01', 'rail-y-10', 'rail-y-11'},
      str(cr.get('counts')))
check('each blocked end names the key, the face and why it does not seat ("the 2.5 mm key bears on the covered skin")',
      all('cannot seat on the cube face' in x['why'] and '2.5 mm key' in x['why'] for x in blocked))
check('the rail end tap exists on the flat profile (p30-s8-flat end_tap M8): no joint is invalid for a missing tap',
      not any('end tap' in x['why'] for x in inv))
c2 = gen(corner='three-way', x_rail_slots='sides', cube_mirror='no')
check('turning the x-rails alone is not enough: at the 4 left-handed corners no rotation of the one cube lands every '
      'key, so 4 rail ends stay unfastened', c2['ok'] and c2['counts']['invalid_joints'] == 4, str(c2.get('counts')))
c3 = gen(corner='three-way', x_rail_slots='top-bottom', cube_mirror='yes')
check('nor the mirror cube alone (rails still slots top and bottom): the y-rail keys then meet covered faces',
      c3['ok'] and c3['counts']['invalid_joints'] > 0, str(c3.get('counts')))
br = gen(corner='bracket', post_profile='30-4')
pinv = [x for x in br['invalid'] if x['member'].startswith('post-')]
check('brackets with standard 30-4 posts: no T-nut row fits the p30-s8 slot, so 16 brackets x 2 post-leg screws = 32 '
      'and the 12 side / back panel screws (3 panels x 4) are invalid: 44, each naming the slot and the nut problem',
      br['ok'] and br['counts']['invalid_joints'] == 44 and len(pinv) == 44
      and all('no T-nut fits the p30-s8 slot' in x['why'] for x in pinv), str(br.get('counts')))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. the smallest honest changes: both corner options assemble ==')
cube = gen()
brk = gen(corner='bracket')
cube4 = gen(floor_thickness_mm=4)          # the 4 mm floor of before the 7.6 mm ruling (Dustin 2026-11-29), kept covered
brk4 = gen(corner='bracket', floor_thickness_mm=4)
d_c, d_b = dof(cube['assembly']), dof(brk['assembly'])
P = 30
check('three-way (default: x-rails turned a quarter, slots on the sides; the mirror-image cube at the 4 left-handed '
      'corners): 0 invalid joints; 4 + 4 cubes, 24 screws M8x12; 25 bodies (4 posts + 8 rails + 8 cubes + 5 panels); '
      '53 joints (24 screw + 24 key + 5 panel captures)',
      cube['ok'] and cube['counts']['invalid_joints'] == 0 and cube['counts']['cubes'] == 8
      and cube['counts']['cubes-mirrored'] == 4 and cube['instances_by_variant'].get('iso7380-1-M8x12') == 24
      and cube['counts']['bodies'] == 25 and cube['counts']['joints'] == 53, str(cube.get('counts')))
check('brackets (default: posts 30-4-sloped, the flat-printable slot on all four faces, printed standing): 0 invalid; '
      '16 brackets; 84 screw positions = 16 x 4 + 2 x 4 + 3 x 4, each screw + sloped T-nut + ISO 4035 M5; the 4 floor '
      'screws go through the 7.6 mm floor: ISO 7380-1 length in [7.6 + 7.0 (lip 2 + nut body 5), 7.6 + 9 (slot '
      'depth)] = [14.6, 16.6] -> M5x16 (8.4 mm past the panel, inside [7, 9]); the other 80 stay M5x12 (4 mm panels: '
      '[11, 13]; 5 mm bracket legs: [12, 14], the first held length 12)',
      brk['ok'] and brk['counts']['invalid_joints'] == 0 and brk['counts']['brackets'] == 16
      and brk['counts']['screw-positions'] == 84 and brk['instances_by_variant'].get('iso7380-1-M5x12') == 80
      and brk['instances_by_variant'].get('iso7380-1-M5x16') == 4
      and brk['instances_by_variant'].get('iso4035-M5') == 84, str(brk.get('instances_by_variant')))
check('the 4 mm floor (floor_thickness_mm=4) still builds the assembly of before: bracket 84 x M5x12, 0 invalid; '
      'three-way 24 x M8x12, 53 joints, 0 invalid',
      brk4['ok'] and brk4['instances_by_variant'].get('iso7380-1-M5x12') == 84
      and 'iso7380-1-M5x16' not in brk4['instances_by_variant'] and brk4['counts']['invalid_joints'] == 0
      and cube4['counts']['joints'] == 53 and cube4['counts']['invalid_joints'] == 0)
fl = cube['layout']['floor']
check('three-way floor 7.6 mm enters the p30-s8-flat slot: opening 8 - 2 x capture play 0.2 = 7.6 (fits exactly, '
      'used as asked); the panel sits centred on the slot: z 15 - 3.8 = 11.2 .. 18.8',
      fl['used_mm'] == 7.6 and fl['max_mm'] == 7.6 and fl['fits']
      and cube['layout']['panel_supports']['bottom']['lo'][2] == 11.2
      and cube['layout']['panel_supports']['bottom']['hi'][2] == 18.8)
c9 = gen(floor_thickness_mm=9)
check('a 9 mm floor asked of the three-way cubby is cut to 7.6 (the slot), named in layout floor',
      c9['layout']['floor']['used_mm'] == 7.6 and 'does not enter' in c9['layout']['floor']['why']
      and c9['layout']['panels']['bottom']['size_mm'][2] == 7.6)
check('mobility by hand = 0 for both: every beam end is a screw (5 DOF, rz by friction) + a key (removes rz) on one '
      'pair, every bracket leg two screws at two positions, every panel a full capture or two screws on one beam: '
      'all pairs full -> one rigid group; mech-assembly-dof agrees (mobility 0, 1 group, nothing under-constrained)',
      d_c['assembly_mobility'] == 0 and len(d_c['groups']) == 1 and not d_c['under_constrained']
      and d_b['assembly_mobility'] == 0 and len(d_b['groups']) == 1 and not d_b['under_constrained'],
      str((d_c.get('assembly_mobility'), len(d_c.get('groups', [])), d_b.get('assembly_mobility'))))
L = {k: v['length_mm'] for k, v in cube['members'].items()}
Lb = {k: v['length_mm'] for k, v in brk['members'].items()}
check('lengths: three-way posts 250 - 2 x 30 = 190, x-rails 240 - 60 = 180, y-rails 200 - 60 = 140; brackets posts '
      '250 (full height)', all(L['post-%d%d' % (i, j)] == 190 for i in (0, 1) for j in (0, 1))
      and all(L['rail-x-%d%d' % (i, j)] == 180 and L['rail-y-%d%d' % (i, j)] == 140 for i in (0, 1) for j in (0, 1))
      and all(Lb['post-%d%d' % (i, j)] == 250 for i in (0, 1) for j in (0, 1)))
lay_c, lay_b = cube['layout']['panels'], brk['layout']['panels']
check('panel sizes by hand: three-way bottom / top 180 x 150, back 190 x 190, sides 150 x 200; brackets bottom 180 x '
      '200, top 240 x 200, sides 200 x 200, back 240 x 200 (the floors 7.6 mm, the rest 4 mm; 4 mm floors with '
      'floor_thickness_mm=4) - each fits 250 x 220 lying flat',
      lay_c['bottom']['size_mm'] == [180, 150, 7.6] and lay_c['top']['size_mm'] == [180, 150, 4]
      and lay_c['back']['size_mm'] == [190, 190, 4]
      and cube4['layout']['panels']['bottom']['size_mm'] == [180, 150, 4]
      and brk4['layout']['panels']['bottom']['size_mm'] == [180, 200, 4]
      and lay_c['side-0']['size_mm'] == [150, 200, 4] and lay_b['bottom']['size_mm'] == [180, 200, 7.6]
      and lay_b['top']['size_mm'] == [240, 200, 4] and lay_b['side-0']['size_mm'] == [200, 200, 4]
      and lay_b['back']['size_mm'] == [240, 200, 4])


def row(cls, name):
    return next(r for r in T[cls].values() if g(r, 'name') == name)


def vmass(v):
    return float(g(row('MechPartVariant', v), 'mass_g'))


def prof_area(name):
    return float(g(row('MechExtrusionProfile', name), 'area_mm2'))


mp = vmass(cube['members']['post-00']['variant'])
mx = vmass(cube['members']['rail-x-00']['variant'])
check('beam masses by hand: m = A x L x rho: post 30-4 %.2f mm^2 x 190 x %g = %.2f g (row %.1f); x-rail 30-2-flat %.2f '
      'x 180 x rho = %.2f g (row %.1f); within 0.1 g (rows rounded)' % (
          prof_area('30-4'), RHO, prof_area('30-4') * 190 * RHO, mp, prof_area('30-2-flat'),
          prof_area('30-2-flat') * 180 * RHO, mx),
      close(mp, prof_area('30-4') * 190 * RHO, 0.1) and close(mx, prof_area('30-2-flat') * 180 * RHO, 0.1))
pb = next((v for v, n in cube4['instances_by_variant'].items() if v.startswith('gen-panel') and n == 2
           and close(vmass(v), 180 * 150 * 4 * RHO, 0.01)), None)
pf = next((v for v, n in cube['instances_by_variant'].items() if v.startswith('gen-panel') and n == 1
           and close(vmass(v), 180 * 150 * 7.6 * RHO, 0.01)), None)
check('panel mass by hand: 180 x 150 x 4 x rho = %.3f g (two such with the 4 mm floor: bottom, top); the 7.6 mm floor '
      '180 x 150 x 7.6 x rho = %.3f g; the default assembly is heavier by 180 x 150 x 3.6 x rho = %.3f g (bracket: '
      '(180 x 200 - 4 holes x pi/4 x 5.5^2) x 3.6 x rho = %.3f g)' % (
          180 * 150 * 4 * RHO, 180 * 150 * 7.6 * RHO, 180 * 150 * 3.6 * RHO,
          (180 * 200 - 4 * math.pi / 4 * 5.5 ** 2) * 3.6 * RHO),
      bool(pb) and bool(pf) and close(cube['mass_g'] - cube4['mass_g'], 180 * 150 * 3.6 * RHO, 0.02)
      and close(brk['mass_g'] - brk4['mass_g'], (180 * 200 - 4 * math.pi / 4 * 5.5 ** 2) * 3.6 * RHO, 0.02))
hand = sum(n * vmass(v) for v, n in cube['instances_by_variant'].items() if vmass(v) >= 0)
check('assembly mass = the sum over instances of the variant masses (screws hold no mass: named): %.2f g' % hand,
      close(cube['mass_g'], hand, 0.01) and cube['mass_undetermined'] == ['iso7380-1-M8x12'])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. mech-joint-fastening on each fastened joint kind (grades and the named gaps; not expected valid) ==')
for asm, kinds in ((cube['assembly'], ('cube-0-00-+X-screw', 'cube-0-00-+Y-screw')),
                   (brk['assembly'], ('bracket-0-00-x-a1', 'bracket-0-00-x-b1', 'panel-bottom-s00'))):
    for k in kinds:
        jn = '%s/joint/%s' % (asm, k)
        names = [g(x, 'name') for x in T['MechJoint'].values()]
        if jn not in names:
            jn = next((x for x in names if x.startswith('%s/joint/%s' % (asm, k.split('-+')[0])) and
                       'screw' in x), jn)
        r = quiet(call_analysis, m, 'mech-joint-fastening', dict(joint=jn))
        scr = [x for e in r.get('joints') or [] for x in e.get('screws') or []]
        miss = sorted({str(x) for s_ in scr for x in (s_.get('missing') or s_.get('gaps') or [])})
        print('     %s: ok %s, grade %s; missing: %s' % (k, r.get('ok'), r.get('grade'), '; '.join(miss)[:400] or
                                                          str(r.get('error') or '')))
        check('mech-joint-fastening runs on %s and grades it (%s)' % (k, r.get('grade')),
              r.get('ok') and r.get('grade') in ('valid', 'provisional', 'invalid'), str(r)[:300])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. the manufacturing report ==')
if None in MACHINES:
    print(f'{SKIP}: the machine modules (voron, shopprofiles) are not present: the report needs machine rows')
else:
    for asm, label in ((cube['assembly'], 'three-way'), (brk['assembly'], 'bracket')):
        rd = quiet(call_analysis, m, 'mech-manufacturing-report', dict(assembly=asm, profile='dustin'))
        rv = quiet(call_analysis, m, 'mech-manufacturing-report', dict(assembly=asm, profile='starter-voron-0.2'))
        print('     %s, dustin: %s' % (label, rd.get('words')))
        print('     %s, starter-voron-0.2: %s' % (label, rv.get('words')))
        printed = [p for p in rd['parts'] if p['route'] == 'print']
        check('%s, dustin now: every printed part is ONE piece on the Prusa CORE One (250 x 220 x 270), rails lying '
              '(printed-XY), posts standing (printed-Z)' % label,
              all(p['scenarios']['now']['makeable'] and p['scenarios']['now']['pieces'] == 1
                  and p['scenarios']['now']['capability'] == 'novalabs-prusa-core-one-fdm' for p in printed)
              and all(p['scenarios']['now']['orientation'].startswith('lying') for p in printed
                      if '30-2-flat' in p['variant'])
              and all(p['scenarios']['now']['orientation'] == 'standing' for p in printed if '-30-4' in p['variant']),
              str([(p['variant'][:40], p['scenarios']['now'].get('pieces'), p['scenarios']['now'].get('orientation'))
                   for p in printed]))
        inst = len([i for i in T['MechPartInstance'].values() if g(i, 'assembly_ref') == asm])
        n_print = sum(p['count'] for p in printed)
        n_buy = sum(p['count'] for p in rd['parts'] if p['route'] == 'procure')
        mass = sum(p['mass_g'] for p in rd['parts'] if p['mass_g'] is not None)
        check('%s report totals = hand sums: %d instances = %d printed + %d bought; known mass %.2f g = the sum of '
              'its lines; every bought line is a catalogue fastener' % (label, inst, n_print, n_buy, mass),
              rd['totals']['instances'] == inst == n_print + n_buy and rd['totals']['printed'] == n_print
              and rd['totals']['bought'] == n_buy and close(rd['totals']['mass_known_g'], mass, 0.01)
              and close(rd['totals']['mass_known_g'], (cube if label == 'three-way' else brk)['mass_g'], 0.01)
              and sum(rd['fasteners_by_size'].values()) == n_buy)
        check('%s report names its gaps: the undetermined fastener masses and the knob print limits (no machine row '
              'states an overhang or bridge limit)' % label,
              any('mass undetermined' in x for x in rd['gaps']) and any('max_overhang_deg' in x for x in rd['gaps']))
        vp = {p['variant']: p['scenarios']['now'] for p in rv['parts'] if p['route'] == 'print'}
        post = next(v for v in vp if '-L190' in v or '-L250' in v)
        need = math.ceil((190 if label == 'three-way' else 250) / 120.0)
        check('%s, starter-voron-0.2 (120 x 120 x 120): the true piece counts: post ceil(%d / 120) = %d standing; '
              'the 180 / 140 rails 2 each; the voron row names no material list, so its verdicts are undetermined '
              '(named); panels larger than the bed have no joint design and are named as gaps' % (
                  label, 190 if label == 'three-way' else 250, need),
              vp[post]['pieces'] == need and all(vp[v]['pieces'] == 2 for v in vp if '30-2-flat-L' in v)
              and any('material:material' in x for x in rv['gaps'])
              and any('no joint design' in x or 'cannot be made' in x for x in rv['gaps']), str(vp)[:400])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
