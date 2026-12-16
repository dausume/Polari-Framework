"""mpe-2 selftest: FieldResultSet + VTU writer/reader, the refusal list, and the producer fixtures.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_field_results

Every expected number is computed by hand in the comment beside it (MULTIPHYSICS_ENGINE_PLAN.md §7.1). Files are written
to a fresh temporary directory; nothing outside it is touched.
"""
import copy
import json
import math
import os
import shutil
import tempfile

import numpy as np

from materialsScience import field_fixtures as ff
from materialsScience import field_results as fr

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def close(a, b, rel=1e-9):
    return abs(a - b) <= rel * max(abs(a), abs(b), 1e-300)


def main():
    tmp = tempfile.mkdtemp(prefix='field-results-selftest-')
    try:
        run(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


def _minimal(tmp):
    """A two-triangle unit square with one point scalar and one cell vector: the base the refusal cases mutate."""
    pts = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], dtype=float)
    tris = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
    m = {'name': 'minimal', 'run_ref': 'selftest', 'step': 0, 'sample': {'kind': 'static', 'time_s': None},
         'dimension': '2d-planar', 'reduction': {}, 'frame': fr.planar_frame(),
         'fields': [fr.field('T_K', 'K', 'point'), fr.field('q_W_m2', 'W/m2', 'cell', kind='vector')],
         'solver': {'tier': 'T0', 'library': 'selftest', 'version': '1', 'linearity': 'linear', 'method': 'hand'},
         'accountability': {'level': 'AP1', 'points': {'AP1': {'state': 'passed', 'reason': 'stated'}}},
         'labels': []}
    arrays = {'T_K': np.array([300.0, 301.0, 302.0, 303.0]), 'q_W_m2': np.array([[1.0, 0, 0], [0, 1.0, 0]])}
    return m, pts, tris, arrays


