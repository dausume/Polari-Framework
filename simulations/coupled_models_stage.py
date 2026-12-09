"""
@module simulations.coupled_models_stage

mpe-6: the `coupledModels` stage kind (MULTIPHYSICS_ENGINE_PLAN.md §2.6, D-mpe-4) — two or more studies iterated to a
stated tolerance through materialsScience.coupled_models, reshaped into the same run_stage_search report contract as
engineModel, so the Search-for-a-solution UI renders it unchanged.

Stage shape (stages_json entry):
    {"key": "self-heat", "kind": "coupledModels", "intent": "validate",
     "coupling": {models, transfers, converge}}            (coupled_models module docstring)

Derived values = the monitored results (`<model>.<result>`) plus `__iterations`. The gate reads the PERSISTED rows:
complete when every model's last result carries `__coupled` {stage: this key, converged: true}.
"""
import json
from typing import Dict


def _empty():
    return {'achieved': False, 'winner': None, 'winners': [], 'searchComplete': True, 'exhausted': False,
            'totalCandidates': 1, 'attempted': 0, 'advancedThisCall': 0, 'attempts': [],
            'backend': 'coupledModels', 'warnings': [], 'parallelHint': None, 'workerSplit': None, 'error': None}


def run_coupled_models_stage(manager, msim_name: str, stage: Dict, body: Dict, msim=None) -> Dict:
    from materialsScience.coupled_models import run_coupled
    from simulations.engine_model_stage import build_stage_context
    spec = stage.get('coupling') or {}
    if not spec:
        return {**_empty(), 'error': 'Stage "%s" declares no coupling.' % stage.get('key')}
    stage_context = dict(body.get('stageContext') or {})
    if msim is not None:
        stage_context.update(build_stage_context(manager, msim, stage.get('key', '')))
    rep = run_coupled(manager, spec, stage_key=stage.get('key', ''), stage_context=stage_context or None)
    derived = dict(rep.get('monitored') or {})
    derived['__iterations'] = rep.get('iterations')
    attempt = {'run': '+'.join(spec.get('models') or []), 'candidate': {'models': spec.get('models')},
               'stepped': rep.get('iterations') or 0, 'complete': bool(rep.get('ok')),
               'reason': ('converged in %d sweeps' % rep['iterations']) if rep.get('ok') else rep.get('error', ''),
               'derivedValues': derived, 'error': None if rep.get('ok') else rep.get('error')}
    summary = {k: rep.get(k) for k in ('converged', 'iterations', 'history', 'changeRatio', 'persisted',
                                       'fieldResults') if k in rep}
    if rep.get('ok'):
        return {**_empty(), 'achieved': True, 'winner': attempt, 'winners': [attempt], 'attempted': 1,
                'advancedThisCall': 1, 'attempts': [attempt], 'coupledModels': summary}
    return {**_empty(), 'attempted': 1, 'advancedThisCall': 1, 'exhausted': True, 'attempts': [attempt],
            'coupledModels': summary, 'failReason': (stage.get('gate') or {}).get('failReason')}


def evaluate_coupled_models_gate(manager, stage: Dict) -> Dict:
    from materialsScience.model_execution import find_model
    key = stage.get('key', '')
    models = (stage.get('coupling') or {}).get('models') or []
    derived = {}
    for name in models:
        row, _cls = find_model(manager, name)
        if row is None:
            return {'complete': False, 'reason': "study '%s' not found" % name, 'derivedValues': None, 'error': None}
        try:
            last = json.loads(getattr(row, 'last_result_json', '') or '{}')
        except (TypeError, ValueError):
            last = {}
        mark = last.get('__coupled') or {}
        if not (mark.get('stage') == key and mark.get('converged')):
            return {'complete': False, 'hasGate': False,
                    'reason': "study '%s' has no converged result from coupled stage '%s' — run the stage" % (name, key),
                    'derivedValues': None, 'error': None}
        for k, v in last.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                derived['%s.%s' % (name, k)] = v
    return {'complete': True, 'hasGate': False, 'reason': 'every study holds the converged coupled result',
            'derivedValues': derived, 'error': None}
