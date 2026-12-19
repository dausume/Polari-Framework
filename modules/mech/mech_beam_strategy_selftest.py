"""
@module mech.mech_beam_strategy_selftest

mech-beam-strategy-study (EMBEDDED_PLAN_SET_REVIEW_R1 §8, Dustin 2026-11-28) over a stub tree holding the REAL seeds:
the core material rows (material_core_selftest), mech's seed pairs (catalogue nuts / washers, material options with
their friction rows, the analyses), voron's capability rows and shopprofiles' Nova Labs fleet and profiles, and the
extrusion presets (mech-extrusion-refresh). Every expected number below is computed by hand with its arithmetic.

PURE MECHANICS (beam_mechanics), units N, mm, MPa:
  section integrator   30 x 30 box: A = 30 x 30 = 900 mm^2, I = 30 x 30^3 / 12 = 810000 / 12 = 67500 mm^4
                       12 mm deep strip 30 wide: I = 30 x 12^3 / 12 = 30 x 1728 / 12 = 4320 mm^4
  plain beam           rect 10 x 20: A = 200, I = 10 x 8000 / 12 = 6666.667, c = 10; E = 1000, L = 1000
                       uniform w = 0.1 N/mm: M = w L^2 / 8 = 0.1 x 1e6 / 8 = 12500 N mm;
                       delta = 5 w L^4 / (384 E I) = 5 x 0.1 x 1e12 / (384 x 1000 x 6666.667) = 5e11 / 2.56e9
                             = 195.3125 mm; sigma = M c / I = 12500 x 10 / 6666.667 = 18.75 MPa
                       central P = 100 N: M = P L / 4 = 25000 N mm; delta = P L^3 / (48 E I)
                             = 1e11 / (48 x 6.666667e6) = 1e11 / 3.2e8 = 312.5 mm
  composite by hand    top T 30 x 30 (E1 = 2800) on bottom B 30 x 12 (E2 = 3325), B at y 0..12, T at 12..42
                       n = 3325 / 2800 = 1.1875; A_T = 900 (y 27), n A_B = 1.1875 x 360 = 427.5 (y 6)
                       y_na = (900 x 27 + 427.5 x 6) / (900 + 427.5) = (24300 + 2565) / 1327.5 = 20.237288 mm
                       I_tr = 67500 + 900 (27 - 20.237288)^2 + 1.1875 (4320 + 360 (6 - 20.237288)^2)
                            = 67500 + 900 x 45.734273 + 1.1875 (4320 + 360 x 202.700370)
                            = 67500 + 41160.846 + 1.1875 x 77292.133 = 67500 + 41160.846 + 91784.408 = 200445.25
                       EI_full = 2800 x 200445.25 = 5.612467e8;  EI_none = 2800 x 67500 + 3325 x 4320
                             = 1.89e8 + 1.4364e7 = 2.03364e8  (full >= none)
                       shear flow, V = 100 N: Q = n A_B (y_na - y_B) = 427.5 x 14.237288 = 6086.44 mm^3,
                       q = V Q / I_tr = 100 x 6086.44 / 200445.25 = 3.03646 N/mm
                       gamma method (EN 1995 Annex B): g = 0 -> EI_none, g = 1 -> EI_full, g = 0.5 between
  post-tension         rect above with M = 12500: P = M c A / I = 12500 x 10 x 200 / 6666.667 = 3750 N;
                       sigma_b = -3750 / 200 + 18.75 = 0; sigma_t = -18.75 - 18.75 = -37.5 MPa
                       torque (fastening.torque_from_preload), M6 x 1, mu_th = mu_head = 0.57 (steel on steel, prior),
                       D_m = (9.5 + 6.4) / 2 = 7.95 mm, d2 = 6 - 0.6495 = 5.3505 mm:
                       T = F (0.159 x 1 + 0.577 x 0.57 x 5.3505 + 0.57 x 7.95 / 2) = 3750 x (0.159 + 1.759731 +
                           2.265750) = 3750 x 4.184481 = 15691.80 N mm = 15.6918 N m
  joints               rigid splices: the unit-load integral equals the closed form exactly; a pinned splice is a
                       mechanism; a spring k at mid-span adds M(L/2) (L/4) / k
DUTIES (studied and kept):
  shelf beam    the 600 x 300 x 800 unit (PRINTED_FURNITURE_PROOF_PLAN §2), corner cubes P = 30 mm:
                clear span L = 600 - 2 x 30 = 540 mm (furniture_frames: L_x = width - 2P), simply supported;
                load 10 kg per beam, uniform (ASSUMPTION: the plan says "a stated load (e.g. 10-20 kg)" and D-pfp-3
                is open): W = 10 x 9.80665 = 98.0665 N, w = 98.0665 / 540 = 0.181605 N/mm,
                M = W L / 8 = 98.0665 x 540 / 8 = 6619.489 N mm; limit L / 200 = 2.7 mm (knob); profile 30-4
  long beam     1200 mm, same load per metre: W = 0.181605 x 1200 = 217.9256 N (22.222 kg),
                M = 217.9256 x 1200 / 8 = 32688.84 N mm; limit 6 mm
  materials pla and petg; profiles dustin and starter-voron-0.2: 8 studies.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_beam_strategy_selftest
"""
import contextlib
import copy
import importlib
import io
import json
import math
import sys
import types

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
SKIP = '\033[93mSKIP\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def close(a, b, tol=1e-6):
    return a is not None and b is not None and abs(a - b) <= tol * max(1.0, abs(b))


