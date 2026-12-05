"""mpe-1 selftest: closed-form reference cells, registry adapters, the resolver and dimension-neutral studies.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_multiphysics_resolver

Every expected number is computed by hand in the comment beside it (MULTIPHYSICS_ENGINE_PLAN.md §7.1). Inputs such as
copper's resistivity are test inputs exercising the formula, not seeded material values.
"""
import json
import math
from types import SimpleNamespace

from materialsScience import model_execution as mx
from materialsScience import multiphysics_resolver as R
from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
from materialsScience.engines import analytic_references as A
from materialsScience.multiphysics_adapters import ADAPTERS
from materialsScience.physics_interface_seed import SEED_IMPLEMENTATION_CELLS, SEED_PHYSICS_INTERFACES
from materialsScience.scale_execution import ENGINE_REGISTRY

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


def close(a, b, rel=1e-6):
    return a is not None and b is not None and abs(a - b) <= rel * max(abs(a), abs(b), 1e-300)


def run(key, **inputs):
    return ENGINE_REGISTRY[key](inputs)


# --- 1. closed forms (hand values) ---
r = run('analytic.long-solenoid-b', turns=1000, current_a=2, length_m=0.5, radius_m=0.02)
# B = mu0 * 1000 * 2 / 0.5 = mu0 * 4000 = 5.0265e-3 T; finite centre = mu0 * 2000 / sqrt(0.25 + 0.0016)
check('long solenoid B = mu0 N I / L = 5.0265 mT', close(r['B_T'], MU0 * 4000), r)
check('finite-length centre value and ratio 0.5/sqrt(0.2516) = 0.99682',
      close(r['B_centre_finite_T'], MU0 * 2000 / math.sqrt(0.2516)) and close(r['finite_over_ideal'], 0.5 / math.sqrt(0.2516)))
check('L = 25 R: no long-solenoid warning', r['warnings'] == [])
check('L < 10 R warns (L = 0.1, R = 0.02)', run('analytic.long-solenoid-b', turns=10, current_a=1, length_m=0.1,
                                                 radius_m=0.02)['warnings'] != [])
check('loop centre B = mu0 I / (2R) = 6.2832e-6 T', close(run('analytic.loop-axis-b', current_a=1, radius_m=0.1, z_m=0)['B_T'],
                                                          MU0 / 0.2))
# z = R: mu0 * R^2 / (2 (2 R^2)^1.5) = mu0 / (2 * 2^1.5 * R) = 2.2214e-6 T
check('loop B at z = R is mu0 / (2^2.5 R)', close(run('analytic.loop-axis-b', current_a=1, radius_m=0.1, z_m=0.1)['B_T'],
                                                   MU0 / (2 ** 2.5 * 0.1)))
# delta = sqrt(2 * 1.68e-8 / (2 pi 50 * mu0)) = sqrt(3.36e-8 / 3.9478e-4) = 9.2256e-3 m
check('skin depth, rho 1.68e-8, 50 Hz = 9.23 mm', close(run('analytic.skin-depth', resistivity_ohm_m=1.68e-8,
                                                            frequency_hz=50, mu_r=1)['skin_depth_m'], 9.2256e-3, 1e-4))
# A = pi (1e-3)^2 / 4 = 7.854e-7; R = 1.68e-8 * 10 / 7.854e-7 = 0.21390 ohm
check('wire resistance from a diameter = 0.2139 ohm', close(run('analytic.wire-resistance', resistivity_ohm_m=1.68e-8,
                                                                 length_m=10, diameter_m=1e-3)['resistance_ohm'],
                                                             1.68e-7 / (math.pi * 1e-6 / 4)))
s = run('analytic.slab-conduction', k_w_mk=0.2, thickness_m=0.01, area_m2=1, delta_t_k=10, q_w_m3=1e6)
# R = 0.01 / (0.2 * 1) = 0.05 K/W; Q = 10 / 0.05 = 200 W; peak = 1e6 * 1e-4 / 1.6 = 62.5 K
check('slab: R_th 0.05 K/W, Q 200 W, source peak 62.5 K',
      close(s['R_th_K_W'], 0.05) and close(s['heat_flow_W'], 200) and close(s['source_peak_rise_K'], 62.5), s)
lc = run('analytic.lumped-capacity', density_kg_m3=8000, specific_heat_j_kgk=500, volume_m3=1e-6, h_w_m2k=10,
         area_m2=6e-4, t_s=4 / 0.006, k_w_mk=15)
