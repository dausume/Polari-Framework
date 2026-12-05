"""mpe-3 selftest: the axisymmetric magnetostatic cell (fem_axisym_magnetostatic) against closed forms, and a
(magnetostatics, 2d-axisymmetric) study run end to end.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_axisym_magnetostatic

References (each derived or cited in the comment beside the check):
  - centre field of a finite solenoid treated as a current sheet, B_c = mu0 N I / sqrt(l^2 + 4 R^2)
    (Biot-Savart summed over the sheet; analytic_references.long_solenoid_b);
  - centre field of one loop, B = mu0 I / (2 R) (analytic_references.loop_axis_b);
  - inductance of a finite current sheet, Lorenz's formula L = mu0 pi R^2 N^2 / l * K(2R/l), K Nagaoka's coefficient
    from complete elliptic integrals (checked against Nagaoka's table: K(0.4) = 0.850, K(1) = 0.688, K(2) = 0.526).
    A winding of radial thickness t is not a sheet: across it the field falls linearly to zero, and the stored energy
    integral (long-solenoid limit) gives the energy-equivalent sheet radius R_eq^2 = R^2 + 2 R t / 3. Measured while
    building this cell: with the MEAN radius instead, L/L_Lorenz = 0.958 / 0.984 / 0.995 for t/R = 0.1 / 0.025 / 0.005,
    i.e. the offset is the winding thickness, not the solver.
"""
import json
import math
import os
import shutil
import tempfile

import numpy as np
from scipy.special import ellipe, ellipk

from materialsScience.engines import analytic_references as ar
from materialsScience.engines.fem_axisym_magnetostatic import solve_axisym_magnetostatic as solve

PASSED = FAILED = 0
MU0 = 4e-7 * math.pi


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def nagaoka(radius, length):
    """K = 4 / (3 pi k') [ (k'^2 / k^2)(K(k) - E(k)) + E(k) - k ], k^2 = 4R^2 / (4R^2 + l^2) (scipy takes m = k^2)."""
    k2 = 4 * radius ** 2 / (4 * radius ** 2 + length ** 2)
    k, kp = math.sqrt(k2), math.sqrt(1 - k2)
    return 4 / (3 * math.pi * kp) * ((kp * kp / k2) * (ellipk(k2) - ellipe(k2)) + ellipe(k2) - k)


def axis_at(res, z):
    return min(res['axisBz'], key=lambda p: abs(p[0] - z))[1]


