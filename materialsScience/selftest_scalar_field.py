"""mpe-3 selftest: the scalar-field cells (fem_scalar_field) — axisymmetric heat conduction, axisymmetric and planar
electric current — against closed forms, and studies run end to end.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_scalar_field

Every expected number is computed by hand beside its check (MULTIPHYSICS_ENGINE_PLAN.md §7.1).
"""
import json
import math
import os
import shutil
import tempfile

import numpy as np

from materialsScience.engines import fem_scalar_field as sf

PASSED = FAILED = 0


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
    # --- heat 1: cylinder wall a = 10 mm, b = 20 mm, L = 50 mm, k = 50, bore 400 K, outside 300 K, ends insulated.
    #     1-D radial: T = T1 - (T1 - T2) ln(r/a) / ln(b/a); Q = 2 pi k L (T1 - T2) / ln(b/a)
    #     = 2 pi * 50 * 0.05 * 100 / 0.693147 = 2266.18 W
    h1 = sf.solve_axisym_heat(0.01, 0.02, 0.05, 50, {'inner': {'temperature_K': 400}, 'outer': {'temperature_K': 300}},
                              include_field=True)
    q_ref = 2 * math.pi * 50 * 0.05 * 100 / math.log(2)
    out = {e['edge']: e['out_W'] for e in h1['edges']}
    check('wall: 2266.18 W leaves through the outside within 1e-6', rel(out['outer'], q_ref) < 1e-6, out)
    check('wall: the same enters at the bore (balance)', abs(out['inner'] + out['outer']) < 1e-6 * q_ref)
    pts = np.asarray(h1['field']['points'])
    tv = np.asarray(h1['field']['T_K'])
    at = np.isclose(pts[:, 0], 0.015)
    # T(15 mm) = 400 - 100 ln(1.5) / ln(2) = 400 - 58.496 = 341.504 K
    # P2 cannot represent ln r exactly: the discretisation error at refine 4 is ~1e-4 K on a 100 K drop
    check('wall: T(15 mm) = 341.504 K (log profile) within 1e-3 K', at.any() and
          np.max(np.abs(tv[at] - (400 - 100 * math.log(1.5) / math.log(2)))) < 1e-3, tv[at][:2])
    check('wall: axial variation under 1e-3 K (ends insulated: 1-D radial up to discretisation)',
          np.ptp(tv[at]) < 1e-3, np.ptp(tv[at]))

    # --- heat 2: solid rod R = 10 mm, L = 50 mm, k = 20, q = 1e7 W/m3, surface 300 K: centre = Ts + q R^2 / 4k
    #     = 300 + 1e7 * 1e-4 / 80 = 312.5 K; total heat q pi R^2 L = 1e7 * pi * 1e-4 * 0.05 = 157.08 W
    src = [{'r0': 0, 'z0': 0, 'r1': 0.01, 'z1': 0.05, 'q_W_m3': 1e7}]
    h2 = sf.solve_axisym_heat(0.0, 0.01, 0.05, 20, {'outer': {'temperature_K': 300}}, sources=src)
    check('rod: centre 312.5 K', abs(h2['TMaxK'] - 312.5) < 1e-6, h2['TMaxK'])
    check('rod: source 157.08 W', rel(h2['sourceW'], 1e7 * math.pi * 1e-4 * 0.05) < 1e-9, h2['sourceW'])
    check('rod: all of it leaves through the surface (balance < 1e-9)', h2['balanceError'] < 1e-9, h2['balanceError'])

    # --- heat 3: same rod cooled by a film h = 100 W/m2K to 300 K: the surface carries q R / 2 per unit area, so
    #     Ts = T_inf + q R / (2 h) = 300 + 1e7 * 0.01 / 200 = 800 K, centre 812.5 K
    h3 = sf.solve_axisym_heat(0.0, 0.01, 0.05, 20, {'outer': {'h_W_m2K': 100, 'T_inf_K': 300}}, sources=src)
    check('film: surface 800 K, centre 812.5 K', abs(h3['TMinK'] - 800) < 1e-5 and abs(h3['TMaxK'] - 812.5) < 1e-5,
          (h3['TMinK'], h3['TMaxK']))
    check('film: convection carries the source out (balance < 1e-9)', h3['balanceError'] < 1e-9)

    # --- heat 4: a given flux on the bore, outside held: Q_in = flux x 2 pi a L = 1e4 * 2 pi * 0.01 * 0.05 = 31.416 W
    h4 = sf.solve_axisym_heat(0.01, 0.02, 0.05, 50, {'inner': {'flux_W_m2': 1e4}, 'outer': {'temperature_K': 300}})
    check('flux edge: 31.416 W in, the same out', rel(h4['fluxInW'], 2 * math.pi * 0.01 * 0.05 * 1e4) < 1e-9 and
          h4['balanceError'] < 1e-9, (h4['fluxInW'], h4['balanceError']))
    # bore rise = Q ln(b/a) / (2 pi k L) = 31.416 * 0.693147 / (2 pi * 50 * 0.05) = 1.3863 K
    check('flux edge: bore 301.386 K', abs(h4['TMaxK'] - (300 + 31.4159265 * math.log(2) / (2 * math.pi * 2.5))) < 1e-5,
          h4['TMaxK'])

    # --- current 1: radial through a tube wall, sigma = 1e6 S/m: R = ln(b/a) / (2 pi sigma L)
    #     = 0.693147 / (2 pi * 1e6 * 0.05) = 2.2064e-6 ohm; Joule power = V I
    c1 = sf.solve_axisym_current(0.01, 0.02, 0.05, 1e6, {'inner': {'potential_V': 1e-3}, 'outer': {'potential_V': 0}},
                                 include_field=True)
    check('tube wall: R = 2.2064 micro-ohm within 1e-6', rel(c1['resistanceOhm'], math.log(2) / (2 * math.pi * 5e4))
          < 1e-6, c1['resistanceOhm'])
    check('tube wall: Joule power = V I', rel(c1['jouleW'], 1e-3 * c1['currentA']) < 1e-9)
    check('tube wall: current in = current out', abs(sum(e['out_A'] for e in c1['electrodes'])) < 1e-9 * c1['currentA'])
    # --- current 2: axial along a rod R = 5 mm, L = 100 mm: R = L / (sigma pi R^2) = 0.1 / (1e6 * 7.854e-5)
    #     = 1.27324e-3 ohm
    c2 = sf.solve_axisym_current(0.0, 0.005, 0.1, 1e6, {'bottom': {'potential_V': 1e-3}, 'top': {'potential_V': 0}})
    check('rod: R = 1.27324 milli-ohm within 1e-9', rel(c2['resistanceOhm'], 0.1 / (1e6 * math.pi * 2.5e-5)) < 1e-9)
    # --- current 3: the same rod contacted on only the inner half of its top face: the current crowds, R rises
    c3 = sf.solve_axisym_current(0.0, 0.005, 0.1, 1e6, {'bottom': {'potential_V': 1e-3},
                                                         'top': {'potential_V': 0, 'span': [0.0, 0.0025]}}, refine=8)
    check('rod, half-face contact: spreading raises R above L / sigma A', c3['resistanceOhm'] > c2['resistanceOhm'],
          (c3['resistanceOhm'], c2['resistanceOhm']))
    # --- current 4: planar bar 10 mm x 100 mm x 2 mm deep: R = L / (sigma w t) = 0.1 / (1e6 * 0.01 * 0.002) = 5 mohm
    c4 = sf.solve_planar_current(0.01, 0.1, 0.002, 1e6, {'bottom': {'potential_V': 1}, 'top': {'potential_V': 0}},
                                 include_field=True)
    check('planar bar: R = 5 milli-ohm within 1e-9', rel(c4['resistanceOhm'], 5e-3) < 1e-9, c4['resistanceOhm'])
    j = np.asarray(c4['field']['J_A_m2_cell'])
    # J = I / (w t) = (1 / 5e-3) / 2e-5 = 1e7 A/m2 along +y everywhere
    check('planar bar: J = 1e7 A/m2 along +y in every cell', np.allclose(j[:, 1], 1e7, rtol=1e-9) and
          np.allclose(j[:, 0], 0, atol=1e-3))
    jh = np.asarray(c4['field']['joule_W_m3_cell'])
    check('planar bar: Joule heat J^2 / sigma = 1e8 W/m3 per cell', np.allclose(jh, 1e8, rtol=1e-8))
    # --- a conductivity region: two halves in series, sigma 1e6 and 2e6 -> R = 2.5 + 1.25 = 3.75 mohm
    c5 = sf.solve_planar_current(0.01, 0.1, 0.002, 1e6, {'bottom': {'potential_V': 1}, 'top': {'potential_V': 0}},
                                 regions=[{'x0': 0, 'y0': 0.05, 'x1': 0.01, 'y1': 0.1, 'sigma': 2e6}])
    check('series halves: R = 3.75 milli-ohm', rel(c5['resistanceOhm'], 3.75e-3) < 1e-9, c5['resistanceOhm'])

    # --- 1-D layered conduction
    # composite slab, 1 m2: brick 0.1 m k 0.7 + insulation 0.05 m k 0.04: R = 0.142857 + 1.25 = 1.392857 K/W;
    # interface T = 293 - 20 * 0.142857 / 1.392857 = 290.9487 K
    w = sf.solve_1d_heat([{'thickness_m': 0.1, 'k_W_mK': 0.7}, {'thickness_m': 0.05, 'k_W_mK': 0.04}],
                         {'temperature_K': 293}, {'temperature_K': 273})
    check('1-D slab: R = 1.392857 K/W', rel(w['resistanceK_W'], 0.1 / 0.7 + 0.05 / 0.04) < 1e-9, w['resistanceK_W'])
    check('1-D slab: interface 290.9487 K', abs(w['interfaceT_K'][1] - (293 - 20 * (0.1 / 0.7) / (0.1 / 0.7 + 1.25)))
          < 1e-6, w['interfaceT_K'])
    # insulated pipe per metre: ln(12/10) / (2 pi 50) + ln(32/12) / (2 pi 0.04) = 0.000580 + 3.902596 = 3.903176 K/W
    w = sf.solve_1d_heat([{'thickness_m': 0.002, 'k_W_mK': 50}, {'thickness_m': 0.02, 'k_W_mK': 0.04}],
                         {'temperature_K': 400}, {'temperature_K': 300}, shape='cylinder', r_start=0.01)
    check('1-D cylinder: R = 3.90318 K/W within 1e-5', rel(w['resistanceK_W'], math.log(1.2) / (2 * math.pi * 50) +
                                                          math.log(0.032 / 0.012) / (2 * math.pi * 0.04)) < 1e-5)
    # spherical shell a = 5 cm, b = 10 cm, k = 1: (1/a - 1/b) / 4 pi k = 10 / 4 pi = 0.795775 K/W
    w = sf.solve_1d_heat([{'thickness_m': 0.05, 'k_W_mK': 1}], {'temperature_K': 400}, {'temperature_K': 300},
                         shape='sphere', r_start=0.05)
    check('1-D sphere: R = 0.795775 K/W within 1e-5', rel(w['resistanceK_W'], 10 / (4 * math.pi)) < 1e-5)
    # heated solid sphere R = 1 cm, k = 1, q = 1e5, film h = 10 to 300 K: surface = 300 + q R / 3h = 333.333 K,
    # centre = surface + q R^2 / 6k = 335 K
    w = sf.solve_1d_heat([{'thickness_m': 0.01, 'k_W_mK': 1, 'q_W_m3': 1e5}], {}, {'h_W_m2K': 10, 'T_inf_K': 300},
                         shape='sphere')
    check('1-D heated sphere: centre 335 K, surface 333.333 K, balanced', abs(w['T_K'][0] - 335) < 1e-6 and
          abs(w['T_K'][-1] - (300 + 1e3 / 30)) < 1e-6 and w['balanceError'] < 1e-9, (w['T_K'][0], w['T_K'][-1]))
    check('1-D refuses a condition at the centre of a solid sphere', not sf.solve_1d_heat(
        [{'thickness_m': 0.01, 'k_W_mK': 1}], {'temperature_K': 1}, {'temperature_K': 2}, shape='sphere')['ok'])

    # --- refusals
    check('refuses an axis edge condition on a solid section', not sf.solve_axisym_heat(
        0.0, 0.01, 0.05, 20, {'inner': {'temperature_K': 1}, 'outer': {'temperature_K': 0}})['ok'])
    check('refuses an all-insulated heat problem (no level)', not sf.solve_axisym_heat(
        0.01, 0.02, 0.05, 50, {'inner': {'flux_W_m2': 1}})['ok'])
    check('refuses a current problem without a potential', not sf.solve_axisym_current(
        0.01, 0.02, 0.05, 1e6, {'inner': {'current_density_A_m2': 1}})['ok'])
    check('refuses two different potentials meeting at a corner', not sf.solve_planar_current(
        0.01, 0.1, 0.002, 1e6, {'left': {'potential_V': 1}, 'bottom': {'potential_V': 0}})['ok'])
    check('refuses an unknown edge', not sf.solve_planar_current(0.01, 0.1, 0.002, 1e6, {'north': {'potential_V': 0}})['ok'])
    check('refuses k <= 0', not sf.solve_axisym_heat(0.01, 0.02, 0.05, 0, {'outer': {'temperature_K': 1}})['ok'])
    check('refuses a planar section without depth', not sf.solve_electric_current(
        'planar', 0, 0.01, 0.1, 1e6, {'bottom': {'potential_V': 0}})['ok'])
    check('refuses a source outside the section', not sf.solve_axisym_heat(
        0.0, 0.01, 0.05, 20, {'outer': {'temperature_K': 300}},
        sources=[{'r0': 0, 'z0': 0, 'r1': 0.02, 'z1': 0.05, 'q_W_m3': 1}])['ok'])

    tmp = tempfile.mkdtemp(prefix='scalar-field-selftest-')
    try:
        run_studies(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


def _row(name, domain, materials, sources=None):
    return {'name': name, 'display_name': name, 'description': '', 'physics_ref': '',
            'domain_json': json.dumps(domain), 'materials_json': json.dumps(materials),
            'boundary_conditions_json': '[]', 'source_terms_json': json.dumps(sources or {}),
            'mesh_json': json.dumps({'refine': 3}), 'solver_json': json.dumps({}),
            'last_result_json': '{}', 'last_executed_at': '', 'notes': ''}


def run_studies(tmp):
    from materialsScience import field_results as fr
    from materialsScience import model_execution as mx
    from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
    from materialsScience.physics_interface_seed import SEED_IMPLEMENTATION_CELLS, SEED_PHYSICS_INTERFACES
    from materialsScience.selftest_field_results import _Mgr
    os.environ['POLARI_FIELD_RESULTS_DIR'] = tmp
    axis = {'point': [0.0, 0.0, 0.0], 'direction': [0.0, 0.0, 1.0]}
    rod = _row('heated-rod', {'physics': 'heat-conduction', 'dimension': '2d-axisymmetric', 'reduction': {'axis': axis},
                              'section': {'r_inner_m': 0.0, 'r_outer_m': 0.01, 'length_m': 0.05},
                              'edges': {'outer': {'h_W_m2K': 100, 'T_inf_K': 300}}},
               {'body': {'k_W_mK': 20}},
               {'heat': [{'r0': 0, 'z0': 0, 'r1': 0.01, 'z1': 0.05, 'q_W_m3': 1e7}]})
    bar = _row('bus-bar', {'physics': 'electric-current', 'dimension': '2d-planar',
                           'section': {'width_m': 0.01, 'height_m': 0.1}, 'depth_m': 0.002,
                           'edges': {'bottom': {'potential_V': 1}, 'top': {'potential_V': 0}}},
               {'body': {'sigma_S_m': 1e6}})
    tube = _row('tube-wall', {'physics': 'electric-current', 'dimension': '2d-axisymmetric',
                              'reduction': {'axis': axis},
                              'section': {'r_inner_m': 0.01, 'r_outer_m': 0.02, 'length_m': 0.05},
                              'edges': {'inner': {'potential_V': 1e-3}, 'outer': {'potential_V': 0}}},
                {'body': {'sigma_S_m': 1e6}})
    mgr = _Mgr({'PhysicsInterface': SEED_PHYSICS_INTERFACES,
                'EngineModelTemplate': SEED_ENGINE_MODEL_TEMPLATES + SEED_IMPLEMENTATION_CELLS,
                'FEMModelDefinition': [rod, bar, tube]})
    res = mx._execute_model_body(mgr, 'heated-rod')
    check('study: heated rod (heat-conduction, 2d-axisymmetric) runs the axisym heat cell, centre 812.5 K',
          res.get('ok') and res['engine'] == 'fem.axisym-heat' and abs(res['result']['TMaxK'] - 812.5) < 1e-4,
          res.get('error') or res.get('resolver'))
    rd = fr.read_field_result(res['fieldResult']['manifest']) if res.get('ok') and res.get('fieldResult', {}).get(
        'ok') else {'ok': False, 'error': res.get('fieldResult')}
    check('study: heated-rod field result reads back (T_K point, q_W_m2 cylindrical, revolved label)', rd['ok'] and
          rd['manifest']['fields'][0]['name'] == 'T_K' and rd['manifest']['fields'][1]['basis'] == 'cylindrical'
          and fr.REVOLVED_LABEL in rd['manifest']['render_labels'], rd.get('error'))
    res = mx._execute_model_body(mgr, 'bus-bar')
    check('study: (electric-current, 2d-planar) runs the planar cell, R = 5 milli-ohm',
          res.get('ok') and res['engine'] == 'fem.planar-current' and rel(res['result']['resistanceOhm'], 5e-3) < 1e-9,
          res.get('error') or res.get('resolver'))
    rd = fr.read_field_result(res['fieldResult']['manifest']) if res.get('ok') and res.get('fieldResult', {}).get(
        'ok') else {'ok': False, 'error': res.get('fieldResult')}
    check('study: bus-bar field result reads back (V, J Cartesian, Joule heat cells)', rd['ok'] and
          rd['manifest']['dimension'] == '2d-planar' and 'joule_W_m3' in rd['arrays'] and
          rd['manifest']['fields'][1]['basis'] == 'cartesian', rd.get('error'))
    res = mx._execute_model_body(mgr, 'tube-wall')
    check('study: (electric-current, 2d-axisymmetric) runs the axisym current cell',
          res.get('ok') and res['engine'] == 'fem.axisym-current' and
          rel(res['result']['resistanceOhm'], math.log(2) / (2 * math.pi * 5e4)) < 1e-5,
          res.get('error') or res.get('resolver'))


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