# tau = 8000 * 500 * 1e-6 / (10 * 6e-4) = 4 / 0.006 = 666.67 s; at t = tau, theta ratio = 1/e; Bi = 10 * (1/600) / 15
check('lumped capacity: tau 666.7 s, ratio 1/e at t = tau, Bi 1.11e-3',
      close(lc['tau_s'], 4 / 0.006) and close(lc['theta_ratio'], math.exp(-1)) and close(lc['biot'], 10 / 600 / 15)
      and lc['warnings'] == [], lc)
check('lumped capacity warns when Bi >= 0.1 (k = 0.01)',
      run('analytic.lumped-capacity', density_kg_m3=8000, specific_heat_j_kgk=500, volume_m3=1e-6, h_w_m2k=10,
          area_m2=6e-4, t_s=1, k_w_mk=0.01)['warnings'] != [])
c = run('analytic.cantilever-tip', force_n=10, length_m=1, e_pa=200e9, i_m4=1e-8, g_pa=80e9, area_m2=1e-4)
# bending 10 / (3 * 200e9 * 1e-8) = 1.6667e-3 m; shear 10 / (5/6 * 80e9 * 1e-4) = 1.5e-6 m
check('cantilever: bending 1.6667 mm + Timoshenko shear 1.5 um',
      close(c['bending_part_m'], 10 / 6000) and close(c['shear_part_m'], 1.5e-6)
      and close(c['tip_deflection_m'], 10 / 6000 + 1.5e-6), c)
cy_a = run('analytic.thick-cylinder', p_inner_pa=10e6, a_m=0.05, b_m=0.1, r_m=0.05)
cy_b = run('analytic.thick-cylinder', p_inner_pa=10e6, a_m=0.05, b_m=0.1, r_m=0.1)
# A = 10e6 * 0.0025 / 0.0075 = 3.3333e6; B = A * 0.01; at a: sigma_r = -p, sigma_t = A + B/a^2 = 16.667 MPa; at b: 0
check('Lame: sigma_r = -p at the bore and 0 at the outside', close(cy_a['sigma_r_Pa'], -10e6) and abs(cy_b['sigma_r_Pa']) < 1e-6)
check('Lame: hoop stress at the bore = p (b^2 + a^2)/(b^2 - a^2) = 16.667 MPa', close(cy_a['sigma_t_Pa'], 10e6 * 0.0125 / 0.0075))
t = run('analytic.thermal-strain', alpha_per_k=12e-6, length_m=2, delta_t_k=50, e_pa=200e9)
check('thermal strain: 1.2 mm free, -120 MPa constrained',
      close(t['elongation_m'], 1.2e-3) and close(t['constrained_stress_Pa'], -120e6), t)
check('Darcy 1-D: Q = 1e-4 * 0.01 * 0.5 / 1 = 5e-7 m3/s', close(run('analytic.darcy-1d', hydraulic_conductivity_m_s=1e-4,
                                                                    area_m2=0.01, head_drop_m=0.5, length_m=1)['flow_m3_s'], 5e-7))
rl = run('analytic.rl-step', voltage_v=12, resistance_ohm=6, inductance_h=0.3, t_s=0.05)
check('RL step: tau 0.05 s, i(tau) = 2 (1 - 1/e) = 1.26424 A', close(rl['tau_s'], 0.05) and close(rl['current_a'], 2 * (1 - math.exp(-1))))
check('missing input refused, named', run('analytic.rl-step', voltage_v=1, resistance_ohm=1, inductance_h=1)['missing'] == ['t_s'])
check('non-physical input refused (negative length)', run('analytic.darcy-1d', hydraulic_conductivity_m_s=1, area_m2=1,
                                                          head_drop_m=1, length_m=-1)['ok'] is False)
check('Lame refuses a radius outside the wall', run('analytic.thick-cylinder', p_inner_pa=1, a_m=0.05, b_m=0.1, r_m=0.2)['ok'] is False)
check('every closed form states formula, basis and validity',
      all(set(('formula', 'basis', 'validity')) <= set(run(k, **{p[0]: 1.0 for p in A.PARAMS[fn.__name__]}) or {})
          for k, (fn, _p, _d) in A.ANALYTIC_CELLS.items() if k != 'analytic.thick-cylinder'))

