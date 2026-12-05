"""mpe-3 selftest: the axisymmetric elasticity cell (fem_axisym_elasticity) against the Lame thick cylinder, and a
(linear-elasticity, 2d-axisymmetric) study run end to end.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_axisym_elasticity

Reference (Timoshenko & Goodier s. 28; analytic_references.thick_cylinder): a tube a <= r <= b under bore pressure p,
outside free, has sigma_r = A - B/r^2, sigma_t = A + B/r^2 with A = p a^2 / (b^2 - a^2), B = A b^2, whatever the ends.
The ends set sigma_z and so the displacements (Hooke's law, u_r = r eps_t = r (sigma_t - nu sigma_r - nu sigma_z) / E):
    open          sigma_z = 0              u_r = [(1 - nu) A r + (1 + nu) B / r] / E,     eps_z = -2 nu A / E
    closed        sigma_z = A (cap thrust) u_r = [(1 - 2 nu) A r + (1 + nu) B / r] / E,   eps_z = (1 - 2 nu) A / E
    plane-strain  eps_z = 0, sigma_z = 2 nu A   u_r = (1 + nu) / E [(1 - 2 nu) A r + B / r]
Test case: p = 20 MPa, a = 10 mm, b = 20 mm, length 40 mm, E = 200 GPa, nu = 0.3:
    A = 20e6 * 1e-4 / 3e-4 = 6.6667 MPa,  B = A * 4e-4 = 2666.67 N
"""
import json
import math
import os
import shutil
import tempfile

import numpy as np

from materialsScience.engines import analytic_references as ar
from materialsScience.engines.fem_axisym_elasticity import solve_axisym_elasticity as solve

PASSED = FAILED = 0
P, A_IN, B_OUT, LEN, E, NU = 20e6, 0.01, 0.02, 0.04, 200e9, 0.3
A = P * A_IN ** 2 / (B_OUT ** 2 - A_IN ** 2)
B = A * B_OUT ** 2


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def rel(x, y):
    return abs(x / y - 1)


