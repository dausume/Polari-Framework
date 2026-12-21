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
    # mid_joist_plate 'shared' (the default since 2026-11-29): per level the 2 seam joists x 2 rows meet the mid rail
    # (y 135..165) from either side at x 210 and 390: one plate each, holes (x -+ 10, 150) in the rail and (x, 150 -+ 25),
    # (x, 150 -+ 45) in the joists -> 36 x 106 (x -+ 18, y 150 -+ 53), 6 per unit; every joist body overlap-checked: none
    smp = [x for lv in r['layout']['levels'] for x in lv['shared_mid_plates']]
    check('%s: 6 shared mid-rail plates (2 per level), each 36 x 106 centred on (210 | 390, 150) by hand, holding the mid '
          'rail and both seam joists; no joist body overlaps another (joist_overlaps empty)' % name,
          len(smp) == 6 and r['counts'].get('shared-mid-plates') == 6
          and sorted({x['box'][0] for x in smp}) == [210.0, 390.0]
          and all(close(x['box'][1], 150.0) and close(x['box'][2], 36.0) and close(x['box'][3], 106.0) for x in smp)
          and all(len(x['joists']) == 2 and x['rail'].startswith('rail-mid-') for x in smp)
          and r['layout']['joist_overlaps'] == [], str(smp[:1]))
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

