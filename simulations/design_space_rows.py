"""
@module simulations.design_space_rows

Explorer limit-state maps -> LimitStateSurface rows (+ P(fail) from a row alone), and the seed pairs (the empty class +
the analysis that runs a solenoid viability map). No custom API: the analysis is an AnalysisDefinition row.
"""
import json
import math
import re
from types import SimpleNamespace

ANALYSIS = 'design-space-solenoid-limit-states'


def _is_live(manager):
    return hasattr(manager, 'getObjectTyping')


def _upsert(manager, cls, fields):
    """Same contract as materialsScience.solenoid_study_rows._upsert (live rows register themselves by id: looked
    up by name, never stored twice)."""
    from materialsScience.solenoid_study_rows import _upsert as up
    return up(manager, cls, fields)


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def _json(v):
    return json.dumps(v, sort_keys=True, default=lambda o: o if isinstance(o, (int, float, str)) else str(o))


def write_limit_state_surfaces(manager, design_space_ref, explorer, ls_map, evaluator_ref, fixed=None, provenance=''):
    """One LimitStateSurface row per mode in ls_map (Explorer.map_limit_states). -> [row names]"""
    from simulations.limit_state_surface import LimitStateSurface
    names = []
    for mode, m in ls_map.items():
        detail = next((p['modes'][mode]['detail'] for p in explorer.points if mode in p['modes']), '')
        unit = next((p['modes'][mode]['unit'] for p in explorer.points if mode in p['modes']), '')
        status = 'located' if m['boundaryPoints'] else ('masked' if m['masked'] else 'no-crossing')
        if m.get('surrogate') and m['surrogate'].get('graded') is False:
            status += '+binary'
        bps = [{k: v for k, v in b.items()} for b in m['boundaryPoints']]
        name = '%s/%s' % (design_space_ref, slug(mode))
        _upsert(manager, LimitStateSurface, dict(
            name=name, design_space_ref=design_space_ref, failure_mode=mode, margin_unit=unit,
            limit_description=detail, evaluator_ref=evaluator_ref, axes_json=_json(explorer.axes),
            fixed_json=_json(fixed or explorer.fixed), boundary_points_json=_json(bps),
            masked_json=_json(m['masked']), importance_json=_json(m['importance']),
            switch_effects_json=_json(m.get('switchEffects') or {}),
            surrogate_json=_json(m.get('surrogateRecipe') or {}), space_fractions_json=_json(m['spaceFractions'] or {}),
            status=status, points_evaluated=len(explorer.points), provenance=provenance))
        names.append(name)
    return names


def p_fail(row, point):
    """P(fail) of the row's mode at a point, from the stored surrogate alone (no evaluator, no explorer)."""
    from simulations.design_space import surrogate_features
    axes = json.loads(row.axes_json)
    s = json.loads(row.surrogate_json)
    if not s.get('coef'):
        return None
    f = surrogate_features(axes, point, s.get('basis', 'linear'))
    gt = sum(a * b for a, b in zip(f, s['coef']))            # in the target space (identity or asinh: same sign)
    sd = max(s['sd'], 1e-300)
    return 0.5 * math.erfc(gt / (sd * math.sqrt(2.0)))

RUNNER = 'simulations.design_space_runner'
FAMILIES = {
    'round': {'module': 'materialsScience.solenoid_viability', 'space': 'SPACE_DEFAULT', 'grow': 'plunger_r_mm',
              'size': {'product': [['outer_d_mm', 2], ['length_mm', 1]]}},
    'dframe': {'module': 'materialsScience.solenoid_viability_dframe', 'space': 'SPACE_DFRAME', 'grow': 'w_p_mm',
               'size': {'product': [['volume_mm3', 1]]}},
}