def run(tmp):
    # ---- curl of a linear A_z is exact: A = 2 + 3x - 5y -> B = (dA/dy, -dA/dx, 0) = (-5, -3, 0) on every triangle
    pts, tris = fr.structured_triangles(0.0, 1.0, 0.0, 2.0, 3, 4)
    a = 2 + 3 * pts[:, 0] - 5 * pts[:, 1]
    b = fr.curl_az(pts, tris, a)
    check('curl_az of A = 2 + 3x - 5y is (-5, -3, 0) on all 24 cells',
          b.shape == (24, 3) and np.allclose(b, [-5.0, -3.0, 0.0], rtol=0, atol=1e-12), b[:2])
    check('structured_triangles 3 x 4 -> 20 points, 24 triangles, z = 0', pts.shape == (20, 3) and
          tris.shape == (24, 3) and not np.any(pts[:, 2]))

    # ---- accountability level: AP1 passed, AP2 not-applicable, AP3 not-yet -> AP2; nothing -> AP0; a gap stops it
    check('level AP2 from passed / n-a / not-yet', fr.accountability_level(
        {'AP1': {'state': 'passed'}, 'AP2': {'state': 'not-applicable'}, 'AP3': {'state': 'not-yet'}}) == 'AP2')
    check('level AP0 with no points', fr.accountability_level({}) == 'AP0')
    check('level AP1 when AP2 is missing even if AP3 passed', fr.accountability_level(
        {'AP1': {'state': 'passed'}, 'AP3': {'state': 'passed'}}) == 'AP1')

    # ---- minimal write / read round trip
    m, p, t, arr = _minimal(tmp)
    w = fr.write_field_result(tmp, m, p, t, arr)
    check('minimal result writes', w['ok'], w.get('error'))
    r = fr.read_field_result(w['manifest_path'])
    check('minimal result reads back', r['ok'], r.get('error'))
    check('point scalar round-trips exactly', r['ok'] and np.array_equal(r['arrays']['T_K'], arr['T_K']))
    check('cell vector round-trips exactly', r['ok'] and np.array_equal(r['arrays']['q_W_m2'], arr['q_W_m2']))
    check('manifest carries format, sha256, file, meshio version', all(
        k in w['manifest'] for k in ('format', 'sha256', 'file', 'meshio_version')))
    w2 = fr.write_field_result(os.path.join(tmp, 'again'), m, p, t, arr)
    check('same input -> same bytes (sha256 is reproducible)', w2['ok'] and w2['sha256'] == w['sha256'])
    # review 2026-12-15 item 3: a different result under an existing name is refused; the earlier pair stays
    _before = (fr._sha256(w['vtu']), open(w['manifest_path']).read())
    arr_b = {k: v.copy() for k, v in arr.items()}
    arr_b['T_K'] = arr_b['T_K'] + 1.0
    w3 = fr.write_field_result(tmp, m, p, t, arr_b)
    check('a different result under the same name is refused, not overwritten',
          not w3['ok'] and 'name-collision' in w3.get('problems', []))
    check('and the earlier pair is unchanged and still reads',
          (fr._sha256(w['vtu']), open(w['manifest_path']).read()) == _before
          and fr.read_field_result(w['manifest_path'])['ok'])
    w4 = fr.write_field_result(tmp, m, p, t, arr)
    check('the same result again is reused, not rewritten', w4['ok'] and w4.get('reused'))
    mi = dict(m, inputs={'current_a': 1.0})
    mj = dict(m, inputs={'current_a': 2.0})
    wi = fr.write_field_result(tmp, mi, p, t, arr)
    wj = fr.write_field_result(tmp, mj, p, t, arr_b)
    check('stated inputs give each run its own name under one display name',
          wi['ok'] and wj['ok'] and wi['manifest']['name'] != wj['manifest']['name']
          and wi['manifest']['display_name'] == wj['manifest']['display_name'] == m['name']
          and fr.FieldResultSet(**wi['row']).run_id == wi['manifest']['run_id'])
    # task 2026-12-15 (c): both same-name pairs stay on disk, each with its own run id and its own stated inputs
    _ri, _rj = fr.read_field_result(wi['manifest_path']), fr.read_field_result(wj['manifest_path'])
    check('same display name: both VTU/JSON pairs exist and read back, distinct run ids, each with its own inputs',
          wi['ok'] and wj['ok'] and _ri['ok'] and _rj['ok']
          and all(os.path.exists(x) for x in (wi['vtu'], wi['manifest_path'], wj['vtu'], wj['manifest_path']))
          and len({wi['vtu'], wj['vtu'], wi['manifest_path'], wj['manifest_path']}) == 4
          and _ri['manifest']['run_id'] != _rj['manifest']['run_id']
          and _ri['manifest']['inputs'] == {'current_a': 1.0} and _rj['manifest']['inputs'] == {'current_a': 2.0}
          and np.array_equal(_ri['arrays']['T_K'], arr['T_K']) and np.array_equal(_rj['arrays']['T_K'], arr_b['T_K']))
    row = fr.FieldResultSet(**w['row'])
    check('FieldResultSet row constructs from the write', row.name == 'minimal' and row.sha256 == w['sha256']
          and row.sample_kind == 'static' and row.file_ref.endswith('minimal.vtu'))

    # ---- the refusal list: each case is the minimal result with ONE thing wrong
    def refused(label, mutate, expect):
        mm, pp, tt, aa = _minimal(tmp)
        mm, pp, tt, aa = copy.deepcopy(mm), pp.copy(), tt.copy(), {k: v.copy() for k, v in aa.items()}
        mutate(mm, pp, tt, aa)
        res = fr.write_field_result(os.path.join(tmp, 'refused'), mm, pp, tt, aa)
        check('refuses: ' + label, not res['ok'] and expect in res.get('error', ''), res.get('error'))

    refused('NaN in a field', lambda m, p, t, a: a['T_K'].__setitem__(1, float('nan')), 'non-finite')
    refused('a field without its unit', lambda m, p, t, a: m['fields'][0].pop('unit'), 'needs unit')
    refused('a cell array the length of the points',
            lambda m, p, t, a: a.__setitem__('q_W_m2', np.zeros((4, 3))), 'shape')
    refused('a declared array that is missing', lambda m, p, t, a: a.pop('T_K'), 'declared but missing')
    refused('an undeclared array', lambda m, p, t, a: a.__setitem__('extra', np.zeros(4)), 'not declared')
    refused('time_s on a static sample', lambda m, p, t, a: m['sample'].__setitem__('time_s', 0.5), 'time_s null')
    refused('a transient sample without time_s',
            lambda m, p, t, a: m['sample'].__setitem__('kind', 'transient'), 'finite time_s')
    refused('a static sweep without its label',
            lambda m, p, t, a: m['sample'].update(kind='static-sweep', sweep_ref='s'), 'independent static solves')
    refused('millimetres', lambda m, p, t, a: m['frame'].__setitem__('length_unit', 'mm'), 'length_unit')
    refused('connectivity past the points', lambda m, p, t, a: t.__setitem__((1, 2), 9), 'do not exist')
    refused('a zero-area triangle', lambda m, p, t, a: t.__setitem__(1, [0, 1, 1]), 'degenerate')
    refused('a 2-D point off z = 0', lambda m, p, t, a: p.__setitem__((2, 2), 0.1), 'third point column 0')
    refused('a level its points do not support',
            lambda m, p, t, a: m['accountability'].__setitem__('level', 'AP3'), 'does not follow')
    refused('an AP without a reason',
            lambda m, p, t, a: m['accountability']['points']['AP1'].pop('reason'), 'needs a state')
    refused('no run or model reference', lambda m, p, t, a: m.pop('run_ref'), 'model_ref or run_ref')
    refused('a vector with 2 components',
            lambda m, p, t, a: m['fields'][1].__setitem__('components', ['x', 'y']), '3 components')
    refused('a band name outside the four',
            lambda m, p, t, a: m['fields'][0].__setitem__('bands', ['err']), 'band')
    refused('a declared band whose array is absent',
            lambda m, p, t, a: m['fields'][0].__setitem__('bands', ['tol_lo']), 'T_K__tol_lo is declared')

    def axisym_no_label(m, p, t, a):
        m['dimension'], m['frame'] = '2d-axisymmetric', fr.axisymmetric_frame()
        m['fields'][1]['basis'], m['fields'][1]['components'] = 'cylindrical', ['r', 'theta', 'z']
    refused('axisymmetric without the "revolved" render label', axisym_no_label, 'render_labels')

    def axisym_cartesian(m, p, t, a):
        axisym_no_label(m, p, t, a)
        m['render_labels'] = [fr.REVOLVED_LABEL]
        m['fields'][1]['basis'] = 'cartesian'
    refused('an axisymmetric vector in a Cartesian basis', axisym_cartesian, '(r, theta, z)')

    # tampering after writing: the reader refuses on the hash
    with open(w['vtu'], 'ab') as fh:
        fh.write(b' ')
    r = fr.read_field_result(w['manifest_path'])
    check('reader refuses a VTU changed after writing', not r['ok'] and 'hash' in r['error'], r.get('error'))

    # ---- the fixtures
    out = ff.write_fixtures(os.path.join(tmp, 'fixtures'))
    check('all five fixtures written', out['ok'] and len(out['written']) == 5, out.get('refused'))
    got = {}
    for wr in out['written']:
        rd = fr.read_field_result(wr['manifest'])
        got[rd['manifest']['name'] if rd['ok'] else wr['fixture']] = rd
        check('fixture %s reads back clean' % wr['fixture'], rd['ok'], rd.get('error'))

    # F1: the engine's peak |B| is the max over quadrature points of |grad A_z|; for P1 that gradient is constant per
    # triangle, so the max of |curl A_z| over cells must equal it.
    f1 = got['F1-magnetic-vector']
    bmag = np.linalg.norm(f1['arrays']['B_T'], axis=1)
    check('F1 max |B| from curl equals the engine peakBT',
          close(float(bmag.max()), f1['manifest']['check']['peakBT_engine'], 1e-9),
          (bmag.max(), f1['manifest']['check']['peakBT_engine']))
    check('F1 peak B 0.38 T stays under 1.2 T (linear solve not past the knee)', bmag.max() < 1.2)
    check('F1 region map: air, iron, both coil sides all present',
          set(np.unique(f1['arrays']['region_id']).tolist()) == {0, 1, 2, 3})
    check('F1 B is a cell field, A_z a point field', f1['arrays']['B_T'].shape == (len(f1['cells']), 3) and
          f1['arrays']['A_z_Wb_m'].shape == (len(f1['points']),))
    check('F1 level AP1 (AP2 not-yet, stated)', f1['manifest']['accountability']['level'] == 'AP1')

    # F2: q = 3e6 W/m3, t = 0.02 m, k = 15 -> peak rise q t^2 / 8k = 3e6 * 4e-4 / 120 = 10 K at x = 0.01 (a node:
    # 20 divisions of 0.02 m). Band: k*1.05 -> 10/1.05 = 9.5238 K; k*0.95 -> 10/0.95 = 10.5263 K.
    f2 = got['F2-thermal-gradient']
    mid = np.isclose(f2['points'][:, 0], 0.01)
    check('F2 peak T = 310 K at the mid-plane', mid.any() and np.allclose(f2['arrays']['T_K'][mid], 310.0))
    check('F2 tolerance band 309.524 .. 310.526 K at the mid-plane',
          np.allclose(f2['arrays']['T_K__tol_lo'][mid], 300 + 10 / 1.05) and
          np.allclose(f2['arrays']['T_K__tol_hi'][mid], 300 + 10 / 0.95))
    check('F2 faces held at 300 K', np.allclose(f2['arrays']['T_K'][np.isclose(f2['points'][:, 0], 0.0)], 300.0))
    check('F2 uncertainty band absent (not assessed), not zero',
          not any(k.startswith('T_K__unc') for k in f2['arrays']))
    check('F2 peak equals the slab_conduction cell (q t^2 / 8k)', close(
        f2['manifest']['check']['slab_conduction_cell']['source_peak_rise_K'], 10.0, 1e-12) and
        close(f2['manifest']['check']['peak_rise_K'], 10.0, 1e-12), f2['manifest']['check'])
    # flux at a centroid x: -q (t/2 - x); left of mid it points -x (outward), right of mid +x
    xc = f2['points'][f2['cells']].mean(axis=1)[:, 0]
    check('F2 heat flux -q (t/2 - x) at every centroid, outward from the mid-plane',
          np.allclose(f2['arrays']['q_W_m2'][:, 0], -3e6 * (0.01 - xc)))

    # F3: B0 = mu0 N I / L = 4 pi e-7 * 400 * 1.5 / 0.2 = 1.2 pi e-3... = 3.7699e-3 T; curl(-B0 x) = (0, B0, 0)
    f3 = got['F3-uniform-vector']
    b0 = 4e-7 * math.pi * 400 * 1.5 / 0.2
    check('F3 B0 = 3.7699 mT', close(f3['manifest']['check']['B0_T'], b0) and abs(b0 - 3.7699e-3) < 1e-7)
    check('F3 every cell B = (0, B0, 0)', np.allclose(f3['arrays']['B_T'], [0.0, b0, 0.0], rtol=0, atol=1e-15))
    check('F3 curl of its own A_z gives its B', np.allclose(
        fr.curl_az(f3['points'], f3['cells'], f3['arrays']['A_z_Wb_m']), f3['arrays']['B_T'], rtol=1e-12, atol=1e-18))

    # F4a: I = 100 A, a = 4 mm, b = 6 mm. B(b) = mu0 I / 2 pi b = 2e-7 * 100 / 0.006 = 3.3333e-3 T;
    # B(12 mm) = 1.6667e-3 T; B(3 mm) = 0 (bore); J = 100 / (pi (36 - 16) e-6) = 1.59155e6 A/m2
    check('F4a B_theta(b) = 3.3333 mT', close(ff.b_theta_tube(0.006, 0.004, 0.006, 100.0), 2e-7 * 100 / 0.006, 1e-12))
    check('F4a B_theta(12 mm) = 1.6667 mT', close(ff.b_theta_tube(0.012, 0.004, 0.006, 100.0), 2e-7 * 100 / 0.012,
                                                  1e-12))
    check('F4a B_theta(3 mm) = 0 inside the bore', ff.b_theta_tube(0.003, 0.004, 0.006, 100.0) == 0.0)
    # mid-wall r = 5 mm: I_enc = 100 (25-16)/(36-16) = 45 A -> B = 2e-7 * 45 / 0.005 = 1.8e-3 T
    check('F4a B_theta(5 mm) = 1.8 mT (45 A enclosed)', close(ff.b_theta_tube(0.005, 0.004, 0.006, 100.0), 1.8e-3,
                                                              1e-12))
    f4a = got['F4a-axisym-azimuthal']
    check('F4a J_z = 1.59155e6 A/m2 in the wall', close(f4a['manifest']['check']['J_z_A_m2'],
                                                        100 / (math.pi * 20e-6), 1e-12) and
          np.allclose(f4a['arrays']['J_A_m2'][f4a['arrays']['region_id'] == 1, 2], 100 / (math.pi * 20e-6)))
    check('F4a B is purely azimuthal (r and z components 0)',
          not np.any(f4a['arrays']['B_T'][:, [0, 2]]) and np.any(f4a['arrays']['B_T'][:, 1]))
    check('F4a frame: (r, z) section, axis +z, zero angle +x, "revolved" label',
          f4a['manifest']['frame']['point_columns'] == ['r', 'z', '0'] and
          f4a['manifest']['frame']['axis']['direction'] == [0.0, 0.0, 1.0] and
          fr.REVOLVED_LABEL in f4a['manifest']['render_labels'])

    # F4b: p = 20 MPa, a = 10 mm, b = 20 mm: A = p a^2/(b^2-a^2) = 6.6667e6, B = A b^2 = 2666.67;
    # sigma_t(a) = p (b^2+a^2)/(b^2-a^2) = 20e6 * 5/3 = 33.333 MPa; sigma_r(a) = -20 MPa, sigma_r(b) = 0;
    # u(a) = [0.7 * 6.6667e6 * 0.01 + 1.3 * 2666.67 / 0.01] / 200e9 = 393333 / 2e11 = 1.96667e-6 m
    f4b = got['F4b-axisym-radial']
    ra, rb = np.isclose(f4b['points'][:, 0], 0.01), np.isclose(f4b['points'][:, 0], 0.02)
    check('F4b u_r(a) = 1.9667 um', np.allclose(f4b['arrays']['u_m'][ra, 0], 393333.333333 / 2e11, rtol=1e-9))
    check('F4b sigma_t(a) = 33.333 MPa', np.allclose(f4b['arrays']['sigma_t_Pa'][ra], 20e6 * 5 / 3, rtol=1e-12))
    check('F4b sigma_r(a) = -p, sigma_r(b) = 0', np.allclose(f4b['arrays']['sigma_r_Pa'][ra], -20e6, rtol=1e-12) and
          np.allclose(f4b['arrays']['sigma_r_Pa'][rb], 0.0, atol=1e-6))
    check('F4b displacement purely radial', not np.any(f4b['arrays']['u_m'][:, 1:]))
    # u_r(b) = [0.7 * 6.6667e6 * 0.02 + 1.3 * 2666.67 / 0.02] / 2e11 = (93333.3 + 173333.3) / 2e11 = 1.33333e-6 m
    check('F4b u_r(b) = 1.3333 um', np.allclose(f4b['arrays']['u_m'][rb, 0], 266666.6667 / 2e11, rtol=1e-9))
    check('analytic fixtures sit at AP4 (AP5 not-yet: no real part)', all(
        got[n]['manifest']['accountability']['level'] == 'AP4'
        for n in ('F2-thermal-gradient', 'F3-uniform-vector', 'F4a-axisym-azimuthal', 'F4b-axisym-radial')))
    check('every fixture manifest is plain JSON (round-trips)', all(
        json.loads(json.dumps(g['manifest'])) == g['manifest'] for g in got.values()))

    run_studies(tmp)