# mid_joist_plate='separate' (each seam joist end its own plate, as before 2026-11-29): the same assembly name as
# before the parameter existed (recorded from the generator at commit 583d2076d), the same mass; the overlap check now
# runs on every joist, so the two 36 x 61 plates under the mid rail (y 150 - 53 .. 150 + 8 and 150 - 8 .. 150 + 53:
# 16 mm overlap) come out as one invalid joint per pair: 2 seams x 3 levels = 6
OLD = {'three-way': ('pa-shelf-unit@3517a9d8abbb', 9938.46), 'bracket': ('pa-shelf-unit@d43f2455cfe5', 10186.06)}
for corner in ('three-way', 'bracket'):
    S_ = quiet(call_analysis, m, 'mech-parametric-assembly', dict(
        generator='shelf-unit', corner=corner, tile_capability=C1, split_capability=C1, mid_joist_plate='separate'))
    U[corner + ':separate'] = S_
    coll = [x for x in S_.get('invalid', []) if x['joint'].endswith('-collision')]
    sh = U[corner]
    print('     %s separate: %s, %d invalid; shared: %s' % (corner, S_.get('assembly'), len(coll), sh['assembly']))
    check('%s, mid_joist_plate=separate: the assembly of before (%s, %.2f g); 6 invalid joints, each plate-join-L-K1s '
          'overlapping plate-join-L-K0e under the mid rail; shared (default) is a new name, %.2f g lighter (%d fewer '
          'plates, %d fewer fastener instances)' % (
              corner, OLD[corner][0], OLD[corner][1], S_.get('mass_g', 0) - sh['mass_g'],
              S_['counts'].get('joint-plates', 0) - sh['counts'].get('joint-plates', 0),
              S_['counts']['fasteners'] - sh['counts']['fasteners']),
          S_.get('ok') and S_['assembly'] == OLD[corner][0] and close(S_['mass_g'], OLD[corner][1], 1e-9, 0.005)
          and S_['counts']['invalid_joints'] == len(coll) == 6
          and sorted(x['body'] for x in coll) == sorted('plate-join-%d-%d1s' % (li, k) for li in range(3) for k in range(2))
          and all('plate-join-%s0e' % x['body'][len('plate-join-'):-2] in x['why'] for x in coll)
          and sh['assembly'] != S_['assembly'] and sh['counts']['invalid_joints'] == 0
          and S_['counts'].get('joint-plates', 0) - sh['counts'].get('joint-plates', 0) == 6
          and S_['counts']['fasteners'] - sh['counts']['fasteners'] == 36 and S_['mass_g'] > sh['mass_g'],
          str((S_.get('assembly'), S_.get('counts'), coll[:2])))
    d = quiet(call_analysis, m, 'mech-assembly-dof', dict(assembly=S_['assembly']))
    check('%s separate: mobility %s by mech-assembly-dof (the overlap is a placement fault, not a missing joint)' % (
        corner, d.get('assembly_mobility')), d.get('assembly_mobility') == 0)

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
    check('%s: mech-assembly-reactions on its stored ground (one cube or post) gives no reaction numbers for this '
          'redundant frame (verdict %s)' % (name, sc['reactions'].get('verdict')),
          sc['reactions'].get('run') and sc['reactions'].get('verdict') != 'determinate')
    fr = post['frame']
    if name == 'three-way':
        check('three-way without corner feet: the frame is not solved (it stands on screw heads under the bottom joist '
              'plates, asi-2: knob corner_feet); the quarter rule is used, labelled an ASSUMPTION, and is the reported '
              'quarter value', fr['solved'] is False and fr['knob'] == 'corner_feet'
              and 'ASSUMPTION' in post['load']['basis'] and post['P_post_n'] == post['P_post_quarter_n'], str(fr))
    else:
        W = fr.get('total_weight_n') or 0.0
        sums = {b: sum(v.values()) for b, v in (fr.get('posts') or {}).items()}
        check('bracket: the frame is SOLVED on its four posts standing on the floor (cft-8b); a cut just above the '
              'floor crosses only the posts, so by statics the four post compressions sum to the whole weight %.4f N '
              'at both ends of the GJ bracket (%s); the post load is the largest, %.4f N; by symmetry it equals the '
              'quarter rule %.4f N, kept beside it' % (W, {b: round(x, 4) for b, x in sums.items()},
                                                         post['P_post_n'], post['P_post_quarter_n']),
              fr['solved'] and 'SOLVED' in post['load']['basis'] and set(sums) == {'stiff', 'soft'}
              and all(close(x, W, 1e-7) for x in sums.values())
              and close(post['P_post_n'], max(max(v.values()) for v in fr['posts'].values()), 1e-6)
              and close(post['P_post_n'], post['P_post_quarter_n'], 1e-6), str(fr)[:400])
        oc = {c['check']: c for c in post['checks']}
        check('bracket: the floor friction the frame needs (%.4f) and the post bending from frame action (%.4f N*m) are '
              'open checks, named, not passed' % (fr.get('friction_needed_max', -1), fr.get('post_bending_max_nm', -1)),
              oc['floor friction (the feet held sideways)']['status'] == 'not-evaluated'
              and oc['post bending from frame action']['status'] == 'not-evaluated' and post['grade'] != 'valid')
    print('     fastening: %s' % [(f['kind'], f['grade']) for f in sc['fastening']])
    fz = sc['fastening']
    if fr.get('solved'):
        kinds = {f['kind'] for f in fz}
        check('%s: cft-8c: the fastening checks take the SOLVED joint loads (or a proven group LOWER BOUND), per kind '
              'the joints with the largest shear and the largest tension; every fastened joint has a load (%s)' % (
                  name, sorted(kinds)),
              fz and all(f['load_basis'].startswith(('SOLVED', 'LOWER BOUND')) for f in fz)
              and all(f['joints_not_determined'] == 0 for f in fz)
              and {'bracket post leg', 'bracket rail leg', 'plate', 'tile'} <= kinds,
              str([(f['kind'], f.get('error'), f.get('load_basis', '')[:60]) for f in fz])[:600])
    else:
        check('%s: the frame is not solved, so the fastening checks keep the stated simple distribution, labelled an '
              'ASSUMPTION (R = w L / 2 per screw)' % name,
              fz and all(f['load_basis'].startswith('ASSUMPTION') for f in fz), str(fz)[:400])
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

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 6. the shelf tiles under mech-panel-load-check (fixed 2026-11-29) and the shared support options ==')
GR = 9.80665