def main():
    # Nagaoka's coefficient against his table (2R/l -> K)
    check('Nagaoka K(2R/l = 0.4) = 0.850', abs(nagaoka(0.2, 1.0) - 0.850) < 5e-4)
    check('Nagaoka K(2R/l = 1) = 0.688', abs(nagaoka(0.5, 1.0) - 0.688) < 5e-4)
    check('Nagaoka K(2R/l = 2) = 0.526', abs(nagaoka(1.0, 1.0) - 0.526) < 5e-4)

    # --- 1. finite solenoid: R = 20 mm, l = 100 mm, 500 turns, 1 A, centred in the box
    R, L, N, I = 0.02, 0.1, 500, 1.0
    t = 0.0005
    box = (0.2, 0.6)
    zc = box[1] / 2
    coil = [{'r0': R, 'z0': zc - L / 2, 'r1': R + t, 'z1': zc + L / 2}]
    res = solve(*box, coils=coil, turns=N, current=I, refine=48)
    check('solenoid solves', res['ok'], res.get('error'))
    rm = R + t / 2
    bc = ar.long_solenoid_b({'turns': N, 'current_a': I, 'length_m': L, 'radius_m': rm})['B_centre_finite_T']
    # mu0 * 500 / sqrt(0.01 + 4 * 0.02025^2) = 6.2832e-4 / 0.10789 = 5.8237e-3 T
    check('centre B_z = finite-sheet value 5.824 mT within 1 %', abs(axis_at(res, zc) / bc - 1) < 0.01,
          (axis_at(res, zc), bc))
    check('the reference is the analytic cell (5.824 mT)', abs(bc - 5.8237e-3) < 1e-6, bc)
    # outside the coil ends the axis field falls: at z = zc + l (one length out) it is well under half the centre
    check('axis field falls beyond the coil end', axis_at(res, zc + L) < 0.5 * axis_at(res, zc))
    check('no warnings for a roomy, linear case', res['warnings'] == [], res['warnings'])

    # --- 2. inductance vs Lorenz, thin winding (t = 0.1 mm), large box, fine mesh
    t2 = 0.0001
    box2 = (0.4, 1.0)
    zc2 = box2[1] / 2
    coil2 = [{'r0': R, 'z0': zc2 - L / 2, 'r1': R + t2, 'z1': zc2 + L / 2}]
    res2 = solve(*box2, coils=coil2, turns=N, current=I, refine=80)
    r_eq = math.sqrt(R * R + 2 * R * t2 / 3)
    l_ref = MU0 * math.pi * r_eq ** 2 * N ** 2 / L * nagaoka(r_eq, L)
    # K(2 * 0.0200 / 0.1 = 0.4) ~ 0.850 -> L ~ 3.948e-6 * 4.0e-4 * 2.5e5 / 0.1 * 0.850 = 3.36e-3 H
    check('L = Lorenz (Nagaoka) within 1 % (thin winding, R_eq)', abs(res2['inductanceH'] / l_ref - 1) < 0.01,
          (res2['inductanceH'], l_ref))
    check('L near 3.36 mH', abs(l_ref - 3.36e-3) < 0.02e-3, l_ref)
    check('energy = L I^2 / 2', abs(res2['energyJ'] - 0.5 * res2['inductanceH'] * I * I) < 1e-15)

    # --- 3. mesh convergence: the FEM energy approaches from below, so L rises with refinement and settles
    ls = [solve(*box, coils=coil, turns=N, current=I, refine=r)['inductanceH'] for r in (8, 16, 32)]
    check('L rises with refinement (energy from below)', ls[0] < ls[1] < ls[2], ls)
    check('L settles: the last step changes it by < 1.5 %', (ls[2] - ls[1]) / ls[2] < 0.015, ls)

    # --- 4. linearity and polarity
    r_a = solve(*box, coils=coil, turns=N, current=2.0, refine=16)
    r_b = solve(*box, coils=coil, turns=N, current=1.0, refine=16)
    r_c = solve(*box, coils=[dict(coil[0], sign=-1)], turns=N, current=1.0, refine=16)
    check('L does not depend on the current (linear)', abs(r_a['inductanceH'] / r_b['inductanceH'] - 1) < 1e-12)
    check('B doubles with the current', abs(axis_at(r_a, zc) / axis_at(r_b, zc) - 2) < 1e-9)
    check('reversing the winding reverses B, L unchanged', abs(axis_at(r_c, zc) + axis_at(r_b, zc)) < 1e-12
          and abs(r_c['inductanceH'] - r_b['inductanceH']) < 1e-15)

    # --- 5. one loop: 1 mm x 1 mm section at R = 20 mm, 1 A-turn: B(centre) = mu0 I / 2R = 3.1416e-5 T
    loop = [{'r0': 0.0195, 'z0': 0.1995, 'r1': 0.0205, 'z1': 0.2005}]
    rl = solve(0.2, 0.4, coils=loop, turns=1, current=1.0, refine=48)
    b_loop = ar.loop_axis_b({'current_a': 1.0, 'radius_m': 0.02, 'z_m': 0.0})['B_T']
    check('loop centre B = mu0 I / 2R = 31.42 uT within 2 %', abs(axis_at(rl, 0.2) / b_loop - 1) < 0.02,
          (axis_at(rl, 0.2), b_loop))

    # --- 6. an iron core raises L (mu_r 1000 filling the bore over the coil length)
    core = [{'r0': 0.0, 'z0': zc - L / 2, 'r1': R * 0.9, 'z1': zc + L / 2, 'mu_r': 1000}]
    r_core = solve(*box, coils=coil, regions=core, turns=N, current=I, refine=16)
    check('an iron core in the bore raises L (open-ended core: by more than 2x, less than mu_r)',
          2 * r_b['inductanceH'] < r_core['inductanceH'] < 1000 * r_b['inductanceH'],
          (r_core['inductanceH'], r_b['inductanceH']))

    # --- 7. refusals
    check('refuses zero current', not solve(*box, coils=coil, turns=N, current=0)['ok'])
    check('refuses no coil', not solve(*box, coils=[], turns=N, current=1)['ok'])
    check('refuses a coil outside the box', not solve(0.01, 0.6, coils=coil, turns=N, current=1)['ok'])
    check('refuses a coil with r1 <= r0', not solve(*box, coils=[{'r0': 0.02, 'z0': 0.1, 'r1': 0.02, 'z1': 0.2}],
                                                    turns=N, current=1)['ok'])
    check('refuses a coil missing a corner', not solve(*box, coils=[{'r0': 0.02, 'z0': 0.1}], turns=N, current=1)['ok'])
    check('a tight box is warned about', any('box' in w for w in solve(0.03, 0.14, coils=[
        {'r0': R, 'z0': 0.02, 'r1': R + t, 'z1': 0.12}], turns=N, current=1, refine=8)['warnings']))

    # --- 8. the study, end to end
    tmp = tempfile.mkdtemp(prefix='axisym-selftest-')
    try:
        run_study(tmp, coil, box)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


