"""mpe-6 selftest: two-way coupled studies (coupled_models) — plan weave point W7, a self-heating wire.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_coupled_models

Closed form (derived here). A copper wire, radius R, length L, carries I axially and is cooled over its surface by a
film h to T_inf; its ends are adiabatic for heat. Resistivity rises linearly: rho = rho0 (1 + alpha dT), so with the
current fixed the Joule power is P = I^2 rho L / (pi R^2) = P0 (1 + alpha dT), P0 = I^2 L / (sigma0 pi R^2).
The heat leaves through the film (surface rise P / (2 pi R L h)) after crossing the wire (a uniform source in a
cylinder sits q R^2 / 8k above the surface on average, = P / (8 pi k L)), so the MEAN rise is dT = P Rth with
    Rth = 1 / (2 pi R L h) + 1 / (8 pi k L).
Together: dT = P0 Rth (1 + alpha dT)  ->  dT = P0 Rth / (1 - alpha P0 Rth), a steady state only while the loop gain
alpha P0 Rth < 1; at or past it the heating outruns the cooling (thermal runaway) and there is no steady state.
The coupling passes the MEAN temperature into sigma, which is exactly what the closed form assumes; the heat solve is
P2 and the temperature profile is quadratic in r, so the FEM side carries no discretisation error here.
"""
import json
import math
import os
import shutil
import tempfile

from materialsScience import coupled_models as cm

PASSED = FAILED = 0
R, L, H, K, SIGMA0, ALPHA, T0 = 5e-4, 0.1, 50.0, 400.0, 5.96e7, 0.00393, 293.15
RTH = 1 / (2 * math.pi * R * L * H) + 1 / (8 * math.pi * K * L)
AREA = math.pi * R * R


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def closed_form(current):
    p0 = current ** 2 * L / (SIGMA0 * AREA)
    gain = ALPHA * p0 * RTH
    return p0, gain, (p0 * RTH / (1 - gain) if gain < 1 else None)


def _row(name, domain, materials, sources=None):
    return {'name': name, 'display_name': name, 'description': '', 'physics_ref': '',
            'domain_json': json.dumps(domain), 'materials_json': json.dumps(materials),
            'boundary_conditions_json': '[]', 'source_terms_json': json.dumps(sources or {}),
            'mesh_json': json.dumps({'refine': 2}), 'solver_json': json.dumps({'include_field': False}),
            'last_result_json': '{}', 'last_executed_at': '', 'notes': ''}


def manager_for(current):
    from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
    from materialsScience.physics_interface_seed import SEED_IMPLEMENTATION_CELLS, SEED_PHYSICS_INTERFACES
    from materialsScience.selftest_field_results import _Mgr
    axis = {'point': [0.0, 0.0, 0.0], 'direction': [0.0, 0.0, 1.0]}
    section = {'r_inner_m': 0.0, 'r_outer_m': R, 'length_m': L}
    cur = _row('wire-current', {'physics': 'electric-current', 'dimension': '2d-axisymmetric',
                                'reduction': {'axis': axis}, 'section': section,
                                'edges': {'bottom': {'potential_V': 0.0},
                                          'top': {'current_density_A_m2': current / AREA}}},
               {'body': {'sigma_S_m': SIGMA0}})
    heat = _row('wire-heat', {'physics': 'heat-conduction', 'dimension': '2d-axisymmetric',
                              'reduction': {'axis': axis}, 'section': section,
                              'edges': {'outer': {'h_W_m2K': H, 'T_inf_K': T0}}},
                {'body': {'k_W_mK': K}},
                {'heat': [{'r0': 0.0, 'z0': 0.0, 'r1': R, 'z1': L, 'q_W_m3': 0.0}]})
    return _Mgr({'PhysicsInterface': SEED_PHYSICS_INTERFACES,
                 'EngineModelTemplate': SEED_ENGINE_MODEL_TEMPLATES + SEED_IMPLEMENTATION_CELLS,
                 'FEMModelDefinition': [cur, heat]})