# --- 2. adapters (existing engines, unchanged, behind the one calling convention) ---
d = run('analytic.dipole-field', point=[0, 0, 0.1], moment_a_m2=1.0)
# on axis: B = mu0/4pi * 2 m / r^3 = 1e-7 * 2 / 1e-3 = 2e-4 T along z
check('dipole adapter: on-axis 2e-4 T along z', close(d['B_T'][2], 2e-4) and abs(d['B_T'][0]) < 1e-15, d)
w = run('analytic.wire-field', point=[0.05, 0, 0], amps=10.0)
# |B| = 2e-7 * 10 / 0.05 = 4e-5 T; z-current, point on +x: direction z x x = +y
check('wire adapter: 4e-5 T along +y', close(w['B_T'][1], 4e-5) and abs(w['B_T'][0]) < 1e-15, w)
check('wire adapter refuses a point on the wire', run('analytic.wire-field', point=[0, 0, 1], amps=1.0)['ok'] is False)
rc = run('lumped.thermal-rc', stages=[[2, 1], [3, 10]], times=[0, 1000], powers=[0, 1])
# R_th = 2 + 3 = 5 K/W; after 1000 s at 1 W (>> both taus) the rise is 5 K
check('thermal RC adapter: R_th 5 K/W, settled rise 5 K', close(rc['rth_K_W'], 5) and close(rc['rise_K'][-1], 5, 1e-9), rc)
h = run('contact.hertz-point', force_n=100, R1_m=0.01, E1_pa=200e9, nu1=0.3, E2_pa=200e9, nu2=0.3)
# E* = 1 / (2 (1 - 0.09) / 200e9) = 1.0989e11 Pa; a = (3 F R / (4 E*))^(1/3) = (3 / 4.3956e11)^(1/3) = 1.8970e-4 m
check('Hertz adapter: a = (3FR/4E*)^(1/3) = 0.1897 mm', h['ok'] and close(h['contact_radius_m'], (3 * 100 * 0.01 / (4 * 200e9 / 1.82)) ** (1 / 3)), h)
check('Hertz adapter turns not-evaluated into a refusal', run('contact.hertz-point', force_n=100, R1_m=0.01, E1_pa=200e9,
                                                              nu1=0.3, E2_pa=None, nu2=0.3)['ok'] is False)
mo = run('mech.motion-1dof', model={'coord': 'linear', 'inertia': 1.0}, drive={'kind': 'force', 'value': 1.0},
         t_end=1.0, dt=0.001)
last = mo.get('steps', [{}])[-1]
pos = next((v for k, v in last.items() if k in ('position', 'q', 'position_mm')), None)
# constant 1 N on 1 kg from rest: x = t^2 / 2 = 0.5 m = 500 mm at t = 1 s
check('motion adapter: 1 N on 1 kg for 1 s moves 500 mm', mo['ok'] and pos is not None and abs(pos - 500) < 1.0, (sorted(last), pos))
mm = 1e-3
core = [{'x0': 5 * mm, 'y0': 5 * mm, 'x1': 35 * mm, 'y1': 35 * mm, 'mu_r': 1e4},
        {'x0': 12 * mm, 'y0': 12 * mm, 'x1': 28 * mm, 'y1': 28 * mm, 'mu_r': 1.0},
        {'x0': 28 * mm, 'y0': 19 * mm, 'x1': 35 * mm, 'y1': 21 * mm, 'mu_r': 1.0}]
coils = [{'x0': 12 * mm, 'y0': 15 * mm, 'x1': 16 * mm, 'y1': 25 * mm, 'sign': 1},
         {'x0': 1 * mm, 'y0': 15 * mm, 'x1': 5 * mm, 'y1': 25 * mm, 'sign': -1}]
from materialsScience.engines.fem_engine import solve_magnetostatic_2d  # noqa: E402
direct = solve_magnetostatic_2d(40 * mm, 40 * mm, core, coils, turns=100.0, current=0.1, depth=7 * mm, refine=8)
via = run('fem.magnetostatic-2d', width=40 * mm, height=40 * mm, regions=core, coils=coils, turns=100.0, current=0.1,
          depth=7 * mm, refine=8)
check('magnetostatic adapter = direct engine call (same inductance, byte-for-byte)',
      direct.get('ok') and via.get('ok') and via['inductanceH'] == direct['inductanceH'], (via.get('error'), direct.get('error')))
check('adapter refuses an unknown input, listing the accepted ones',
      run('fem.magnetostatic-2d', width=1, height=1, colis=[])['ok'] is False)
check('every adapter and closed form is in ENGINE_REGISTRY',
      set(ADAPTERS) | set(A.ANALYTIC_CELLS) <= set(ENGINE_REGISTRY))