def main():
    check('A = 6.6667 MPa, B = 2666.67 N (hand)', rel(A, 6.6666667e6) < 1e-7 and rel(B, 2666.6667) < 1e-7)

    # --- open ends: u(a) = (0.7 * 66666.7 + 1.3 * 266666.7) / 2e11 = 393333.3 / 2e11 = 1.96667 um;
    #     u(b) = (0.7 * 133333.3 + 1.3 * 133333.3) / 2e11 = 266666.7 / 2e11 = 1.33333 um;
    #     u_z(L) = -2 nu A L / E = -0.6 * 6.6667e6 * 0.04 / 2e11 = -0.8 um
    o = solve(A_IN, B_OUT, LEN, E, NU, p_inner=P, ends='open', refine=4)
    check('open: solves, no warnings', o['ok'] and o['warnings'] == [], o.get('error') or o.get('warnings'))
    check('open: u_r(a) = 1.96667 um within 0.05 %', rel(o['uRInnerM'], 393333.33 / 2e11) < 5e-4, o['uRInnerM'])
    check('open: u_r(b) = 1.33333 um within 0.05 %', rel(o['uROuterM'], 266666.67 / 2e11) < 5e-4, o['uROuterM'])
    check('open: u_z(L) = -0.8 um within 0.1 %', rel(o['uZEndM'], -0.8e-6) < 1e-3, o['uZEndM'])
    rc = o['sigmaInnerCellCentre'][0]
    check('open: hoop stress in the bore cell = A + B / r_c^2 within 0.5 %', rel(o['sigmaTInnerPa'], A + B / rc ** 2)
          < 5e-3, (o['sigmaTInnerPa'], A + B / rc ** 2))
    check('open: the bore hoop stress is the analytic cell value (33.33 MPa at r = a)',
          rel(ar.thick_cylinder({'p_inner_pa': P, 'a_m': A_IN, 'b_m': B_OUT, 'r_m': A_IN})['sigma_t_Pa'], P * 5 / 3)
          < 1e-12)
    # von Mises at the bore: sigma = (-20, 33.33, 0) MPa -> sqrt(0.5 (53.33^2 + 33.33^2 + 20^2)) = 46.67 MPa AT r = a.
    # The reported peak is a CELL MEAN, and the 1/r^2 field falls fast: at the bore cell's centroid (r ~ a + h/3 =
    # 10.42 mm at refine 4) the hand value is sigma_t = 31.24, sigma_r = -17.9 MPa -> 43.1 MPa. Compare there.
    vm_a = math.sqrt(0.5 * ((-P - P * 5 / 3) ** 2 + (P * 5 / 3) ** 2 + P ** 2))
    st, sr = A + B / rc ** 2, A - B / rc ** 2
    vm_rc = math.sqrt(0.5 * ((sr - st) ** 2 + st ** 2 + sr ** 2))
    check('open: bore von Mises 46.67 MPa (hand) at r = a', rel(vm_a, 46.6667e6) < 1e-5)
    check('open: peak cell von Mises = the analytic value at the bore cell centroid within 1 %',
          rel(o['sigmaVmMaxPa'], vm_rc) < 0.01 and o['sigmaVmMaxPa'] < vm_a, (o['sigmaVmMaxPa'], vm_rc))

    # --- closed ends: u(a) = (0.4 * 66666.7 + 346666.7) / 2e11 = 1.86667 um; u_z(L) = 0.4 * 6.6667e6 * 0.04 / 2e11
    #     = +0.53333 um; cap stress sigma_z = A
    c = solve(A_IN, B_OUT, LEN, E, NU, p_inner=P, ends='closed', refine=4)
    check('closed: u_r(a) = 1.86667 um within 0.05 %', rel(c['uRInnerM'], 373333.33 / 2e11) < 5e-4, c['uRInnerM'])
    check('closed: u_z(L) = +0.53333 um within 0.1 %', rel(c['uZEndM'], 0.4 * A * LEN / E) < 1e-3, c['uZEndM'])
    check('closed: end-cap axial stress = A = 6.6667 MPa', rel(c['sigmaZEndPa'], A) < 1e-12)

    # --- plane strain: u(a) = 1.3 / 2e11 * (0.4 * 66666.7 + 266666.7) = 6.5e-12 * 293333.3 = 1.90667 um; u_z = 0
    s = solve(A_IN, B_OUT, LEN, E, NU, p_inner=P, ends='plane-strain', refine=4)
    check('plane strain: u_r(a) = 1.90667 um within 0.05 %', rel(s['uRInnerM'], 6.5e-12 * 293333.33) < 5e-4,
          s['uRInnerM'])
    check('plane strain: u_z(L) = 0 (held)', abs(s['uZEndM']) < 1e-15, s['uZEndM'])
    check('the ends change u_z but not the hoop stress (Lame holds for all three)',
          rel(o['sigmaTInnerPa'], c['sigmaTInnerPa']) < 1e-6 and rel(o['sigmaTInnerPa'], s['sigmaTInnerPa']) < 1e-6)

    # --- solid cylinder squeezed from outside, open ends: sigma_r = sigma_t = -p everywhere, sigma_z = 0, so
    #     u_r = r (sigma_t - nu sigma_r) / E = -p (1 - nu) r / E; at r = 20 mm, p = 10 MPa: -10e6 * 0.7 * 0.02 / 2e11
    #     = -0.7 um
    solid = solve(0.0, B_OUT, LEN, E, NU, p_outer=10e6, ends='open', refine=4)
    check('solid cylinder, outside pressure: u_r(b) = -0.7 um within 0.05 %', solid['ok'] and
          rel(solid['uROuterM'], -0.7e-6) < 5e-4, solid.get('uROuterM') or solid.get('error'))

    # --- linearity, refinement
    o2 = solve(A_IN, B_OUT, LEN, E, NU, p_inner=2 * P, ends='open', refine=4)
    check('double pressure doubles u (linear)', rel(o2['uRInnerM'], 2 * o['uRInnerM']) < 1e-10)
    coarse = solve(A_IN, B_OUT, LEN, E, NU, p_inner=P, ends='open', refine=1)
    check('even refine 1 (P2) gets u_r(a) within 0.5 %', rel(coarse['uRInnerM'], 393333.33 / 2e11) < 5e-3,
          coarse['uRInnerM'])

    # --- refusals and warnings
    check('refuses r_in >= r_out', not solve(0.02, 0.02, LEN, E, NU, p_inner=P)['ok'])
    check('refuses nu = 0.5', not solve(A_IN, B_OUT, LEN, E, 0.5, p_inner=P)['ok'])
    check('refuses bore pressure on a solid cylinder', not solve(0.0, B_OUT, LEN, E, NU, p_inner=P)['ok'])
    check('refuses no load', not solve(A_IN, B_OUT, LEN, E, NU)['ok'])
    check('refuses unknown ends', not solve(A_IN, B_OUT, LEN, E, NU, p_inner=P, ends='glued')['ok'])
    big = solve(A_IN, B_OUT, LEN, 1e9, NU, p_inner=P, ends='open', refine=2)
    check('a strain past 1 % is warned about (E = 1 GPa)', any('small-strain' in w for w in big['warnings']))

    tmp = tempfile.mkdtemp(prefix='axisym-elast-selftest-')
    try:
        run_study(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


def run_study(tmp):
    from materialsScience import field_results as fr
    from materialsScience import model_execution as mx
    from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
    from materialsScience.physics_interface_seed import SEED_IMPLEMENTATION_CELLS, SEED_PHYSICS_INTERFACES
    from materialsScience.selftest_field_results import _Mgr
    os.environ['POLARI_FIELD_RESULTS_DIR'] = tmp
    axis = {'point': [0.0, 0.0, 0.0], 'direction': [0.0, 0.0, 1.0]}
    row = {'name': 'tube', 'display_name': 'tube', 'description': '', 'physics_ref': '',
           'domain_json': json.dumps({'physics': 'linear-elasticity', 'dimension': '2d-axisymmetric',
                                      'reduction': {'axis': axis},
                                      'tube': {'r_inner_m': A_IN, 'r_outer_m': B_OUT, 'length_m': LEN,
                                               'ends': 'closed'}}),
           'materials_json': json.dumps({'wall': {'E_Pa': E, 'nu': NU}}), 'boundary_conditions_json': '[]',
           'source_terms_json': json.dumps({'pressure': {'bore_Pa': P}}),
           'mesh_json': json.dumps({'refine': 3}), 'solver_json': json.dumps({}),
           'last_result_json': '{}', 'last_executed_at': '', 'notes': ''}
    mgr = _Mgr({'PhysicsInterface': SEED_PHYSICS_INTERFACES,
                'EngineModelTemplate': SEED_ENGINE_MODEL_TEMPLATES + SEED_IMPLEMENTATION_CELLS,
                'FEMModelDefinition': [row]})
    res = mx._execute_model_body(mgr, 'tube')
    check('study: (linear-elasticity, 2d-axisymmetric) resolves to the axisym cell and runs',
          res.get('ok') and res.get('engine') == 'fem.axisym-elasticity', res.get('error') or res.get('resolver'))
    if not res.get('ok'):
        return
    check('study: closed ends from domain.tube.ends, u_r(a) = 1.86667 um within 0.1 %',
          rel(res['result']['uRInnerM'], 373333.33 / 2e11) < 1e-3, res['result']['uRInnerM'])
    fres = res.get('fieldResult') or {}
    rd = fr.read_field_result(fres.get('manifest', '')) if fres.get('ok') else {'ok': False, 'error': fres}
    check('study: its field result reads back clean', rd['ok'], rd.get('error'))
    if not rd['ok']:
        return
    m = rd['manifest']
    check('field: u is a cylindrical point vector with u_theta = 0',
          m['fields'][0]['name'] == 'u_m' and m['fields'][0]['basis'] == 'cylindrical' and
          not np.any(rd['arrays']['u_m'][:, 1]))
    check('field: five cell stress scalars, von Mises non-negative',
          all(k in rd['arrays'] for k in ('sigma_rr_Pa', 'sigma_tt_Pa', 'sigma_zz_Pa', 'sigma_rz_Pa', 'sigma_vm_Pa'))
          and np.all(rd['arrays']['sigma_vm_Pa'] >= 0))
    check('field: closed-end axial stress is A = 6.667 MPa throughout (cell means within 0.5 %)',
          np.allclose(rd['arrays']['sigma_zz_Pa'], A, rtol=5e-3), (rd['arrays']['sigma_zz_Pa'].min(),
                                                                    rd['arrays']['sigma_zz_Pa'].max()))
    check('field: revolved label, the ends recorded', fr.REVOLVED_LABEL in m['render_labels'] and
          'ends: closed' in m['labels'])


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
