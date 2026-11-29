"""
@module mech.mech_shelf_selftest

pfp-3 (EMBEDDED_PLAN_SET_REVIEW_R1 §4): the 600 x 300 x 800 shelf unit (mech-parametric-assembly generator
'shelf-unit', custom/furniture_units) with the ruled construction, spliced (custom/beam_splice through mech-beam-split),
tiled for the stated machine (agg-2, minimum honest version), and checked under the ruled load (10 kg per shelf beam;
custom/shelf_checks, kept as MechBeamStudy + MechBeamStrategyResult rows), with its manufacturing report.

Tree: core materials, mech seeds, extrusion presets, voron + shopprofiles machine rows through their manifests. The
tiles and the splits are for Dustin's machine now: the Prusa CORE One at Nova Labs (250 x 220 x 270 mm,
`novalabs-prusa-core-one-fdm`). MATERIAL VALUES ARE READ FROM THE CORE IN THE TEST and every expected number is
computed from them by the hand formula. Hand geometry (W 600, D 300, H 800, P 30, 3 levels):

  rails      x-rails (the shelf beams) 600 - 2 x 30 = 540; y-rails 300 - 60 = 240; mid rails 600 - 4 x 30 = 480
  tiles      area x 30..570 (540) x y 0..300 on a 250 x 220 bed: n_y = 1 gives 300 > 250 (no); n_y = 2 gives 150;
             n_x = 2 gives 270 > 250 (no); n_x = 3 gives 180: 180 <= 250 and 150 <= 220 -> 3 x 2 = 6 tiles per level;
             x seams 210 / 390 (gap 5.5: tiles 177.25, 174.5, 177.25 wide), y seam 150 (gap 1: 149.5 deep)
             every edge on a beam: x = 30 and 570 on the end joists (30..60, 540..570), x = 207.25 / 212.75 and
             387.25 / 392.75 on the seam joists (195..225, 375..405), y = 0 / 300 on the front / back rails, y = 149.5 /
             150.5 on the mid rail (135..165). XL / SV08 (360 / 350 square): 1 row x 2 columns = 2 tiles; Voron 0.2
             (120): 3 rows (100) x 5 columns (108) = 15 tiles.
  levels     three-way: rail bottoms 0, 385, 770 (the cube rings at 0 and H - P, the middle level on brackets);
             brackets: foot = bracket leg + 1 rounded up, then (foot + 770) / 2, 770
  posts      three-way 800 - 60 = 740 (between the cubes), brackets 800

  PYTHONPATH=.:modules python3 -m mech.mech_shelf_selftest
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


def close(a, b, rel=1e-6, abs_=1e-9):
    return a is not None and b is not None and abs(a - b) <= max(abs_, rel * abs(b))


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


MACHINES = [manifest_seed_pairs(x) for x in ('voron', 'shopprofiles')]
if None in MACHINES:
    print(f'{SKIP}: the machine modules (voron, shopprofiles) are not present: the shelf is split and tiled for real '
          f'machine rows')
    print('\n%d/%d checks passed' % (sum(_results), len(_results)))
    sys.exit(0)

with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from materialsScience import material_view as mv  # noqa: E402
from mech.custom import beam_mechanics as bm  # noqa: E402
from mech.custom import beam_splice as bs  # noqa: E402
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom import furniture_units as fu  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402

m = types.SimpleNamespace(objectTables={}, idList=[])
for c, rows in CORE.objectTables.items():
    m.objectTables[c] = dict(rows)
for n, _c, rows in mech_seed_pairs():
    if n in ('AnalysisDefinition', 'SolutionDefinition', 'MechMaterialOption', 'MechPartFamily', 'DimensionSource'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
m.objectTables['MechPartVariant'] = {v['name']: types.SimpleNamespace(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
m.objectTables['MechFeature'] = {f['name']: types.SimpleNamespace(**copy.deepcopy(f)) for f in SEED_FEATURES}
with contextlib.redirect_stdout(io.StringIO()):
    for n, cls, rows in MACHINES[0] + MACHINES[1]:
        if n in ('ManufacturingCapability', 'ManufacturingLimit', 'AccessProfile', 'ToolAccess'):
            m.objectTables.setdefault(n, {}).update({r['name']: cls(**r) for r in rows})
    ops.extrusion_refresh(m)
T = m.objectTables
G0 = 9.80665
C1 = 'novalabs-prusa-core-one-fdm'


def g(row, k, d=None):
    return row.get(k, d) if isinstance(row, dict) else getattr(row, k, d)


def core(material, prop, condition=''):
    h = mv.value(m, material, prop, condition=condition)
    return None if h is None or h.get('value') is None else float(h['value']) * (1e-6 if h.get('unit') in ('Pa', 'kg/m3')
                                                                                 else 1.0)


# ---------------------------------------------------------------------------------------------------------------------
print('== 1. tiles on the rail grid (agg-2, minimum honest version) ==')
tp = fu.tile_plan(600, 300, 30, 250, 220)
check('CORE One 250 x 220: 3 columns x 2 rows = 6 tiles; x seams 210 / 390, y seam 150; widths 177.25 / 174.5 / '
      '177.25, depth 149.5', tp['ok'] and (tp['n_x'], tp['n_y'], tp['count']) == (3, 2, 6)
      and tp['x_seams'] == [210.0, 390.0] and tp['y_seams'] == [150.0]
      and sorted({t['w'] for t in tp['tiles']}) == [174.5, 177.25] and {t['d'] for t in tp['tiles']} == {149.5},
      str(tp.get('rule')))
check('XL 360 x 360 and SV08 350 x 350: 2 tiles (one row of 300, two columns of 270); Voron 0.2 120 x 120: 3 rows of '
      '100 x 5 columns of 108 = 15', fu.tile_plan(600, 300, 30, 360, 360)['count'] == 2
      and fu.tile_plan(600, 300, 30, 350, 350)['count'] == 2
      and (fu.tile_plan(600, 300, 30, 120, 120)['n_x'], fu.tile_plan(600, 300, 30, 120, 120)['n_y']) == (5, 3))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. the shelf unit, both corner options ==')
U = {}
for corner in ('three-way', 'bracket'):
    U[corner] = quiet(call_analysis, m, 'mech-parametric-assembly', dict(
        generator='shelf-unit', corner=corner, tile_capability=C1, split_capability=C1))
    r = U[corner]
    print('     %s: %s %s' % (corner, r.get('assembly'), r.get('counts') or r.get('error')))
cube, brk = U['three-way'], U['bracket']
for name, r in (('three-way', cube), ('bracket', brk)):
    mem = r['members']
    roles = {}
    for k, v in mem.items():
        roles[v['role']] = roles.get(v['role'], 0) + 1
    check('%s: members by hand: 4 posts, 2 x-rails + 2 y-rails + 1 mid rail per level x 3 = 6 + 6 + 3, joists per '
          'level 2 end + 2 seams x 2 rows = 6 -> 18; 6 tiles x 3 = 18; 0 invalid joints' % name,
          r['ok'] and roles == {'post': 4, 'rail-x': 6, 'rail-y': 6, 'rail-mid': 3, 'joist': 18}
          and r['counts']['tiles'] == 18 and r['counts']['invalid_joints'] == 0,
          str((roles, r.get('counts'), r.get('invalid', [])[:3])))
check('lengths by hand: x-rails 540, y-rails 240, mid rails 480; posts 740 (three-way) / 800 (bracket)',
      all(v['length_mm'] == 540 for v in cube['members'].values() if v['role'] == 'rail-x')
      and all(v['length_mm'] == 240 for v in cube['members'].values() if v['role'] == 'rail-y')
      and all(v['length_mm'] == 480 for v in cube['members'].values() if v['role'] == 'rail-mid')
      and all(v['length_mm'] == 740 for v in cube['members'].values() if v['role'] == 'post')
      and all(v['length_mm'] == 800 for v in brk['members'].values() if v['role'] == 'post'))
foot = brk['layout']['foot_mm']
check('levels: three-way rail bottoms 0 / 385 / 770 (cube rings at 0 and 770, the middle on brackets: a three-way cube '
      'has no fourth face for a post continuing up); brackets %g / %g / 770 (foot = leg %.2f + 1, rounded up)' % (
          foot, (foot + 770) / 2, brk['layout']['bracket_leg_mm']),
      cube['layout']['levels_z'] == [0.0, 385.0, 770.0]
      and brk['layout']['levels_z'] == [foot, (foot + 770) / 2, 770.0]
      and foot == math.ceil(brk['layout']['bracket_leg_mm'] + 1) and cube['counts'].get('cubes') == 8
      and cube['counts'].get('brackets', 0) >= 8)
for name, r in (('three-way', cube), ('bracket', brk)):
    d = quiet(call_analysis, m, 'mech-assembly-dof', dict(assembly=r['assembly']))
    check('%s: mobility 0, one rigid group (every pair fully fixed: two screws per pair, cube screw + key per beam end, '
          'tile screws / clamps at two positions per joist)' % name,
          d.get('assembly_mobility') == 0 and len(d.get('groups') or []) == 1 and not d.get('under_constrained'),
          str((d.get('assembly_mobility'), len(d.get('groups') or []), (d.get('under_constrained') or [])[:2])))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. splices: the placement rule on every split member ==')
for name, r in (('three-way', cube), ('bracket', brk)):
    sp = r['splits']['members']
    split = {k: e for k, e in sp.items() if (e.get('pieces') or 1) > 1}
    inside = [(k, x) for k, e in split.items() for x in e['joints_mm'] if 0.4 * e['length_mm'] < x < 0.6 * e['length_mm']]
    print('     %s splits: %s' % (name, ', '.join('%s %s' % (k, e['lengths_mm']) for k, e in sorted(split.items()))))
    check('%s: every split ok; no splice strictly inside the middle fifth (0.4 L, 0.6 L) of its member; posts and '
          'x-rails are split (CORE One: standing 270, lying on the diagonal ~303)' % name,
          all(e['ok'] for e in sp.values()) and not inside
          and all((sp[k]['pieces'] or 1) >= 3 for k in sp if k.startswith('post-'))
          and all((sp[k]['pieces'] or 1) >= 2 for k in sp if k.startswith('rail-x-')),
          str(([(k, e.get('error')) for k, e in sp.items() if not e['ok']][:3], inside[:3])))
    check('%s: the posts carry core studs (a column: compression bears on the end faces); the x-rails a splice plate '
          'where their bottom face is slotted, else a core stud' % name,
          all(sp[k]['splice'] == 'core-stud' for k in sp if k.startswith('post-'))
          and all(sp[k]['splice'] == ('splice-plate' if sp[k]['up_face'] == 'N' else 'core-stud')
                  for k in sp if k.startswith('rail-x-')))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. the shelf check: beams, posts, creep (rows kept) ==')
RHO = core('pla', 'density')
for name, r in (('three-way', cube), ('bracket', brk)):
    sc = quiet(call_analysis, m, 'mech-shelf-unit-check', dict(
        assembly=r['assembly'], load_kg_per_beam=10.0, load_basis='ruling, Dustin 2026-11-28: 10 kg per beam'))
    check('%s: mech-shelf-unit-check ran and kept its rows (one MechBeamStudy, one MechBeamStrategyResult per case)' % name,
          sc.get('ok') and any(g(x, 'name') == sc['row'] for x in T['MechBeamStudy'].values())
          and all(any(g(x, 'name') == n for x in T['MechBeamStrategyResult'].values()) for n in sc['rows']),
          str(sc.get('error')))
    beams = [x for x in sc['results'] if x['case'].startswith('shelf-beam')]
    b0 = beams[0]
    E = core('pla', 'youngsModulus', b0['condition'])
    sec = bs.section(m, b0['profile'], b0['up_face'])[0]
    EI = E * sec['I']
    L = b0['span_mm']
    w = (10 * G0 + b0['load']['dead_g'] / 1000.0 * G0) / L
    ks = []
    for s_ in b0['splices']:
        d = bs.define(m, __import__('mech.custom.beam_strategy_study', fromlist=['Ledger']).Ledger(), s_['kind'],
                      b0['profile'], 'pla', b0['condition'], b0['up_face'], {})
        ks.append((s_['at_mm'], d['k_theta']))
    base = 5 * w * L ** 4 / (384 * EI)
    extra = sum((w * x * (L - x) / 2) * (x / 2 if x <= L / 2 else (L - x) / 2) / k for x, k in ks)
    EIe = EI / (1 + extra / base)
    hand = 5 * w * L ** 4 / (384 * EIe)
    check('%s, %s (%s, %s up, %s): w = (10 x 9.80665 + %.1f g x 9.80665 / 1000) / %g = %.6f N/mm; E I = %.1f x %.1f; '
          'splices %s; 1/EI_eff = (1/EI)(1 + %.6f / %.6f) -> EI_eff = %.6g; delta = 5 w L^4 / (384 EI_eff) = %.5f mm '
          '= the unit-load result' % (name, b0['case'], b0['profile'], b0['up_face'], b0['condition'],
                                      b0['load']['dead_g'], L, w, E, sec['I'], [s_['at_mm'] for s_ in b0['splices']],
                                      extra, base, EIe, hand),
          b0['status'] == 'evaluated' and close(b0['delta_mm'], hand, 1e-5) and close(b0['EI_eff'], EIe, 1e-5),
          str({k: b0.get(k) for k in ('delta_mm', 'EI_eff', 'EI', 'status', 'why')}))
    for x_ in beams:
        print('     %s %s: delta %s mm (limit %s), sigma_t %s MPa, grade %s; splices %s' % (
            name, x_['case'], x_.get('delta_mm'), x_.get('limit_mm'), x_.get('sigma_t_mpa'), x_.get('grade'),
            [(s_['at_mm'], s_['kind']) for s_ in x_['splices']]))
    post = next(x for x in sc['results'] if x['case'] == 'post')
    Ez = core('pla', 'youngsModulus', 'printed-Z')
    sN, sE = bs.section(m, post['profile'], 'N')[0], bs.section(m, post['profile'], 'E')[0]
    Imin = min(sN['I'], sE['I'])
    Lu = post['unbraced_mm']
    Pcr = math.pi ** 2 * Ez * Imin / (2.0 * Lu) ** 2
    check('%s post: L_u = the longest gap between restraints %s = %.1f mm; P_cr = pi^2 E I_min / (K L_u)^2 = pi^2 x %.1f '
          'x %.1f / (2.0 x %.1f)^2 = %.2f N (K = 2.0, sway, pinned at the floor; braced K = 1 shown: %.2f N); the '
          'post load %.2f N (a quarter of everything above the floor + its own weight, an assumption)' % (
              name, post['restraints_z'], Lu, Ez, Imin, Lu, Pcr, 4 * Pcr, post['P_post_n']),
          close(post['P_cr_n'], Pcr, 1e-5) and close(post['P_cr_braced_n'], 4 * Pcr, 1e-5)
          and close(Lu, max(b - a for a, b in zip(post['restraints_z'], post['restraints_z'][1:])), 1e-9))
    check('%s: the long-term line is present and INVALID for creep on every printed member (no creepModulus, no '
          'creepRuptureStrength)' % name, sc['long_term']['status'] == 'invalid'
          and all(c['status'] == 'invalid' and 'creepModulus' in c['missing'] for c in sc['long_term']['lines']))
    fcc, fcz = core('pla', 'compressiveStrength', b0['condition']), core('pla', 'compressiveStrength', 'printed-Z')
    bc = next(c for c in b0['checks'] if c['check'] == 'bending compression')
    pc = next(c for c in post['checks'] if 'splice in compression' in c['check'])
    sig_c = bm.m_max(L, dict(kind='udl', w=w)) * (sec['y_top'] - sec['y_c']) / sec['I']
    check('%s: compression is evaluated exactly when the core holds a compressive strength (read now: %s MPa %s, %s MPa '
          'printed-Z): beam top fibre M c / I = %.4f MPa; post splice end bearing P / A = %.2f / %.2f = %.5f MPa; else '
          'not-evaluated, named' % (name, fcc, b0['condition'], fcz, sig_c, post['P_post_n'], sN['A'],
                                     post['P_post_n'] / sN['A']),
          close(bc['demand'], sig_c, 1e-4) and close(pc['demand'], post['P_post_n'] / sN['A'], 1e-4)
          and (bc['status'] == ('not-evaluated' if fcc is None else ('pass' if sig_c <= fcc else 'fail')))
          and (pc['status'] == ('not-evaluated' if fcz is None else ('pass' if post['P_post_n'] / sN['A'] <= fcz
                                                                     else 'fail'))), str((bc, pc)))
    check('%s: mech-assembly-reactions was run and gives no reaction numbers for this redundant frame (verdict %s); the '
          'stated simple distribution is used instead, labelled' % (name, sc['reactions'].get('verdict')),
          sc['reactions'].get('run') and sc['reactions'].get('verdict') != 'determinate'
          and 'ASSUMPTION' in post['load']['basis'])
    print('     fastening: %s' % [(f['kind'], f['grade']) for f in sc['fastening']])
    U[name + ':check'] = sc

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 5. the manufacturing report under dustin and starter-voron-0.2 ==')
for name, r in (('three-way', cube), ('bracket', brk)):
    rd = quiet(call_analysis, m, 'mech-manufacturing-report', dict(assembly=r['assembly'], profile='dustin'))
    rv = quiet(call_analysis, m, 'mech-manufacturing-report', dict(assembly=r['assembly'], profile='starter-voron-0.2'))
    print('     %s dustin: %s' % (name, rd.get('words')))
    print('     %s starter-voron-0.2: %s' % (name, rv.get('words')))
    inst = len([i for i in T['MechPartInstance'].values() if g(i, 'assembly_ref') == r['assembly']])
    hw = sum(h['quantity'] for p in rd['parts'] for b in p.get('as_built') or [] for h in b['hardware'])
    check('%s report: part instances %d + splice hardware %d = %d; printed + bought = that total; known mass = the sum '
          'of its lines + the splice hardware of known mass' % (name, inst, hw, inst + hw),
          rd['totals']['instances'] == inst + hw and rd['totals']['printed'] + rd['totals']['bought'] == inst + hw)
    posts = [p for p in rd['parts'] if any('post-' in i for b in p.get('as_built') or [] for i in [b['instance']])]
    check('%s, dustin now: a post is %s pieces on the CORE One (standing, printed-Z); every printed part makeable now' % (
          name, posts[0]['scenarios']['now']['pieces'] if posts else '?'),
          posts and posts[0]['scenarios']['now']['pieces'] == math.ceil(posts[0]['as_built'][0]['pieces'])
          and not rd['totals']['not_makeable']['now'], str(rd['totals']['not_makeable']))
    pv = [p for p in rv['parts'] if any('post-' in b['instance'] for b in p.get('as_built') or [])]
    Lpost = 740 if name == 'three-way' else 800
    check('%s, starter-voron-0.2: a post would be ceil(%d / 120) = %d standing pieces (the node, split for the CORE One, '
          'says so)' % (name, Lpost, math.ceil(Lpost / 120)),
          pv and pv[0]['scenarios']['now']['pieces'] == math.ceil(Lpost / 120.0) and 'note' in pv[0]['scenarios']['now'])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