from mech.custom import beam_mechanics as bm  # noqa: E402

print('== section integrator (the existing extrusion_lattice.section_properties) ==')
box = bm.tree_section(('box', -15, 15, -15, 15), [-15, 15, -15, 15], 0.1)
check('30 x 30 box: A = 900 mm^2, I = 30 x 30^3 / 12 = 67500 mm^4 (grid step 0.1 mm)',
      close(box['A'], 900.0, 1e-4) and close(box['I'], 67500.0, 1e-4), str((box['A'], box['I'])))
strip = bm.tree_section(('box', -15, 15, 0, 12), [-15, 15, 0, 12], 0.1)
print('     strip 30 x 12: A %.2f (hand 360), I %.1f (hand 30 x 1728 / 12 = 4320), centroid %.4f (hand 6)' % (
    strip['A'], strip['I'], strip['y_c']))
check('30 x 12 strip: A = 360, I = 4320, centroid 6 mm (within 0.1 %: the integrator rounds I to 1 mm^4)',
      close(strip['A'], 360.0, 1e-3) and close(strip['I'], 4320.0, 1e-3) and close(strip['y_c'], 6.0, 1e-3))
check('rect() gives the same by formula: 30 x 12 -> A 360, I 4320', bm.rect(30, 12)['A'] == 360.0
      and close(bm.rect(30, 12)['I'], 4320.0))

print('== plain simply supported beam (hand formulas) ==')
r = bm.rect(10, 20)
udl, pt = dict(kind='udl', w=0.1), dict(kind='point-mid', P=100.0)
EI = 1000.0 * r['I']
check('M = w L^2 / 8 = 0.1 x 1e6 / 8 = 12500 N mm; M = P L / 4 = 25000 N mm',
      close(bm.m_max(1000, udl), 12500.0) and close(bm.m_max(1000, pt), 25000.0))
check('delta = 5 w L^4 / (384 E I) = 5e11 / 2.56e9 = 195.3125 mm (closed form and unit-load integral)',
      close(bm.closed_form_deflection(1000, udl, EI), 195.3125) and close(bm.deflection(1000, udl, EI)['delta'], 195.3125))
check('delta = P L^3 / (48 E I) = 1e11 / 3.2e8 = 312.5 mm (closed form and unit-load integral)',
      close(bm.closed_form_deflection(1000, pt, EI), 312.5) and close(bm.deflection(1000, pt, EI)['delta'], 312.5))
st = bm.fibre_stresses(12500.0, [dict(name='r', E=1000.0, shape=r)], bm.non_composite([dict(name='r', E=1000.0, shape=r)]))
check('sigma = M c / I = 12500 x 10 / 6666.667 = 18.75 MPa tension at the bottom, -18.75 at the top',
      close(st[0]['tension'], 18.75) and close(st[0]['compression'], -18.75))

print('== joints: rigid = monolithic exactly; pinned = mechanism; spring adds M m / k ==')
d_mono = bm.deflection(1000, udl, EI)['delta']
d_rig = bm.deflection(1000, udl, EI, zones=[(240, 260, EI), (490, 510, EI)])['delta']
check('rigid splices (zones of the same E I at 250 and 500 mm): delta equals the monolithic beam exactly',
      abs(d_rig - d_mono) < 1e-9 * d_mono and abs(d_mono - 195.3125) < 1e-9 * 195.3125, '%r %r' % (d_rig, d_mono))
check('a pinned splice (k = 0) in a simply supported span is reported as a mechanism, never a number',
      bm.deflection(1000, udl, EI, springs=[(500, 0.0)])['ok'] is False
      and bm.deflection(1000, udl, EI, springs=[(500, 0.0)])['mechanism'])
k = EI / 30.0
d_sp = bm.deflection(1000, udl, EI, springs=[(500, k)])
check('spring k = E I / 30 at mid-span adds M(500) m(500) / k = 12500 x 250 / 222222.2 = 14.0625 mm',
      close(d_sp['joint_part'], 12500 * 250 / k) and close(12500 * 250 / k, 14.0625) and close(d_sp['delta'],
                                                                                              195.3125 + 14.0625))