SPEC = {'models': ['wire-current', 'wire-heat'],
        'transfers': [
            {'from': 'wire-current', 'result': 'jouleW', 'to': 'wire-heat', 'input': 'sources',
             'transform': {'kind': 'scale', 'factor': 1.0 / (AREA * L)},
             'template': [{'r0': 0.0, 'z0': 0.0, 'r1': R, 'z1': L, 'q_W_m3': '$value'}]},
            {'from': 'wire-heat', 'result': 'TMeanK', 'to': 'wire-current', 'input': 'sigma',
             'transform': {'kind': 'sigma_of_T', 'sigma0': SIGMA0, 'alpha': ALPHA, 'T0': T0}}],
        'converge': {'on': [{'model': 'wire-heat', 'result': 'TMeanK', 'abs_tol': 1e-6}], 'max_iterations': 60}}


def main():
    # Rth = 1 / (2 pi 5e-4 0.1 50) + 1 / (8 pi 400 0.1) = 63.662 + 0.000995 = 63.663 K/W
    check('Rth = 63.663 K/W (hand)', abs(RTH - 63.663) < 1e-3, RTH)
    # runaway current: alpha P0 Rth = 1 -> I^2 = sigma0 pi R^2 / (L alpha Rth) = 46.81 / 0.025020 = 1871 -> 43.3 A
    i_crit = math.sqrt(SIGMA0 * AREA / (L * ALPHA * RTH))
    check('runaway current 43.3 A (hand)', abs(i_crit - 43.25) < 0.05, i_crit)

    tmp = tempfile.mkdtemp(prefix='coupled-selftest-')
    os.environ['POLARI_FIELD_RESULTS_DIR'] = tmp
    try:
        # --- 10 A: P0 = 100 * 0.1 / 46.81 = 0.21363 W, gain 0.0534, dT = 13.600 / 0.9466 = 14.37 K
        p0, gain, dt = closed_form(10.0)
        mgr = manager_for(10.0)
        res = cm.run_coupled(mgr, SPEC, stage_key='self-heat')
        check('10 A: converges', res['ok'] and res['converged'], res.get('error'))
        check('10 A: mean rise = closed form 14.37 K within 1e-4 K',
              res['ok'] and abs(res['monitored']['wire-heat.TMeanK'] - T0 - dt) < 1e-4,
              (res.get('monitored'), dt))
        check('10 A: settles in a few sweeps (gain 0.053)', res['ok'] and res['iterations'] <= 8, res.get('iterations'))
        check('10 A: Joule power = P0 (1 + alpha dT) within 1e-6',
              res['ok'] and abs(res['results']['wire-current']['jouleW'] / (p0 * (1 + ALPHA * dt)) - 1) < 1e-6)
        check('10 A: the converged sweep is persisted with __coupled on both rows',
              res.get('persisted') == {'wire-current': True, 'wire-heat': True} and
              json.loads(mgr.objectTables['FEMModelDefinition'][1].last_result_json)['__coupled']['converged'])
        check('10 A: history records each sweep with its change', len(res['history']) == res['iterations'] and
              'change' in res['history'][-1])

        # --- 30 A: gain 0.481, dT = 122.4 / 0.519 = 235.8 K; slower (each sweep keeps ~48 % of the error)
        _p0, gain30, dt30 = closed_form(30.0)
        res30 = cm.run_coupled(manager_for(30.0), SPEC, stage_key='self-heat', persist=False)
        check('30 A: converges to 235.8 K within 1e-4 K', res30['ok'] and
              abs(res30['monitored']['wire-heat.TMeanK'] - T0 - dt30) < 1e-4, (res30.get('monitored'), dt30))
        check('30 A: needs more sweeps than 10 A (gain 0.48 vs 0.05)', res30['iterations'] > res['iterations'])
        # relaxation 0.5 on the same case still lands on the same answer
        spec_relax = dict(SPEC, converge=dict(SPEC['converge'], relaxation=0.5, max_iterations=120))
        res_rx = cm.run_coupled(manager_for(30.0), spec_relax, persist=False)
        check('30 A with relaxation 0.5: same fixed point', res_rx['ok'] and
              abs(res_rx['monitored']['wire-heat.TMeanK'] - res30['monitored']['wire-heat.TMeanK']) < 1e-4)

        # --- 50 A: gain 1.34 > 1: thermal runaway, no steady state; the report must say so, not return a number
        _p0, gain50, dt50 = closed_form(50.0)
        check('50 A: gain 1.34 (hand) -> no closed-form steady state', dt50 is None and abs(gain50 - 1.336) < 0.01,
              gain50)
        spec50 = dict(SPEC, converge=dict(SPEC['converge'], max_iterations=25))
        res50 = cm.run_coupled(manager_for(50.0), spec50, persist=False)
        check('50 A: refuses with "no steady state" and a growing change ratio',
              not res50['ok'] and not res50['converged'] and 'no steady state' in res50['error'] and
              (res50.get('changeRatio') or 0) > 1, res50.get('error'))
        check('50 A: the history shows the temperature climbing', len(res50['history']) >= 3 and
              res50['history'][-1]['monitored']['wire-heat.TMeanK'] >
              res50['history'][-2]['monitored']['wire-heat.TMeanK'] > res50['history'][-3]['monitored'][
                  'wire-heat.TMeanK'])
        check('50 A: nothing is persisted for an unconverged run', 'persisted' not in res50)

        # --- spec problems and transform refusals
        check('spec: one model is refused', cm.spec_problems(dict(SPEC, models=['wire-heat'])))
        check('spec: unknown transform is refused', cm.spec_problems(dict(SPEC, transfers=[
            dict(SPEC['transfers'][0], transform={'kind': 'eval'})])))
        check('spec: a monitor without a tolerance is refused', cm.spec_problems(dict(SPEC, converge={
            'on': [{'model': 'wire-heat', 'result': 'TMeanK'}]})))
        check('transform sigma_of_T refuses 1 + alpha dT <= 0', _raises(lambda: cm.TRANSFORMS['sigma_of_T'](
            -1000.0, {'sigma0': 1, 'alpha': 0.004, 'T0': 0})))
        bad = cm.run_coupled(manager_for(10.0), dict(SPEC, models=['wire-current', 'no-such-study'],
                                                     transfers=[dict(SPEC['transfers'][0], to='no-such-study')],
                                                     converge={'on': [{'model': 'no-such-study',
                                                                       'result': 'TMeanK', 'abs_tol': 1}]}))
        check('a missing study refuses before any solve, naming it', not bad['ok'] and 'no-such-study' in bad['error'],
              bad.get('error'))
        run_stage(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


def _raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def run_stage(tmp):
    """The coupledModels stage kind: executor report contract + the gate over the persisted rows."""
    from simulations.coupled_models_stage import evaluate_coupled_models_gate, run_coupled_models_stage
    from simulations.engine_model_stage import stage_verdict
    mgr = manager_for(10.0)
    stage = {'key': 'self-heat', 'kind': 'coupledModels', 'coupling': SPEC}
    check('gate before any run: incomplete, says why', not evaluate_coupled_models_gate(mgr, stage)['complete'])
    rep = run_coupled_models_stage(mgr, 'msim-x', stage, {}, msim=None)
    check('stage: achieved, winner carries the monitored values as derived values',
          rep['achieved'] and rep['error'] is None and
          abs(rep['winner']['derivedValues']['wire-heat.TMeanK'] - T0 - closed_form(10.0)[2]) < 1e-4, rep.get('error'))
    check('stage: report keeps the iteration history', rep['coupledModels']['iterations'] >= 2 and
          rep['coupledModels']['history'])
    v = stage_verdict(mgr, None, stage)
    check('stage verdict (shared dispatcher) reads the persisted rows: complete', v['complete'], v)
    rep50 = run_coupled_models_stage(manager_for(50.0), 'msim-x',
                                     dict(stage, coupling=dict(SPEC, converge=dict(SPEC['converge'],
                                                                                   max_iterations=20))), {}, msim=None)
    check('stage at 50 A: not achieved, exhausted, the runaway reason in the attempt',
          not rep50['achieved'] and rep50['exhausted'] and 'no steady state' in rep50['attempts'][0]['reason'])


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