def define_solenoid_design_space(manager, name='', family='round', material_set_json='{}', space_json='{}',
                                 seed_n='80', explore_n='40', n_pairs='8', field='0', limit_modes_json='',
                                 persist_policy_json='{}'):
    """AnalysisDefinition design-space-define-solenoid: one DesignSpaceDefinition row for a solenoid family and
    material set (axes from the family's space + overrides; hints; plan seed -> explore -> expand -> limit states)."""
    import importlib
    from simulations.design_space_definition import DesignSpaceDefinition
    from materialsScience import solenoid_viability as v
    # a no-code solution passes unset inputs as None (overriding these defaults): normalise
    family = family or 'round'
    seed_n, explore_n, n_pairs = seed_n or '80', explore_n or '40', n_pairs or '8'
    field, limit_modes_json, persist_policy_json = field or '0', limit_modes_json or '', persist_policy_json or '{}'
    fam = FAMILIES.get(family)
    if fam is None:
        return {'ok': False, 'error': "family is one of %s" % sorted(FAMILIES)}
    mod = importlib.import_module(fam['module'])
    ms = dict(v.MATERIAL_SET_DEFAULT, **json.loads(material_set_json or '{}'))
    sp = dict(getattr(mod, fam['space']), **json.loads(space_json or '{}'))
    axes = v.axes_from_space(sp)
    fixed = {k: x for k, x in sp.items() if not isinstance(x, list)}
    fld = str(field) in ('1', 'true', 'True')
    hints = v.hints_for(ms, sp) if family == 'round' else {}
    plan = [{'op': 'seed', 'n': int(seed_n)}, {'op': 'explore', 'n': int(explore_n)},
            {'op': 'expand', 'axis': fam['grow'], 'direction': 1},
            {'op': 'limit_states', 'n_pairs': int(n_pairs),
             **({'modes': json.loads(limit_modes_json)} if limit_modes_json else {})}]
    kwargs = {'material_set': ms, 'field': fld}
    if family == 'round':
        kwargs['space'] = sp
    nm = name or 'solenoid-%s-%s%s' % (family, slug(ms.get('spool', 'pla') + '-' + (ms.get('coat') or 'nocoat')),
                                        '-field' if fld else '')
    _upsert(manager, DesignSpaceDefinition, {
        'name': nm, 'family': 'solenoid-' + family,
        'description': 'Solenoid %s design space, material set %s; %s tier%s.' % (
            family, ms.get('spool'), 'cheap + FEM force' if fld else 'cheap', '' if not limit_modes_json else
            ', limit states for %s' % limit_modes_json),
        'evaluator_ref': '%s:evaluate' % fam['module'], 'evaluator_kwargs_json': json.dumps(kwargs, default=str),
        'axes_json': json.dumps(axes), 'fixed_json': json.dumps(fixed), 'hints_json': json.dumps(hints),
        'plan_json': json.dumps(plan), 'size_key_json': json.dumps(fam['size']), 'tol': 0.02,
        'persist_policy_json': persist_policy_json or '{}', 'provenance': 'mpe-18 ' + DEFINE})
    return {'ok': True, 'definition': nm, 'axes': len(axes), 'plan': plan}


def start_design_space_run(manager, definition='', run_name='', rng_seed='0', persist_policy_json=''):
    """AnalysisDefinition design-space-start: a DesignSpaceRun (pending) + its storage estimate."""
    from simulations.design_space_runner import start_run
    return start_run(manager, definition or '', run_name or '', int(rng_seed or 0),
                     json.loads(persist_policy_json) if persist_policy_json else None)


def step_design_space_run(manager, run='', max_points='25', budget_s='90'):
    """AnalysisDefinition design-space-step: one bounded batch (call again until state is complete)."""
    from simulations.design_space_runner import step_run
    return step_run(manager, run or '', int(max_points or 25), float(budget_s or 90))


def solenoid_limit_states_analysis(manager, design_space='', material_set_json='{}', space_json='{}', seed_n='80',
                                   explore_n='40', n_pairs='8', field='0', family='round', persist_policy_json='{}'):
    """AnalysisDefinition design-space-solenoid-limit-states (one call, for the quick cheap tier): define the
    space, start a run and step it to completion. Same rows as the batched path (DesignSpaceDefinition / Run /
    Point, LimitStateSurface); for the FEM tier use design-space-start + design-space-step in batches."""
    from simulations.design_space_runner import run_to_completion, start_run
    design_space = design_space or ''
    d = define_solenoid_design_space(manager, design_space, family, material_set_json, space_json, seed_n,
                                     explore_n, n_pairs, field, '', persist_policy_json)
    if not d['ok']:
        return d
    s = start_run(manager, d['definition'], '', 0)
    if not s['ok']:
        return s
    r = run_to_completion(manager, s['run'])
    return dict(r, definition=d['definition'])