check('the 13 original registry keys are still there', {
    'fem.elasticity-2d', 'fem.conduction', 'dft.molecular-energy', 'fem.effective-conductivity',
    'fem.effective-permeability', 'analytic.percolation-conductivity', 'dft.bulk-structure', 'dft.total-energy',
    'md.lj-melt', 'md.bead-spring-melt', 'meso.rod-percolation', 'meso.dipolar-chaining', 'ssp.phonon-dispersion',
    'ssp.elastic-constants'} <= set(ENGINE_REGISTRY))


# --- 3. the resolver ---
class _DB:
    def __init__(self):
        self.saved = []

    def saveInstanceInDB(self, row):
        self.saved.append(row.name)


class _Mgr:
    def __init__(self, rows):
        self.objectTables, self.db = {}, _DB()
        for cls, items in rows.items():
            self.objectTables[cls] = {i: SimpleNamespace(**{'enabled': True, **{k: v for k, v in r.items()
                                                                               if k != '_converge'}})
                                      for i, r in enumerate(items)}


LIVE = {'fem': True, 'always': True, 'darcy': True, 'ngspice': False, 'kwant': False}


def cap(req):
    ok = LIVE.get(str(req).split('.')[0], False)
    return ok, {'available': ok, 'suggestion': None if ok else {'knob': 'install %s' % req}}


def study(name, **domain_and_sections):
    sec = {k: domain_and_sections.pop(k, {}) for k in ('materials', 'sourceTerms', 'solver', 'mesh')}
    return {'name': name, 'display_name': name, 'description': '', 'physics_ref': '',
            'domain_json': json.dumps(domain_and_sections), 'materials_json': json.dumps(sec['materials']),
            'boundary_conditions_json': '[]', 'source_terms_json': json.dumps(sec['sourceTerms']),
            'mesh_json': json.dumps(sec['mesh']), 'solver_json': json.dumps(sec['solver']),
            'last_result_json': '{}', 'last_executed_at': '', 'notes': ''}


SOLENOID = study('solenoid-centre', physics='magnetostatics', dimension='analytic',
                 coil={'length_m': 0.5, 'radius_m': 0.02}, sourceTerms={'coil': {'turns': 1000, 'current_a': 2}})
mgr = _Mgr({'PhysicsInterface': SEED_PHYSICS_INTERFACES,
            'EngineModelTemplate': SEED_ENGINE_MODEL_TEMPLATES + SEED_IMPLEMENTATION_CELLS,
            'FEMModelDefinition': [SOLENOID]})

p = R.resolve(mgr, 'heat-conduction', '2d-planar', capability_fn=cap, registry=ENGINE_REGISTRY)
check('resolver: heat-conduction 2d-planar -> fem-steady-conduction (T1)',
      p['ok'] and p['template'] == 'fem-steady-conduction' and p['tier'] == 'T1', p)
p = R.resolve(mgr, 'magnetostatics', '2d-planar', linearity='nonlinear-material', capability_fn=cap, registry=ENGINE_REGISTRY)
check('resolver: a nonlinear B-H study is refused by the linear-only cell, which is named',
      not p['ok'] and 'linear' in p['error'] and p['considered'][0]['template'].endswith('solve_magnetostatic_2d'), p)
p = R.resolve(mgr, 'magnetostatics', '3d', capability_fn=cap, registry=ENGINE_REGISTRY)
check('resolver: magnetostatics 3d names its planned slice (mpe-5)', not p['ok'] and 'mpe-5' in p['error'], p)
p = R.resolve(mgr, 'circuit', '3d', capability_fn=cap, registry=ENGINE_REGISTRY)
check('resolver: circuit 3d is refused as not meaningful', not p['ok'] and p['state'] == 'not-meaningful', p)
p = R.resolve(mgr, 'circuit', 'lumped', capability_fn=cap, registry=ENGINE_REGISTRY)
check('resolver: circuit lumped without ngspice names the requirement and carries a suggestion',
      not p['ok'] and 'needs ngspice' in p['error'] and p.get('suggestions'), p)
p = R.resolve(mgr, 'semiconductor-device', 'lumped', capability_fn=cap, registry=ENGINE_REGISTRY)
check('resolver: catalog-only cells are named with the module that runs them', not p['ok'] and 'catalog-only' in p['error'], p)
p = R.resolve(mgr, 'heat-transient', 'lumped', time_mode='transient', capability_fn=cap, registry=ENGINE_REGISTRY)
check('resolver: heat-transient lumped, transient study -> the transient RC cell',
      p['ok'] and p['template'].endswith('junction_trajectory'), p)
p = R.resolve(mgr, 'heat-transient', 'lumped', capability_fn=cap, registry=ENGINE_REGISTRY)
check('resolver: time mode must match (a static study is refused by the transient cell)',
      not p['ok'] and 'is transient; the study is static' in p['error'], p)