def tile_four_edge(a_short, b_long, E_, nu_, t_=4.0):
    """by hand: simply supported plate, uniform load, w = alpha q a^4 / D, alpha by linear interpolation in
    Timoshenko & Woinowsky-Krieger Table 8 (b/a 1.0 .. 2.0 by 0.1: 0.00406, 0.00485, 0.00564, 0.00638, 0.00705,
    0.00772, 0.00830, 0.00883, 0.00931, 0.00974, 0.01013); allowable = (a / 200) / w at 1 kg."""
    tab = [0.00406, 0.00485, 0.00564, 0.00638, 0.00705, 0.00772, 0.00830, 0.00883, 0.00931, 0.00974, 0.01013]
    r = b_long / a_short
    k = min(int((r - 1.0) / 0.1), 9)
    alpha = tab[k] + (r - 1.0 - 0.1 * k) / 0.1 * (tab[k + 1] - tab[k])
    D_ = E_ * t_ ** 3 / (12 * (1 - nu_ ** 2))
    return (a_short / 200.0) / (alpha * (GR / (a_short * b_long)) * a_short ** 4 / D_), alpha


t00 = quiet(call_analysis, m, 'mech-panel-load-check', dict(assembly=cube['assembly'], panel='tile-0-00', load_kg=2.0))
mvt = t00['material_values']
sp00 = t00['supports']['spans']
h00, al00 = tile_four_edge(105 + 4.0, 135 + 4.0, mvt['E_mpa'], mvt['nu'])
print('     %s' % t00['words'])
check('tile-0-00 (177.25 x 149.5 x 4): its supports read from the geometry, each support holding only the edges ACROSS '
      'its long direction: x between the end joist (x 30..60) and the seam joist (195..225) = 135, y between the front '
      'rail (0..30) and the mid rail (135..165) = 105 -> four-edge; the plate 109 x 139 (L = clear + 2 min(t/2, '
      'bearing/2)): allowable by hand (alpha %.5f) %.3f kg, the check %.3f kg (deflection). It was 1324.89 kg: the mid '
      'rail and the end joist were read as x-edge supports too, so both clear spans came out 0' % (
          al00, h00, t00['allowable_udl_kg']),
      t00['mode'] == 'four-edge' and sp00['x']['clear_span_mm'] == 135 and sp00['y']['clear_span_mm'] == 105
      and close(t00['allowable_udl_kg'], h00, rel=1e-2) and t00['governing'] == 'deflection')
I_strip = 177.25 * 4 ** 3 / 12
strip1 = (109 / 200.0) / (5 * GR * 109 ** 3 / (384 * mvt['E_mpa'] * I_strip))
check('for comparison, the same tile as a one-way strip over y (L 109, b 177.25, I %.1f): %.3f kg by hand; the four '
      'edges raise it to %.3f kg' % (I_strip, strip1, t00['allowable_udl_kg']), strip1 < t00['allowable_udl_kg'])
tg = quiet(call_analysis, m, 'mech-panel-load-check', dict(assembly=cube['assembly'], panel='governing', load_kg=2.0))
hg, alg = tile_four_edge(109.0, 150 + 4.0, mvt['E_mpa'], mvt['nu'])
check('panel=governing: all 18 tiles checked; the governing tile is a middle-column one (%s: its x span between the '
      'seam joists is 375 - 225 = 150): by hand (plate 109 x 154, alpha %.5f) %.3f kg, the check %.3f kg; the corner '
      'tiles %.3f kg' % (tg['panel'], alg, hg, tg['allowable_udl_kg'], t00['allowable_udl_kg']),
      len(tg['per_panel']) == 18 and tg['panel'].startswith('tile-') and tg['panel'].split('-')[2][0] == '1'
      and close(tg['allowable_udl_kg'], hg, rel=1e-2)
      and tg['allowable_udl_kg'] == min(x['allowable_kg'] for x in tg['per_panel']))
SJ = quiet(call_analysis, m, 'mech-parametric-assembly', dict(
    generator='shelf-unit', corner='three-way', tile_capability=C1, split_capability=C1, support_joists=1))