DEFINE, START, STEP = 'design-space-define-solenoid', 'design-space-start', 'design-space-step'


def _analysis(name, fn, desc, params):
    return {'name': name, 'domain': 'simulations', 'callable_ref': 'simulations.design_space_rows:' + fn,
            'description': desc, 'params_json': json.dumps(params), 'enabled': True, 'is_prior': False,
            'provenance_id': 'mpe-18-design-space-rows',
            'notes': 'Dustin 2026-12-06: everything as Polari rows; persistence chosen per study (deciding points '
                     'by default); bounded batches (no background runner in Polari).'}


_DEFINE_PARAMS = {'name': 'definition name (default from family + material set)',
                  'family': "'round' (F1, axisymmetric) or 'dframe' (F2, all-laminated, planar)",
                  'material_set_json': 'solenoid_viability.MATERIAL_SET_DEFAULT overrides',
                  'space_json': "the family's space overrides (axes: [lo, hi] floats or a list of values)",
                  'seed_n': 'Latin hypercube seed points', 'explore_n': 'exploration points',
                  'n_pairs': 'boundary points per mode', 'field': '1 = include the FEM force tier',
                  'limit_modes_json': 'JSON list of modes to map (default all)',
                  'persist_policy_json': '{"points": "all|deciding|none", "fields": "keep-files|summary|none"}'}
SEED_ANALYSES = [
    _analysis(ANALYSIS, 'solenoid_limit_states_analysis',
              'One call: define a solenoid design space, run it to completion and write its LimitStateSurface rows '
              '(seed, explore, expand, then every failure mode\'s boundary points, normals, masked stretches, '
              'P(fail) surrogate). Quick for the cheap tier; use design-space-start/-step for the FEM tier.',
              dict(_DEFINE_PARAMS, design_space='definition name')),
    _analysis(DEFINE, 'define_solenoid_design_space',
              'A DesignSpaceDefinition row for a solenoid family and material set: axes, hints, evaluator, plan, '
              'persist policy.', _DEFINE_PARAMS),
    _analysis(START, 'start_design_space_run',
              'Start (or resume) a DesignSpaceRun of a definition; returns its storage estimate.',
              {'definition': 'DesignSpaceDefinition name', 'run_name': 'default <definition>--run-<seed>',
               'rng_seed': 'Explorer seed (replay is deterministic given it)',
               'persist_policy_json': 'override of the definition policy'}),
    _analysis(STEP, 'step_design_space_run',
              'One bounded batch of a DesignSpaceRun: replays the plan from its stored points, evaluates up to '
              'max_points new ones (or budget_s seconds) and saves each as it goes. Call until state = complete.',
              {'run': 'DesignSpaceRun name', 'max_points': 'new points per batch (default 25)',
               'budget_s': 'wall seconds per batch (default 90, under the 120 s lease TTL)'}),
]


def _solution(analysis_name, params, description):
    """DirectInvocation -> AnalysisCall -> ReturnValue (the mech_analysis_seed pattern)."""
    from polariNoCode import graph_builder as gb
    name = 'run-' + analysis_name
    graph = gb.solution(
        name, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'))
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph), 'category': '',
            'contract_json': json.dumps({'description': description,
                                         'inputs': [{'name': p, 'required': False, 'description': m}
                                                    for p, m in params.items()],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                         'executionRights': 'invoker'})}


def design_space_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from simulations.design_space_definition import DesignSpaceDefinition
    from simulations.design_space_point import DesignSpacePoint
    from simulations.design_space_run import DesignSpaceRun
    from simulations.limit_state_surface import LimitStateSurface
    sols = [_solution(a['name'], json.loads(a['params_json']), a['description']) for a in SEED_ANALYSES]
    return [('DesignSpaceDefinition', DesignSpaceDefinition, []), ('DesignSpaceRun', DesignSpaceRun, []),
            ('DesignSpacePoint', DesignSpacePoint, []), ('LimitStateSurface', LimitStateSurface, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, sols)]