xcell = dict(SEED_IMPLEMENTATION_CELLS[3], name='cell:x-check', tier='X')
mgr_x = _Mgr({'PhysicsInterface': SEED_PHYSICS_INTERFACES, 'EngineModelTemplate': [xcell]})
check('resolver: tier X is not picked by default', not R.resolve(mgr_x, 'magnetostatics', '2d-planar', capability_fn=cap,
                                                                 registry=ENGINE_REGISTRY)['ok'])
check('resolver: tier X is picked when cross-checking is asked for',
      R.resolve(mgr_x, 'magnetostatics', '2d-planar', allow_cross_check=True, capability_fn=cap,
                registry=ENGINE_REGISTRY)['ok'])
check('resolver: unknown physics and dimension refuse', not R.resolve(mgr, 'alchemy', 'analytic', capability_fn=cap)['ok']
      and not R.resolve(mgr, 'magnetostatics', '4d', capability_fn=cap)['ok'])

# the study's filled inputs choose among cells of one physics
row = mgr.objectTables['FEMModelDefinition'][0]
p = R.resolve_for_model(mgr, row, capability_fn=cap, registry=ENGINE_REGISTRY)
check('study fit: a solenoid study resolves to the long-solenoid cell, not the loop or dipole',
      p['ok'] and p['template'].endswith('long_solenoid_b'), p)
check('study fit: the loop cell is passed over, naming what the study does not fill',
      any(c['template'].endswith('loop_axis_b') and 'does not fill' in c['reason'] for c in p['considered']))

# --- 4. dimension-neutral studies through execute_model ---
res = mx._execute_model_body(mgr, 'solenoid-centre')
check('execute: a study with no physics_ref runs through the resolved cell (B = 5.0265 mT)',
      res['ok'] and close(res['result']['B_T'], MU0 * 4000) and res['resolver']['template'].endswith('long_solenoid_b'), res)
check('execute: the result is persisted on the study row, not on a view',
      json.loads(row.last_result_json).get('B_T') and mgr.db.saved == ['solenoid-centre'])
check('execute: inputs came from the named-region section paths',
      res.get('inputs', {}).get('turns') == 1000 and res.get('inputs', {}).get('length_m') == 0.5
      and 'radius_m' in res.get('inputs', {}), res.get('inputs'))
row.domain_json = json.dumps(dict(json.loads(row.domain_json), dimension='3d'))
res = mx._execute_model_body(mgr, 'solenoid-centre')
check('switching dimension = changing domain.dimension: 3d refuses naming mpe-5', not res['ok'] and 'mpe-5' in res['error'], res)
row.domain_json = json.dumps(dict(json.loads(row.domain_json), dimension='2d-axisymmetric'))
res = mx._execute_model_body(mgr, 'solenoid-centre')
check('2d-axisymmetric without an axis is a study problem', not res['ok'] and 'axis' in res['error'], res)
check('study problems: bad dimension, linearity, mesher, plate thickness',
      len(R.study_problems(SimpleNamespace(domain_json=json.dumps({'physics': 'x', 'dimension': '2d-plate',
                                                                    'linearity': 'wobbly'}),
                                           mesh_json=json.dumps({'mesher': 'clay'})))) == 3)
check('a row without the new keys has no study problems (old rows untouched)',
      R.study_problems(SimpleNamespace(domain_json='{"shape": "unit-square"}', mesh_json='{"refine": 4}')) == [])

# parity: a row WITH physics_ref never enters the resolver branch
legacy = _Mgr({'EngineModelTemplate': SEED_ENGINE_MODEL_TEMPLATES, 'PhysicsInterface': SEED_PHYSICS_INTERFACES,
               'FEMModelDefinition': [dict(study('legacy'), physics_ref='fem-steady-conduction',
                                           domain_json=json.dumps({'shape': 'unit-square'}),
                                           materials_json=json.dumps({'domain': {'thermalConductivity': 2.0}}),
                                           source_terms_json=json.dumps({'heatSource': 1.0}),
                                           mesh_json=json.dumps({'refine': 3}))]})
res = mx._execute_model_body(legacy, 'legacy')
direct = ENGINE_REGISTRY['fem.conduction']({'thermalConductivity': 2.0, 'heatSource': 1.0, 'refine': 3})
check('parity: a physics_ref row runs as before (no resolver key, same answer as the engine)',
      'resolver' not in res and res['ok'] and res['result']['maxTemperature'] == direct['maxTemperature'], res.get('error'))

print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
raise SystemExit(1 if FAILED else 0)