if SJ.get('ok'):
    tj = quiet(call_analysis, m, 'mech-panel-load-check', dict(assembly=SJ['assembly'], panel='tile-0-00', load_kg=2.0))
    sub = (135 - 30) / 2.0 + 4.0
    hj, alj = tile_four_edge(min(sub, 109.0), max(sub, 109.0), mvt['E_mpa'], mvt['nu'])
    print('     support_joists=1: %s' % tj.get('words'))
    coll = [x for x in SJ['invalid'] if 'overlaps' in x['why']]
    smj = [x for lv in SJ['layout']['levels'] for x in lv['shared_mid_plates'] if '-c' in x['occ']]
    check('shelf, support_joists=1: one more 30-4-sloped joist under each tile column (x 127.5 in column 0), joined '
          'like the seam joists; at the mid rail the two halves share one plate (mid_joist_plate shared, the default): '
          '%d shared support-joist plates (3 columns x 3 levels = 9), %d invalid joints (was 9: the two plates '
          'overlapped); the tile check reads the joist as an interior support of the x span (sub-spans %s) -> '
          'the plate %.1f x 109 by hand %.3f kg: the check %.3f kg (%s)' % (
              len(smj), SJ['counts']['invalid_joints'], tj['supports']['spans']['x'].get(
                  'sub_spans_mm'), sub, hj, tj['allowable_udl_kg'], tj['governing']),
          SJ['counts']['invalid_joints'] == len(coll) == 0 and len(smj) == 9
          and tj['supports']['spans']['x'].get('sub_spans_mm') == [52.5, 52.5]
          and tj['allowable_udl_kg'] > t00['allowable_udl_kg']
          and (close(tj['allowable_udl_kg'], hj, rel=1e-2) or tj['governing'].startswith('joist')))
else:
    check('shelf, support_joists=1 generated', False, SJ.get('error'))
SJs = quiet(call_analysis, m, 'mech-parametric-assembly', dict(
    generator='shelf-unit', corner='three-way', tile_capability=C1, split_capability=C1, support_joists=1,
    mid_joist_plate='separate'))
colls = [x for x in SJs.get('invalid', []) if 'overlaps' in x['why']]
check('shelf, support_joists=1 with mid_joist_plate=separate: the 9 support-joist plate overlaps of before (named by '
      'place_joists, the mid rail or the other plate) plus the 6 seam-joist ones the check now finds = %d invalid' %
      (SJs.get('counts') or {}).get('invalid_joints', -1),
      SJs.get('ok') and SJs['counts']['invalid_joints'] == len(colls) == 15
      and sum(1 for x in colls if '-c' in x['body']) == 9
      and sum(1 for x in colls if x['body'].startswith('plate-join-') and '-c' not in x['body']) == 6,
      str((SJs.get('error'), [x['body'] for x in colls][:16])))
SR = quiet(call_analysis, m, 'mech-parametric-assembly', dict(
    generator='shelf-unit', corner='bracket', tile_capability=C1, split_capability=C1, rib_count=3, rib_width_mm=4,
    rib_depth_mm=10))
if SR.get('ok'):
    tr = quiet(call_analysis, m, 'mech-panel-load-check', dict(assembly=SR['assembly'], panel='tile-0-00', load_kg=2.0))
    A1, y1, A2, y2 = 177.25 * 4, 10.0 + 2.0, 3 * 4 * 10, 5.0          # plate centroid at rib depth + t / 2
    yc = (A1 * y1 + A2 * y2) / (A1 + A2)
    Ir = 177.25 * 64 / 12 + A1 * (y1 - yc) ** 2 + 3 * 4 * 1000 / 12 + A2 * (y2 - yc) ** 2
    rib1 = (109 / 200.0) / (5 * GR * 109 ** 3 / (384 * mvt['E_mpa'] * Ir))
    check('shelf (bracket corners), rib_count=3 (4 x 10) in every tile recipe, along y over the clear span 105: 0 '
          'invalid joints; the four-edge ribbed tile is the higher of two lower bounds, the plain four-edge plate %.3f '
          'and the ribbed one-way strip by hand (I %.1f) %.3f kg: the check %.3f kg (bounds %s)' % (
              h00, Ir, rib1, tr['allowable_udl_kg'], tr.get('bounds')),
          SR['counts']['invalid_joints'] == 0 and close(tr['allowable_udl_kg'], max(h00, rib1), rel=1e-2)
          and tr.get('bounds') is not None)
else:
    check('shelf (bracket), rib_count=3 generated', False, SR.get('error'))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
