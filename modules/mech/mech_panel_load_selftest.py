"""
@module mech.mech_panel_load_selftest

mech-panel-load-check, mech-panel-option-study and mech-panel-hybrid-ladder (custom/panel_load) on the cubby floor
panel, both corner options. MATERIAL VALUES ARE READ FROM THE CORE (materialsScience.material_view), never written
here; the expected numbers are the hand formulas evaluated on those values.

  1  how the floor is held, read from the geometry and joints: three-way captured in the x-rails' inner slots (5 mm
     engagement), bracket resting on the x-rails' tops with 4 screws: two opposite edges -> one-way strip
  2  the strip by hand: delta = 5 W L^3 / (384 E I), sigma = M c / I, L = clear + 2 min(t/2, bearing/2); zero load
     gives zero; doubling the thickness cuts the deflection 8x; the allowable load and the governing check
  3  the option study: the ranking order of two options by hand; a material with a missing value listed, not ranked;
     the joist option's panel equals the plain check at the half span
  4  real runs at the masses of the four stowage examples (counted totals), the study and the hybrid ladder printed
  5  the FEM cross-check: the engine clamps whole edges, so the existing cantilever cross-check is run once at the
     panel depth (mech-beam-fem-cross-check) and recorded

  PYTHONPATH=.:modules python3 -m mech.mech_panel_load_selftest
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

G = 9.80665
_seed = importlib.import_module('supplychain.mech_parts_sourcing_seed')     # the seeded prices, read by module name
m.objectTables['PriceCitation'] = {c['name']: types.SimpleNamespace(**c) for c in _seed.SEED_MECH_PART_CITATIONS}
E = float(mv.value(m, 'pla', 'youngsModulus', condition='printed-XY')['value']) / 1e6      # MPa
FT = float(mv.value(m, 'pla', 'tensileStrength', condition='printed-XY')['value']) / 1e6
FC = float(mv.value(m, 'pla', 'compressiveStrength', condition='printed-XY')['value']) / 1e6
print('     pla printed-XY from the core: E %g MPa, f_t %g MPa, f_c %g MPa' % (E, FT, FC))


def plc(asm, **p):
    return run('mech-panel-load-check', assembly=asm, panel='bottom', **p)


# ---------------------------------------------------------------------------------------------------------------------
print('== 1. the supports, from the geometry and the joints ==')
CUBE4 = gen(corner='three-way', floor_thickness_mm=4)      # the 4 mm floor of before the 7.6 mm ruling, kept covered
BRK4 = gen(corner='bracket', floor_thickness_mm=4)
c0 = plc(CUBE4['assembly'], load_kg=2.0)
b0 = plc(BRK4['assembly'], load_kg=2.0)
sc, sb = c0['supports'], b0['supports']
print('     three-way: %s %s; bodies %s; joints %s' % (sc['mode'], sc['spans'], sc['bodies'],
                                                        [(j['joint'], j['fasteners']) for j in sc['joints']]))
print('     bracket:   %s %s; bodies %s; joints %d' % (sb['mode'], sb['spans'], sb['bodies'], len(sb['joints'])))
check('three-way: the bottom panel is captured by rail-x-00 (-y edge) and rail-x-01 (+y edge) only (its x ends bear on '
      'the y-rails\' covered faces: no support) -> one-way strip along y, clear span 170 - 30 = 140, engagement 5 '
      '(150 - 140) / 2, one capture joint with no fastener',
      sc['mode'] == 'one-way along y' and sc['spans']['y']['clear_span_mm'] == 140 and sc['spans']['y']['bearing_mm'] == 5
      and sorted(b for b, k, e in sc['bodies']) == ['rail-x-00', 'rail-x-01']
      and all(k == 'slot-capture' for b, k, e in sc['bodies']) and len(sc['joints']) == 1 and sc['joints'][0]['capture'])
check('bracket: the bottom panel rests on the x-rails\' tops (bearing 30 = the rail width) with 4 screw joints; it '
      'does not reach the y-rails (x 30 .. 210) -> one-way strip along y, clear span 140',
      sb['mode'] == 'one-way along y' and sb['spans']['y']['bearing_mm'] == 30 and sb['spans']['y']['clear_span_mm'] == 140
      and all(k == 'resting' for b, k, e in sb['bodies']) and sum(1 for j in sb['joints'] if j['fasteners']) == 4)

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. the strip by hand (three-way, PLA printed-XY, 180 x 4 strip: the floor_thickness_mm=4 assembly) ==')
b, t = 180.0, 4.0
L = 140 + 2 * min(t / 2, 5 / 2)
I = b * t ** 3 / 12
W = 2.0 * G
d_hand = 5 * W * L ** 3 / (384 * E * I)
s_hand = (W * L / 8) * (t / 2) / I
check('L = 140 + 2 x min(2, 2.5) = %g; I = 180 x 4^3 / 12 = %g mm^4; W = 2 kg x %g = %.4f N; delta = 5 W L^3 / (384 E '
      'I) = 5 x %.4f x %g^3 / (384 x %g x %g) = %.5f mm (got %s)' % (L, I, G, W, W, L, E, I, d_hand,
                                                                    c0['results']['delta']),
      close(c0['span']['effective_mm'], L, 1e-9) and close(c0['section']['I_mm4'], I, 1e-6)
      and close(c0['results']['delta'], d_hand, 1e-5))
check('sigma = M c / I = (W L / 8) x 2 / %g = %.4f MPa (got %s); against f_t / 2 = %g and f_c / 2 = %g' % (
    I, s_hand, c0['results']['sigma_t'], FT / 2, FC / 2),
      close(c0['results']['sigma_t'], s_hand, 1e-4) and close(c0['results']['sigma_c'], s_hand, 1e-4)
      and any(x['check'] == 'bending compression' and close(x['capacity'], FC / 2, 1e-3) for x in c0['checks']))
lim = L / 200
a_def = lim / (d_hand / 2.0)
a_c = (FC / 2) / (s_hand / 2.0)
check('allowable: deflection L / 200 = %.3f mm at %.4f kg, compression at %.4f kg -> %.4f kg, governed by deflection '
      '(got %s, %s); by strength alone %.4f kg' % (lim, a_def, a_c, min(a_def, a_c), c0['allowable_udl_kg'],
                                                  c0['governing'], a_c),
      close(c0['allowable_udl_kg'], min(a_def, a_c), 1e-3) and c0['governing'] == 'deflection'
      and close(c0['allowable_strength_kg'], a_c, 1e-3))
dL = 2176.0 / 875.0 * d_hand ** 2 / L
check('edge draw-in, uniform load: dL = 2176 / 875 delta^2 / L = %.6f mm, each edge %.6f (numerical %s) against '
      '5 - 2 (lip) = 3 mm' % (dL, dL / 2, c0['results']['drawin_edge']),
      close(c0['results']['drawin_edge'], dL / 2, 1e-7)
      and any(x['check'] == 'edge draw-in' and x['capacity'] == 3.0 for x in c0['checks']))
z = plc(CUBE4['assembly'], load_kg=0.0)
check('zero load: zero sag, zero stress', z['results']['delta'] == 0 and z['results']['sigma_t'] == 0)
d8 = plc(CUBE4['assembly'], load_kg=2.0, thickness_mm=8.0)
check('8 mm instead of 4 (same 144 mm effective span: min(4, 2.5) = 2.5 vs 2 -> L = 145): delta x (4/8)^3 x '
      '(145/144)^3 = %.6f (got %s)' % (d_hand / 8 * (145 / 144) ** 3, d8['results']['delta']),
      close(d8['results']['delta'], d_hand / 8 * (145 / 144) ** 3, 1e-6))
d8s = plc(CUBE4['assembly'], load_kg=2.0, thickness_mm=8.0, span_mm=140 - 2)
check('the same at equal effective span (clear 138 + 2 x 2.5 = 143 vs 144 at 4 mm: span_mm override): delta ratio '
      '(143/144)^3 / 8', close(d8s['results']['delta'], d_hand / 8 * (143 / 144) ** 3, 1e-6))
pt = plc(CUBE4['assembly'], point_kg=1.0)
check('a 1 kg point load at the centre: delta = P L^3 / (48 E I) = %.5f (got %s)' % (
    G * L ** 3 / (48 * E * I), pt['results']['delta']), close(pt['results']['delta'], G * L ** 3 / (48 * E * I), 1e-6))
check('bracket: L = 140 + 2 x min(2, 15) = 144: same strip, same sag; bearing on the 30 mm rail tops; the 4 screws '
      'carry 0 N in bearing (W / 4 = %.3f N each only if the bearing were lost)' % (W / 4),
      close(b0['results']['delta'], d_hand, 1e-5) and b0['screws']['each_in_bearing_N'] == 0
      and close(b0['screws']['each_if_bearing_lost_N'], W / 4, 1e-3))
check('always named: creep (no long-term rating), the rails\' strength and joints not checked; grade provisional '
      '(the safety factor and the deflection ratio are uncited knobs)',
      any('creep' in x for x in c0['always']) and any('rails' in x for x in c0['always'])
      and c0['grade'] == 'provisional')
r4 = plc(CUBE4['assembly'], load_kg=2.0, supports='four-edge')
# the default floor (Dustin 2026-11-29: 7.6 mm)
t7 = 7.6
I7 = b * t7 ** 3 / 12
for label, asm, bear in (('three-way', CUBE['assembly'], 5.0), ('bracket', BRK['assembly'], 30.0)):
    L7 = 140 + 2 * min(t7 / 2, bear / 2)
    d7 = 5 * W * L7 ** 3 / (384 * E * I7)
    s7 = (W * L7 / 8) * (t7 / 2) / I7
    a7d, a7c = (L7 / 200) / (d7 / 2), (FC / 2) / (s7 / 2)
    r7 = plc(asm, load_kg=2.0)
    check('%s default 7.6 mm floor: L = 140 + 2 x min(3.8, %g) = %g; I = 180 x 7.6^3 / 12 = %.3f; delta(2 kg) = %.5f; '
          'allowable: deflection (L/200 = %.4f) at %.4f kg, compression at %.4f kg -> %.4f kg by %s (got %s, %s)' % (
              label, bear / 2, L7, I7, d7, L7 / 200, a7d, a7c, min(a7d, a7c),
              'deflection' if a7d < a7c else 'compression', r7['allowable_udl_kg'], r7['governing']),
          close(r7['span']['effective_mm'], L7, 1e-9) and close(r7['results']['delta'], d7, 1e-5)
          and close(r7['allowable_udl_kg'], min(a7d, a7c), 1e-3) and r7['thickness_mm'] == 7.6)
check('four-edge (a stated option): Navier plate, sag below the strip (%.4f < %.4f)' % (
    r4['results']['delta'], d_hand), r4['status'] == 'evaluated' and 0 < r4['results']['delta'] < d_hand)

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. the option study ==')
st = run('mech-panel-option-study', assembly=CUBE['assembly'], panel='bottom', masses_kg_json='[2]')
rk = {r['key']: r for r in st['tier1']['ranked']}
a4, a76 = rk['pla-t4']['allowable_kg'], rk['pla-t7.6']['allowable_kg']
L76 = 140 + 2 * min(7.6 / 2, 2.5)
check('ranking by hand: pla 7.6 mm vs 4 mm, deflection governing both: allowable = (L / 200) / delta_per_kg, '
      'delta ~ L^3 / t^3, so allowable ~ t^3 / L^2: (7.6 / 4)^3 x (144 / %g)^2 = %.4f x (got %.4f); 7.6 ranks above 4'
      % (L76, (7.6 / 4) ** 3 * (144 / L76) ** 2, a76 / a4),
      rk['pla-t7.6']['governing'] == 'deflection' and close(a76 / a4, (7.6 / 4) ** 3 * (144 / L76) ** 2, 1e-4)
      and [r['key'] for r in st['tier1']['ranked']].index('pla-t7.6') < [r['key'] for r in
                                                                          st['tier1']['ranked']].index('pla-t4'))
nr = [r for r in st['tier1']['not_ranked'] if r['material'] == 'pa6-gf30']
check('pa6-gf30 holds no modulus or strength: listed, not ranked, each missing value named',
      nr and all(any('youngsModulus' in x for x in r['missing']) for r in nr)
      and not any(r['material'] == 'pa6-gf30' for r in st['tier1']['ranked']))
jo = next(o for o in st['tier1']['ranked'] if o['key'] == 'pla-t7.6-joist')
sup = __import__('mech.custom.panel_load', fromlist=['context']).context(m, CUBE['assembly'], 'bottom')[0]['supports']
from mech.custom import panel_load as PL  # noqa: E402
half = (140 - 30) / 2.0
pj = PL.evaluate(m, sup, 2.0, 0.0, 'pla', '', 7.6, '', half, None, jo['joist'])
pp = PL.evaluate(m, sup, 2.0, 0.0, 'pla', '', 7.6, '', half)
check('the joist option\'s panel = the plain check at the half span (140 - 30) / 2 = %g: same panel sag %.6f and '
      'stresses; the joist adds its own checks (allowable %s, governed by %s)' % (
          half, pp['results']['delta'], jo['allowable_kg'], jo['governing']),
      close(pj['results']['delta'], pp['results']['delta'], 1e-12) and close(pj['results']['sigma_t'],
                                                                            pp['results']['sigma_t'], 1e-12)
      and any(c['check'].startswith('joist') for c in pj['checks']))
check('tier 2 lists sheets without rows as "no material row held" (acrylic, pmma, hdpe)',
      {r['material'] for r in st['tier2']['not_ranked'] if 'no material row held' in ' '.join(r['missing'])}
      >= {'acrylic', 'pmma', 'hdpe'})

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. real runs: the stowage examples, the study, the hybrid ladder ==')
ITEMS = [dict(name='NEMA 17 motor', l_mm=42.3, w_mm=42.3, h_mm=72.0, mass_g=350.0),
         dict(name='Arduino Uno board', l_mm=68.6, w_mm=53.4, h_mm=15.0, mass_g=25.0),
         dict(name='330 ml can', l_mm=66.0, w_mm=66.0, h_mm=115.0, mass_g=350.0, upright_only=True),
         dict(name='1 kg filament spool', l_mm=200.0, w_mm=200.0, h_mm=67.0, mass_g=1250.0)]
cap = 'novalabs-prusa-core-one-fdm'
for label, asm in OPTIONS:
    masses = []
    for it in ITEMS:
        s = run('mech-stowage-count', assembly=asm, item_json=json.dumps(it))
        masses.append(((s['total_mass_g'] or 0) / 1000.0, it['name'], s['count']))
    for mk, nm, n in masses:
        r = plc(asm, load_kg=mk)
        print('     %-9s %-20s x%3d = %6.3f kg: sag %.3f mm (+ rail %.4f), %s; governing %s' % (
            label, nm, n, mk, r['results']['delta'], r['results']['rail_sag_mm'] or 0, r['verdict'], r['governing']))
    st = run('mech-panel-option-study', assembly=asm, panel='bottom',
             masses_kg_json=json.dumps(sorted({round(x[0], 4) for x in masses})))
    print('     %s study: %s' % (label, st['words']))
    for tier in ('tier1', 'tier2'):
        for r in st[tier]['ranked']:
            print('       %s %-26s %9.3f kg (%-20s) strength-only %9.3f kg, panel %7.1f g, cost %s%s' % (
                tier, r['key'], r['allowable_kg'], r['governing'][:20], r['allowable_strength_kg'] or -1,
                r['panel_mass_g'] or -1, '%.2f %s' % (r['cost']['cost'], r['cost']['currency']) if r.get('cost')
                else 'gap', ('  [' + r['change'][:70] + ']') if r.get('change') else ''))
        for r in st[tier]['not_ranked']:
            print('       %s %-26s not ranked: %s' % (tier, r['key'], '; '.join(r['missing'])[:110]))
    hl = run('mech-panel-hybrid-ladder', assembly=asm, panel='bottom', capability=cap)
    print('     %s hybrid ladder (rail study %s):' % (label, hl.get('rail_study')))
    for s_ in hl.get('steps') or []:
        print('       step %d %-42s %9.3f kg governed by %s (%s); printed %.1f g, non-printed %d part(s) %.1f g%s; '
              'printed cost %s; printed hours %s%s' % (
                  s_['step'], s_['state']['change'][:42], s_['allowable_kg'], s_['governing']['element'],
                  s_['governing']['check'], s_['printed_mass_g'], s_['non_printed_count'], s_['non_printed_mass_g'],
                  ' (+ unknown: %s)' % ', '.join(s_['non_printed_mass_unknown']) if s_['non_printed_mass_unknown']
                  else '', s_['cost']['printed'], s_['printed_hours'] or s_['printed_hours_gap'],
                  ('; STOP: ' + s_['stop']) if s_.get('stop') else ''))
    check('%s hybrid ladder: step 0 = the as-generated panel allowable (%s kg); each later step raises the allowable; '
          'the rails\' strategies come from mech-beam-strategy-study' % (label, hl['steps'][0]['allowable_kg']),
          hl.get('ok') and len(hl['steps']) >= 2 and all(hl['steps'][i + 1]['allowable_kg'] > hl['steps'][i]['allowable_kg']
                                                         for i in range(len(hl['steps']) - 1))
          and 'S0' in hl['rail_strategies'], str(hl.get('error') or hl.get('words'))[:300])
    hj = run('mech-panel-hybrid-ladder', assembly=asm, panel='bottom', capability=cap,
             start_json=json.dumps(dict(material='pla', thickness_mm=4.0, span_mm=(140 - 30) / 2.0,
                                        joist=dict(width_mm=30.0, height_mm=min(30.0, sup['room_below_mm']
                                                                                if label == 'three-way' else 30.0),
                                                   length_mm=180.0), change='PLA + printed joist at mid-span')))
    print('     %s ladder from the printed joist design change: %s' % (label, hj.get('words', hj.get('error'))[:600]))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 5. the FEM cross-check (recorded) ==')
fem = run('mech-beam-fem-cross-check', material='pla', condition='printed-XY', length_mm=40.0, depth_mm=4.0,
          load_n=1.0, refines_json='[10, 20, 40]')
if not fem.get('ok'):
    print(f'{SKIP}: FEM cross-check not run: %s' % (fem.get('error')))
else:
    print('     cantilever 40 x 4 mm (unit thickness), 1 N: beam theory %s mm, Timoshenko %s mm, FEM %s' % (
        fem['euler_bernoulli_mm'], fem['timoshenko_mm'], [(x.get('refine'), x.get('tip_mm'), x.get('vs_euler_bernoulli'))
                                                          for x in fem['runs']]))
    check('the FEM tip deflection approaches beam theory at the panel depth as the mesh refines (finest within 10 %%: '
          '%s); a strip on two LINE supports cannot be expressed in the engine (it clamps whole edges), so this '
          'checks the beam formula at the panel depth, not the support model' % fem['runs'][-1].get('vs_euler_bernoulli'),
          fem['runs'][-1].get('ok') and abs(fem['runs'][-1]['vs_euler_bernoulli']) < 0.10)

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