check('middle fifth: 500 of 1000 flagged, 400 (the zone edge) and 399 not, 401 flagged',
      bm.middle_flag(1000, 500) and not bm.middle_flag(1000, 400) and not bm.middle_flag(1000, 399)
      and bm.middle_flag(1000, 401))

print('== composite by the transformed-section method (two rectangles, two moduli) ==')
T = dict(name='top', E=2800.0, shape=bm.rect(30, 30, 12))
B = dict(name='bottom', E=3325.0, shape=bm.rect(30, 12, 0))
full, none = bm.transformed([T, B]), bm.non_composite([T, B])
y_na = (900 * 27 + 427.5 * 6) / (900 + 427.5)
I_tr = 67500 + 900 * (27 - y_na) ** 2 + 1.1875 * (4320 + 360 * (6 - y_na) ** 2)
print('     y_na = 26865 / 1327.5 = %.6f mm; I_tr = %.2f mm^4; EI full %.6e, none %.6e' % (
    y_na, I_tr, 2800 * I_tr, 2800 * 67500 + 3325 * 4320))
check('n = 1.1875; y_na = 20.237288 mm; I_tr = 200445.25 mm^4; EI = 2800 I_tr = 5.612467e8 N mm^2',
      close(full['n'][1], 1.1875) and close(full['y_na'], 20.237288, 1e-7) and close(full['I_tr'], 200445.25, 1e-7)
      and close(full['EI'], 5.612467e8, 1e-6), str((full['y_na'], full['I_tr'])))
check('non-composite EI = 2800 x 67500 + 3325 x 4320 = 2.03364e8; full >= none',
      close(none['EI'], 2.03364e8) and full['EI'] >= none['EI'])
g0, g5, g1 = (bm.gamma_method([T, B], [1.0, g])['EI'] for g in (0.0, 0.5, 1.0))
check('a partial case (gamma method g = 0.5: %.4e) lies between non-composite (g = 0: %.4e) and full (g = 1: %.4e)'
      % (g5, g0, g1), close(g0, none['EI']) and close(g1, full['EI']) and none['EI'] < g5 < full['EI'])
sf = bm.shear_flow(100.0, [(1, B)], full)
check('shear flow q = V Q / I = 100 x 6086.44 / 200445.25 = 3.03646 N/mm (Q = 427.5 x 14.237288)',
      close(sf['Q'], 427.5 * (y_na - 6), 1e-9) and close(sf['q'], 3.03646, 1e-5), str(sf))

print('== post-tensioning (P = M c A / I) and the torque from fastening.py ==')
ptn = bm.post_tension(12500.0, 200.0, r['I'], 10.0, 10.0)
check('P = 12500 x 10 x 200 / 6666.667 = 3750 N; bottom fibre 0, top -37.5 MPa',
      close(ptn['P'], 3750.0) and abs(ptn['sigma_bottom']) < 1e-9 and close(ptn['sigma_top'], -37.5))
from mech.custom import fastening as fx  # noqa: E402
tq = fx.torque_from_preload(3750.0, 0.006, 0.001, 0.57, 0.57, fx.mean_bearing_diameter(0.0095, 0.0064)['value'])
check('T = 3750 x (0.159 + 0.577 x 0.57 x 5.3505 + 0.57 x 7.95 / 2) mm = 15.6918 N m',
      close(tq['value'], 3750 * (0.159 * 1 + 0.577 * 0.57 * 5.3505 + 0.57 * 7.95 / 2) / 1000, 1e-9)
      and close(tq['value'], 15.6918, 1e-5), str(tq['value']))

# ---- the real tree ------------------------------------------------------------------------------------------------
print('== the tree: core materials, mech seeds, voron + shopprofiles machines, extrusion presets ==')
with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom import beam_strategy_study as bss  # noqa: E402
from mech.mech_beam_strategy_seed import SEED_BEAM_STRATEGY_SOLUTIONS, beam_strategy_seed_pairs  # noqa: E402
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402


def manifest_seed_pairs(module):
    """A module's seed pairs through its manifest `seedPairs` ref (the path module admission applies), so this mech
    selftest names no machine module in an import (R-17: mech depends on no machine seeds). None when absent."""
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), module, 'polari-app.json')
    if not os.path.exists(path):
        return None
    ref = json.load(open(path)).get('seedPairs') or ''
    mod, _, attr = ref.partition(':')
    return list(getattr(importlib.import_module(mod), attr))


MACHINES = [manifest_seed_pairs(x) for x in ('voron', 'shopprofiles')]
if None in MACHINES:
    print(f'{SKIP}: the machine modules (voron, shopprofiles) are not present: the duty studies need real machine rows')
    print('\n%d/%d checks passed' % (sum(_results), len(_results)))
    sys.exit(0)

m = types.SimpleNamespace(objectTables={}, idList=[])
for c, rows in CORE.objectTables.items():
    m.objectTables[c] = dict(rows)