class _DB:
    def __init__(self):
        self.saved = []

    def saveInstanceInDB(self, row):
        self.saved.append(row.name)


class _Mgr:
    """A plain table manager (no getObjectTyping), as in selftest_multiphysics_resolver."""
    def __init__(self, rows):
        from types import SimpleNamespace
        self.objectTables, self.db = {}, _DB()
        for cls, items in rows.items():
            self.objectTables[cls] = {i: SimpleNamespace(**{'enabled': True, **{k: v for k, v in r.items()
                                                                               if k != '_converge'}})
                                      for i, r in enumerate(items)}


def _study(name, include_field=True):
    a = ff.F1_ARGS
    return {'name': name, 'display_name': name, 'description': '', 'physics_ref': '',
            'domain_json': json.dumps({'physics': 'magnetostatics', 'dimension': '2d-planar',
                                       'box': {'width_m': a['width'], 'height_m': a['height']},
                                       'depth_m': a['depth']}),
            'materials_json': json.dumps({'regions': a['regions']}),
            'boundary_conditions_json': '[]',
            'source_terms_json': json.dumps({'coil': {'windows': a['coils'], 'turns': a['turns'],
                                                      'current_a': a['current']}}),
            'mesh_json': json.dumps({'refine': a['refine']}),
            'solver_json': json.dumps({'flux_cut': [list(p) for p in a['flux_cut']],
                                       'include_field': include_field}),
            'last_result_json': '{}', 'last_executed_at': '', 'notes': ''}