def run_study(tmp, coil, box):
    from materialsScience import field_results as fr
    from materialsScience import model_execution as mx
    from materialsScience import multiphysics_resolver as R
    from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
    from materialsScience.physics_interface_seed import SEED_IMPLEMENTATION_CELLS, SEED_PHYSICS_INTERFACES
    from materialsScience.selftest_field_results import _Mgr
    from materialsScience.scale_execution import ENGINE_REGISTRY
    os.environ['POLARI_FIELD_RESULTS_DIR'] = tmp
    axis = {'point': [0.1, 0.2, 0.0], 'direction': [0.0, 0.0, 1.0]}
    row = {'name': 'sol-axi', 'display_name': 'sol-axi', 'description': '', 'physics_ref': '',
           'domain_json': json.dumps({'physics': 'magnetostatics', 'dimension': '2d-axisymmetric',
                                      'reduction': {'axis': axis},
                                      'box': {'r_max_m': box[0], 'z_max_m': box[1]}}),
           'materials_json': json.dumps({}), 'boundary_conditions_json': '[]',
           'source_terms_json': json.dumps({'coil': {'sections': coil, 'turns': 500, 'current_a': 1.0}}),
           'mesh_json': json.dumps({'refine': 16}), 'solver_json': json.dumps({}),
           'last_result_json': '{}', 'last_executed_at': '', 'notes': ''}
    mgr = _Mgr({'PhysicsInterface': SEED_PHYSICS_INTERFACES,
                'EngineModelTemplate': SEED_ENGINE_MODEL_TEMPLATES + SEED_IMPLEMENTATION_CELLS,
                'FEMModelDefinition': [row]})
    p = R.resolve(mgr, 'magnetostatics', '2d-axisymmetric', registry=ENGINE_REGISTRY,
                  capability_fn=lambda req: (True, {'available': True}))
    check('resolver: magnetostatics x 2d-axisymmetric is runnable now (was planned in mpe-3)',
          p['ok'] and p['engine_key'] == 'fem.axisym-magnetostatic' and p['tier'] == 'T1', p)
    res = mx._execute_model_body(mgr, 'sol-axi')
    direct = solve(*box, coils=coil, turns=500, current=1.0, refine=16, include_field=True)
    check('study runs through the resolved axisymmetric cell, same L as the engine directly',
          res.get('ok') and res['result']['inductanceH'] == direct['inductanceH'], res.get('error'))
    fres = res.get('fieldResult') or {}
    rd = fr.read_field_result(fres.get('manifest', '')) if fres.get('ok') else {'ok': False, 'error': fres}
    check('its field result reads back clean', rd['ok'], rd.get('error'))
    if not rd['ok']:
        return
    m = rd['manifest']
    check('axisymmetric manifest: (r, z) section, the study axis, the revolved label',
          m['dimension'] == '2d-axisymmetric' and m['frame']['point_columns'] == ['r', 'z', '0'] and
          m['frame']['axis']['origin'] == axis['point'] and m['frame']['axis']['direction'] == axis['direction'] and
          fr.REVOLVED_LABEL in m['render_labels'])
    check('B is cylindrical (r, theta, z) with B_theta = 0 everywhere',
          m['fields'][1]['basis'] == 'cylindrical' and not np.any(rd['arrays']['B_T'][:, 1]))
    check('field-result B equals the engine cells (unchanged values)',
          np.array_equal(rd['arrays']['B_T'][:, [0, 2]], np.asarray(direct['field']['B_rz_cell'])))
    check('A_phi = 0 on the axis nodes', np.allclose(rd['arrays']['A_phi_Wb_m'][rd['points'][:, 0] == 0], 0.0))
    check('level AP1 from a single run (AP2 is the cell reference, not this run)',
          m['accountability']['level'] == 'AP1')


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