_pairs = list(mech_seed_pairs())
for n, _c, rows in _pairs:
    if n in ('AnalysisDefinition', 'SolutionDefinition', 'MechPartFamily', 'MechPartVariant', 'MechFeature',
             'DimensionSource', 'MechMaterialOption'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
with contextlib.redirect_stdout(io.StringIO()):
    for n, cls, rows in MACHINES[0] + MACHINES[1]:
        if n in ('ManufacturingCapability', 'ManufacturingLimit', 'AccessProfile', 'ToolAccess'):
            m.objectTables.setdefault(n, {}).update({r['name']: cls(**r) for r in rows})
    ops.extrusion_refresh(m)
names = [x['name'] for c, _cls, rows in _pairs if c == 'AnalysisDefinition' for x in rows]
check('mech_seed_pairs carries the three analyses once each, and the two result classes (no rows)',
      all(names.count(a) == 1 for a in ('mech-beam-strategy-study', 'mech-beam-strategy-compare',
                                         'mech-beam-fem-cross-check'))
      and [(c, len(rows)) for c, _cls, rows in _pairs if c in ('MechBeamStudy', 'MechBeamStrategyResult')]
      == [('MechBeamStudy', 0), ('MechBeamStrategyResult', 0)])
reg = list(bss.STRATEGIES)
check('registry: S0, S1, S1z, S2, S3, S4, S5a, S5b, S6a, S6b, S6c, each with label, description, adds, stiffness '
      'and strength rules', reg == ['S0', 'S1', 'S1z', 'S2', 'S3', 'S4', 'S5a', 'S5b', 'S6a', 'S6b', 'S6c'] and all(
          all(v.get(k) for k in ('label', 'description', 'adds', 'stiffness', 'strength')) for v in bss.STRATEGIES.values()),
      str(reg))

sec, info = bss.profile_section(m, '30-4', 0.05)
print('     30-4 section: A %.2f mm^2, I %.0f mm^4 (step 0.025), resolution: %s; the profile row (step 0.03) says '
      'A %.2f, I %.0f' % (sec['A'], sec['I'], info['resolution']['words'], info['row_area_mm2'], info['row_ixx_mm4']))
check('30-4 section by the existing integrator: the 0.05 / 0.025 mm grids agree within 0.1 % on A and I, and the '
      'profile row agrees within 0.2 %', info['resolution']['dI_rel'] < 1e-3 and info['resolution']['dA_rel'] < 1e-3
      and abs(sec['I'] - info['row_ixx_mm4']) / sec['I'] < 2e-3, str(info['resolution']))

LOAD_BASIS = ('ASSUMPTION: 10 kg per beam, uniform over the clear span (PRINTED_FURNITURE_PROOF_PLAN states only '
              '"e.g. 10-20 kg"; D-pfp-3 open)')
DUTIES = []
for span in (540.0, 1200.0):
    for mat in ('pla', 'petg'):
        for prof in ('dustin', 'starter-voron-0.2'):
            DUTIES.append(dict(study='beam-%g-%s-%s' % (span, mat, prof), span_mm=span, material=mat, profile='30-4',
                               access_profile=prof, load_kg=10.0 * span / 540.0,
                               load_basis=LOAD_BASIS + ('; same load per metre as the shelf' if span != 540 else ''),
                               deflection_ratio=200, deflection_basis='knob: span / 200 (uncited serviceability rule)'))


def study(**p):
    return call_analysis(m, 'mech-beam-strategy-study', p)


def T_(cls):
    return m.objectTables.get(cls) or {}


def g(row, k):
    return row[k] if isinstance(row, dict) else getattr(row, k)


OUT = {}
for d in DUTIES:
    OUT[d['study']] = study(**d)
check('all 8 duties ran ok (shelf 540 / long 1200, pla / petg, dustin / starter-voron-0.2)',
      all(o.get('ok') for o in OUT.values()), str({k: o.get('error') for k, o in OUT.items() if not o.get('ok')}))

print('== the shelf beam, pla, dustin: hand numbers ==')
S = OUT['beam-540-pla-dustin']
det = S['details']
W, L = 10 * 9.80665, 540.0
w = W / L
Mh = W * L / 8
check('duty: W = 10 x 9.80665 = 98.0665 N, w = 0.181605 N/mm, M = 98.0665 x 540 / 8 = 6619.489 N mm, limit 2.7 mm',
      close(S['duty']['load_total_n'], 98.0665, 1e-6) and close(S['duty']['M_max_nmm'], Mh, 1e-6)
      and close(S['duty']['deflection_limit_mm'], 2.7))
I = det['S1']['stiffness']['I_mm4']
E_z = 2160.0   # cite-1: pla printed-Z E = Bambu PLA Basic TDS V2.0 "Young's Modulus (Z) 2160 +- 90 MPa" (was the knob 3500 x 0.80 = 2800)
d1 = 5 * w * L ** 4 / (384 * E_z * I)
print('     S1: delta = 5 x %.6f x 540^4 / (384 x 2160 x %.1f) = %.4f mm (pla printed-Z E = 2160 MPa, cited: Bambu PLA '
      'Basic TDS V2.0)' % (w, I, d1))
check('S1 standing (printed-Z): rigid-splice deflection = the monolithic hand value %.4f mm exactly' % d1,
      close(det['S1']['stiffness']['delta_rigid_mm'], d1, 5e-5)
      and det['S1']['stiffness']['delta_rigid_mm'] == det['S1']['stiffness']['closed_form_mm'],
      str((det['S1']['stiffness']['delta_rigid_mm'], det['S1']['stiffness']['closed_form_mm'], d1)))
mk = det['S1']['makeability']['scenarios']
check('S1 now: CORE One (build_z 270), ceil(540 / 270) = 2 pieces of 270 mm standing, printed-Z',
      mk[0]['scenario'] == 'now' and mk[0]['capability'] == 'novalabs-prusa-core-one-fdm' and mk[0]['pieces'] == 2
      and mk[0]['lengths_mm'] == [270.0, 270.0] and mk[0]['condition'] == 'printed-Z', str(mk[0]))
jt = det['S1']['joints']['joints']
check('the one splice sits at 270 mm = mid-span and is FLAGGED (middle fifth, 100 % of the largest moment)',
      len(jt) == 1 and jt[0]['at_mm'] == 270.0 and jt[0]['middle_fifth'] and 'WORST' in jt[0]['flag'].upper())
dk = d1 + Mh * (L / 4) / (E_z * I / 30.0)
check('knob splice k = E I / 30: delta = %.4f + 6619.489 x 135 / (E I / 30) = %.4f mm' % (d1, dk),
      close(det['S1']['stiffness']['delta_knob_mm'], dk, 1e-5))
c_b = det['S1']['stiffness']['I_mm4']
s1t = next(c for c in det['S1']['checks'] if c['check'] == 'bending tension')
check('S1 peak tension M c / I = 6619.489 x 15 / I = %.4f MPa against pla printed-Z 35 MPa (pass; cite-1: Bambu PLA '
      'Basic TDS "Tensile Strength (Z) 35 +- 3 MPa", was the knob 60 x 0.55 = 33)'
      % (Mh * 15 / I), close(s1t['demand'], Mh * 15 / I, 1e-4) and s1t['capacity'] == 35.0 and s1t['status'] == 'pass')
check('S1 compression side is evaluated (cite-1): %.4f MPa against pla printed-Z compressive 78.06 MPa (Amza 2021 '
      'Table 3, cube along Z, held as a prior) -> pass' % (Mh * 15 / I),
      any(c['check'] == 'bending compression' and c['status'] == 'pass' and close(c['capacity'], 78.06, 1e-9)
          and close(c['demand'], Mh * 15 / I, 1e-4) for c in det['S1']['checks']))
z = det['S1z']['makeability']['scenarios'][0]
check('S1z keeps the splices out of 216..324 mm: now 3 pieces, no joint strictly inside the middle fifth',
      z['pieces'] == 3 and all(not (216 < x < 324) for x in z['joints_mm'])
      and not any(j['middle_fifth'] for j in det['S1z']['joints']['joints']), str(z.get('joints_mm')))
s0 = det['S0']
A = s0['stiffness']['A_mm2']
check('S0 bought aluminium: E 68900 x I; mass = A x 540 x 2.7e-3 g/mm^3 = %.1f g (6063, cited prior)' % (A * 540 * 2.7e-3),
      close(s0['stiffness']['EI'], 68900.0 * s0['stiffness']['I_mm4'], 1e-6)
      and close(s0['parts']['mass_known_g'], A * 540 * 2.7e-3, 1e-3) and s0['parts']['mass_complete'])
s3 = det['S3']
P_h = Mh * 15.0 * A / I
check('S3 preload for zero tension P = M c A / I = 6619.489 x 15 x %.2f / %.1f = %.2f N' % (A, I, P_h),
      close(s3['strength']['post_tension']['preload_n'], P_h, 1e-5)
      and abs(s3['strength']['post_tension']['sigma_bottom_mpa']) < 1e-6)
rod = s3['strength']['rod']
lever = 0.159 * 1 + 0.577 * 0.57 * (6 - 0.6495) + 0.57 * (9.5 + 6.4) / 2 / 2
check('S3 torque from fastening.py = P x (0.159 + 0.577 x 0.57 x 5.3505 + 0.57 x 3.975) mm = %.4f N m (mu steel on '
      'steel 0.57, a prior)' % (P_h * lever / 1000), close(rod['torque_nm'], P_h * lever / 1000, 1e-4), str(rod))
check('S3 rod M6 passes the 6.8 mm core bore; cite-1: the top fibre compression with preload is evaluated, '
      '2 x %.4f = %.4f MPa against pla printed-Z 78.06 MPa -> pass' % (Mh * 15 / I, 2 * Mh * 15 / I),
      any(c['check'] == 'rod passes the core bore' and c['status'] == 'pass' for c in s3['checks'])
      and any(c['check'].startswith('top fibre compression') and c['status'] == 'pass' and close(c['capacity'], 78.06, 1e-9)
              and close(c['demand'], 2 * Mh * 15 / I, 1e-4) for c in s3['checks']))
I_rod = math.pi * (6 - 0.9382) ** 4 / 64
check('S3 states the rod adds little to E I: unbonded 0; bonded E_rod I_rod = 200000 x pi x 5.0618^4 / 64 = %.4g '
      'N mm^2 = %.2f %% of the beam (on the neutral axis only its own I counts)' % (
          200000 * I_rod, 100 * 200000 * I_rod / det['S1']['stiffness']['EI']),
      s3['stiffness']['rod_unbonded_EI_added'] == 0.0
      and close(s3['stiffness']['rod_bonded_EI_added'], 200000 * I_rod, 1e-6))
_wb = next(c for c in s3['checks'] if c['check'].startswith('washer bearing'))
check('S3 washer bearing uses the M6 washer at least material (hole 6.62, outside 11.57 mm, grade A): '
      'p = P / (pi/4 (11.57^2 - 6.62^2)), above the as-drawn 12 / 6.4 value',
      abs(_wb['demand'] - P_h / (math.pi / 4 * (11.57 ** 2 - 6.62 ** 2))) < 1e-3
      and _wb['demand'] > P_h / (math.pi / 4 * (12 ** 2 - 6.4 ** 2)), _wb)
check('S3 long-term: creep invalid for the printed beam AND the preload loss named',
      s3['long_term']['status'] == 'invalid' and any(x['part'] == 'rod preload' for x in s3['long_term']['lines']))
s4f, s4n = det['S4-full'], det['S4-none']
check('S4 keeps both bounds: full E I >= none E I, both deflections kept; the strongback prints lying (printed-XY)',
      s4f['stiffness']['EI'] >= s4n['stiffness']['EI'] and s4f['stiffness']['delta_knob_mm'] > 0
      and s4n['stiffness']['delta_knob_mm'] > 0 and 'printed-XY' in json.dumps(s4f['parts']))
sh = s4f['strength']['shear']
check('S4 full: shear flow q = V Q / I_tr and per-fastener shear q x 60 mm reported; slip capacity not evaluated, '
      'naming the missing T-nut and friction', sh and close(sh['per_fastener_n'], sh['q_n_per_mm'] * 60, 1e-4)
      and any(c['check'].startswith('interface slip') and c['status'] == 'not-evaluated' and 'T-nut' in c['missing']
              for c in s4f['checks']))
stag = s4f['joints']['extra']
check('S4 stagger rule stated, and no strongback joint within 60 mm of a beam splice',
      stag and 'stagger' in stag['rule'] and all(abs(a - b) >= 60 - 1e-9 for a in stag['strongback_joints_mm']
                                                  for b in stag['beam_joints_mm']), str(stag))
s5 = det['S5b-full']
check('S5b steel angle: bought, ductile (yield both sides), E I full >= none',
      s5['stiffness']['EI'] >= det['S5b-none']['stiffness']['EI'] and 'bought' in json.dumps(s5['parts']))
s2 = det['S2']
lab = [v['label'] for v in S['table'] if v['key'] == 'S2'][0]
landed = 'real flat-slot section' in (s2.get('section_source') or '')
check('S2: %s' % ('real flat-slot section used' if landed else
                  'section approximated by the standard slot, labelled, provisional'),
      landed or ('approximated' in lab and s2['grade'] == 'provisional'), lab)
check('S6c (x-ties, smooth sides) is NOT makeable lying flat: the pocket ceilings bridge 23 mm > the 10 mm knob',
      det['S6c']['status'] == 'not-makeable' and '23.00' in json.dumps(det['S6c']['makeability']))
check('S6b (solid, one T-slot on the bed face) prints lying on S, printed-XY',
      det['S6b']['status'] == 'evaluated' and det['S6b']['makeability']['scenarios'][0]['orientation'] == 'lying-S'
      and det['S6b']['makeability']['scenarios'][0]['condition'] == 'printed-XY')
check('S6a (solid, all smooth) is recorded honestly: the print rules cannot judge a section with no thin feature '
      '(undetermined), so it is not makeable today, with the reason named',
      det['S6a']['status'] == 'not-makeable' and 'thickness' in json.dumps(det['S6a']['makeability']))

print('== every result: creep line, basis fields, grades ==')
allres = [(sname, k, r) for sname, o in OUT.items() for k, r in o['details'].items()]
printed = [(s, k, r) for s, k, r in allres if r['kind'] in ('standing', 'flat') and r['status'] == 'evaluated']
check('every evaluated printed strategy (%d results) carries a long-term creep line graded invalid' % len(printed),
      printed and all(r['long_term']['status'] == 'invalid' and any(
          'creepModulus' in (x.get('missing') or []) for x in r['long_term']['lines']) for _s, _k, r in printed))
from materialsScience import material_view as mv  # noqa: E402
bad = []
for s, k, r in allres:
    for name, e in r['gaps']['entries']:
        if e['kind'] != 'read' or not e.get('material'):
            continue
        if e['basis'] not in ('cited', 'measured', 'derived', 'knob'):
            bad.append((s, k, name, e['basis']))
            continue
        hit = mv.value(m, e['material'], e['property'], condition=e['condition'])
        scale = 1e-6
        if hit is None or not close(e['value'], float(hit['value']) * scale, 1e-9) or hit['basis'] != e['basis']:
            bad.append((s, k, name, 'value differs from the core'))
check('no default material value: every material value in every result names its material and a core basis, and '
      'equals the core value', not bad, str(bad[:5]))
check('grades are coverage words; the printed strategies are provisional (priors and knobs), none silently valid',
      all(r['grade'] in ('valid', 'provisional', 'invalid') for _s, _k, r in allres)
      and all(r['grade'] != 'valid' for _s, _k, r in printed))
check('every provisional result names its priors and knobs', all(
    r['gaps']['priors'] and r['gaps']['knobs'] for _s, _k, r in allres if r['grade'] == 'provisional'))

print('== the long beam scales ==')
Lg = OUT['beam-1200-pla-dustin']['details']
w2 = 0.18160463 * 1200 / 1200
d_long = 5 * (98.0665 / 540) * 1200 ** 4 / (384 * E_z * I)
check('1200 mm, same load per metre: S1 rigid deflection = 5 w 1200^4 / (384 E I) = %.2f mm, over the 6 mm limit '
      '(a failed deflection check, kept)' % d_long, close(Lg['S1']['stiffness']['delta_rigid_mm'], d_long, 1e-5)
      and any(c['check'].startswith('deflection') and c['status'] == 'fail' for c in Lg['S1']['checks']))
check('1200 mm S3: the M6 class 8.8 rod is overstressed while tightening (a failed check, kept)',
      any(c['check'].startswith('rod stress') and c['status'] == 'fail' for c in Lg['S3']['checks']))

print('== kept as rows; rerun adds nothing; a changed input adds a revision ==')


def snap():
    return {c: {n: copy.deepcopy(r if isinstance(r, dict) else vars(r)) for n, r in T_(c).items()}
            for c in ('MechBeamStudy', 'MechBeamStrategyResult')}


n_studies = len(T_('MechBeamStudy'))
n_res = len(T_('MechBeamStrategyResult'))
per = len(S['results'])
check('8 study rows and 8 x %d strategy result rows, keyed <study>@r<rev>[:<strategy>]' % per,
      n_studies == 8 and n_res == 8 * per and all(':' in x and '@r' in x for x in T_('MechBeamStrategyResult')))
row = T_('MechBeamStudy')[S['row']]
check('the study row names its results; each result row names the study and revision',
      json.loads(g(row, 'result_refs_json')) == S['results'] and all(
          g(T_('MechBeamStrategyResult')[n], 'study_ref') == S['row'] and g(T_('MechBeamStrategyResult')[n], 'revision')
          == S['revision'] for n in S['results']))
before = snap()
again = study(**DUTIES[0])
check('rerun of the same inputs: same revision, nothing created, every row unchanged',
      again['revision'] == OUT[DUTIES[0]['study']]['revision'] and again['created'] == [] and snap() == before,
      str(again.get('created')))
changed = study(**dict(DUTIES[0], load_kg=20.0))
after = snap()
check('changed load (20 kg): a new revision, %d new rows, every earlier row untouched' % (per + 1),
      changed['revision'] != again['revision'] and len(changed['created']) == per + 1
      and all(after[c][n] == before[c][n] for c in before for n in before[c]))
check('the second revision has sequence 2', g(T_('MechBeamStudy')[changed['row']], 'sequence') == 2)

print('== comparison view (rows, side by side, rankings per single measure, no score) ==')
cmp_ = call_analysis(m, 'mech-beam-strategy-compare', {'study': DUTIES[0]['study']})
check('compare defaults to the latest revision (the 20 kg one) and lists both revisions',
      cmp_.get('ok') and cmp_['revision'] == changed['revision'] and len(cmp_['revisions']) == 2, str(cmp_.get('error')))
cmp1 = call_analysis(m, 'mech-beam-strategy-compare', {'study': DUTIES[0]['study'], 'revision': again['revision']})
check('compare of the first revision reproduces the study table from the kept rows',
      [v['key'] for v in cmp1['table']] == [v['key'] for v in S['table']] and all(
          a['delta_knob_mm'] == b['delta_knob_mm'] and a['grade'] == b['grade'] for a, b in zip(cmp1['table'], S['table'])))
rk = cmp1['rankings']
check('rankings: lightest, stiffest (both joint bounds), fewest parts, fewest bought, failing, not makeable; no score '
      'or winner field', all(k in rk for k in ('lightest', 'lightest_known_parts', 'stiffest_knob_joints',
                                                'stiffest_rigid_joints', 'fewest_parts', 'fewest_bought_parts',
                                                'failing_a_check', 'not_makeable'))
      and not any(k in cmp1 for k in ('score', 'winner', 'best')))

print('== as no-code solutions (the real engine) ==')
sol = {s['name']: s for s in SEED_BEAM_STRATEGY_SOLUTIONS}
trace = gb.execute(json.loads(sol['mech-run-beam-strategy-compare']['definition']), manager=m,
                   params={'study': DUTIES[0]['study'], 'revision': again['revision']})
ret = getattr(trace, 'final_return_value', None)
check('mech-run-beam-strategy-compare via SolutionExecutionEngine returns the same table',
      isinstance(ret, dict) and ret.get('revision') == again['revision'], str(ret)[:200])
trace = gb.execute(json.loads(sol['mech-run-beam-strategy-study']['definition']), manager=m, params=DUTIES[0])
ret = getattr(trace, 'final_return_value', None)
check('mech-run-beam-strategy-study via SolutionExecutionEngine: the same revision, nothing created',
      isinstance(ret, dict) and ret.get('revision') == again['revision'] and ret.get('created') == [], str(ret)[:200])

print('== refusals ==')
rf = study(**dict(DUTIES[0], load_basis=''))
check('no load basis: refused, naming load_basis', rf['ok'] is False and 'load_basis' in rf['knob'])
rf = study(**dict(DUTIES[0], material=''))
check('no material: refused (no default material)', rf['ok'] is False and 'material' in rf['knob'])
rf = study(**dict(DUTIES[0], knobs_json='{"youngs": 1}'))
check('an unknown knob is refused by name', rf['ok'] is False and 'youngs' in rf['error'])

print('== FEM cross-check (materialsScience fem_engine, 2-D elasticity) ==')
from materialsScience.engines import fem_engine as fe  # noqa: E402
if not fe.elastic_capability().get('available'):
    print(f'{SKIP}: FEM cross-check skipped: scikit-fem is not importable on this host')
else:
    fc = call_analysis(m, 'mech-beam-fem-cross-check', {'material': 'pla', 'condition': 'printed-Z', 'length_mm': 300,
                                                        'depth_mm': 30, 'load_n': 100, 'refines_json': '[20, 40, 80]'})
    # cite-1: pla printed-Z E = 2160 MPa (Bambu PLA Basic TDS V2.0, Z), was the knob 2800; nu 0.36 stays the bulk prior
    eb = 100 * 300 ** 3 / (3 * 2160 * (30 ** 3 / 12))
    tim = eb + 100 * 300 / ((5 / 6) * (2160 / (2 * 1.36)) * 30)
    print('     beam theory P L^3 / (3 E I) = 100 x 2.7e7 / (3 x 2160 x 2250) = %.4f mm; + shear P L / (5/6 G A) = '
          '%.4f mm; FEM %s' % (eb, tim, [(x['refine'], x['tip_mm']) for x in fc['runs']]))
    check('cantilever 300 x 30, P 100 N: Euler-Bernoulli = %.4f mm, Timoshenko = %.4f mm by hand' % (eb, tim),
          close(fc['euler_bernoulli_mm'], eb, 1e-6) and close(fc['timoshenko_mm'], tim, 1e-6))
    errs = [abs(x['vs_timoshenko']) for x in fc['runs']]
    check('FEM converges toward Timoshenko as the mesh is refined, within 2 %% at refine 80 (%s)' % [
        '%.2f %%' % (100 * e) for e in errs], errs == sorted(errs, reverse=True) and errs[-1] < 0.02)
    check('the composite FEM case is stated as not expressible (one material per domain)',
          'one material per domain' in fc['composite'])

print('== results by duty (for the record) ==')
for sname, o in OUT.items():
    print('  %s  rev %s  limit %.2f mm' % (sname, o['revision'], o['duty']['deflection_limit_mm']))
    for v in o['table']:
        print('    %-9s %-12s %-11s delta knob %-9s rigid %-9s mass(known) %-8s parts %-3s bought %-3s %s' % (
            v['key'], v['status'], v['grade'], v['delta_knob_mm'], v['delta_rigid_mm'], v['mass_known_g'],
            v['part_count'], v['bought_count'], ('FAILS: ' + '; '.join(v['fails'])) if v['fails'] else ''))

check('shopprofiles / voron were imported only by this selftest (mech does not import them)',
      not any(k.startswith('mech.') and 'shopprofiles' in k for k in sys.modules))

n = sum(_results)
print(f'\n{n}/{len(_results)} checks passed')