def run_studies(tmp):
    """A (magnetostatics, 2d-planar) study runs through model_execution and leaves a FieldResultSet."""
    from materialsScience import model_execution as mx
    from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
    from materialsScience.engines.fem_engine import solve_magnetostatic_2d
    from materialsScience.physics_interface_seed import SEED_IMPLEMENTATION_CELLS, SEED_PHYSICS_INTERFACES
    os.environ['POLARI_FIELD_RESULTS_DIR'] = os.path.join(tmp, 'runs')
    mgr = _Mgr({'PhysicsInterface': SEED_PHYSICS_INTERFACES,
                'EngineModelTemplate': SEED_ENGINE_MODEL_TEMPLATES + SEED_IMPLEMENTATION_CELLS,
                'FEMModelDefinition': [_study('slot-pair'), _study('slot-pair-scalars', include_field=False)]})
    res = mx._execute_model_body(mgr, 'slot-pair')
    direct = solve_magnetostatic_2d(**ff.F1_ARGS)
    check('study run: (magnetostatics, 2d-planar) resolves to the scikit-fem cell',
          res.get('ok') and res.get('resolver', {}).get('template', '').endswith('solve_magnetostatic_2d'),
          res.get('error') or res.get('resolver'))
    check('study run: same inductance as the engine called directly (0.017119 H)',
          res.get('ok') and res['result']['inductanceH'] == direct['inductanceH'] and
          abs(direct['inductanceH'] - 0.017119281936) < 1e-9)
    fres = res.get('fieldResult') or {}
    check('study run: left a field result slot-pair-field-0, persisted', fres.get('ok') and
          fres.get('name') == 'slot-pair-field-0' and fres.get('persisted'), fres)
    rd = fr.read_field_result(fres.get('manifest', '')) if fres.get('ok') else {'ok': False}
    check('study run: its file reads back clean', rd['ok'], rd.get('error'))
    check('study run: max |curl A_z| = the engine peakBT', rd['ok'] and close(
        float(np.linalg.norm(rd['arrays']['B_T'], axis=1).max()), direct['peakBT'], 1e-9))
    check('study run: AP1 passed (physics + dimension stated), AP2 not-yet -> level AP1',
          rd['ok'] and rd['manifest']['accountability']['level'] == 'AP1' and
          rd['manifest']['model_ref'] == 'slot-pair')
    rows = mgr.objectTables.get('FieldResultSet', {})
    check('study run: FieldResultSet row points at the file and its hash',
          rows.get('slot-pair-field-0', {}).get('sha256') == fres.get('sha256') and
          'slot-pair-field-0' in mgr.db.saved)
    res2 = mx._execute_model_body(mgr, 'slot-pair')
    check('study run again: step 1, a new file (field-0 is not overwritten)',
          (res2.get('fieldResult') or {}).get('name') == 'slot-pair-field-1' and
          fr.read_field_result(fres['manifest'])['ok'])
    res3 = mx._execute_model_body(mgr, 'slot-pair-scalars')
    check('a study that asks for no field gets its scalars and no field result',
          res3.get('ok') and 'fieldResult' not in res3 and 'field' not in res3['result'], res3.get('error'))
    check('persist_from_run: an engine without an exporter returns None',
          fr.persist_from_run(mgr, 'x', 'fem.conduction', {'field': {'x': 1}}) is None)
    bad = fr.persist_from_run(mgr, 'x', 'fem.magnetostatic-2d', {'field': {'aZ': [0.0], 'points': [[0, 0]],
                                                                          'triangles': [[0, 0, 0]]}})
    check('persist_from_run: a malformed field is refused, not raised', bad and not bad['ok'], bad)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
