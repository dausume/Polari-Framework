"""
@module materialsScience.model_execution

Execution for FEM/DFT model definitions: capability-gate → resolve
bindings → run the registry engine → persist the result ON the model
row (object coherence — the same idiom execute_scale_definition uses
for EngineComputation rows).

Capability gating happens BEFORE the engine call so expensive-but-
unavailable calculations (dft-total-energy without a WITH_QE worker)
refuse cheaply, passing the capability layer's own suggestions through.
"""

import json
from datetime import datetime, timezone
from typing import Dict

from materialsScience.component_binding import (
    find_row, find_template, resolve_model, validate_model,
)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def find_model(manager, name):
    """A model definition by name, whichever specialized class holds it.
    Returns (row, class_name) or (None, '')."""
    for class_name in ('FEMModelDefinition', 'DFTModelDefinition',
                       'MDModelDefinition', 'MesoModelDefinition',
                       'MultibodyModelDefinition'):
        row = find_row(manager, class_name, name)
        if row is not None:
            return row, class_name
    return None, ''


def _extra_roots():
    from materialsScience.multiphysics_coverage import EXTRA_ROOTS
    return EXTRA_ROOTS


def check_capability_requirements(template) -> Dict:
    """Map the template's dotted capability requirements onto the
    engines' honest capability() reports. Never raises."""
    try:
        requirements = json.loads(
            getattr(template, 'capability_requirements_json', '') or '[]')
    except (TypeError, ValueError):
        requirements = []
    missing = []
    suggestions = []
    from materialsScience.engines import (dft_engine, fem_engine,
                                          lattice_dynamics_engine,
                                          md_engine, meso_engine,
                                          mujoco_engine)
    caps = {'fem': fem_engine.capability(), 'dft': dft_engine.capability(),
            'md': md_engine.capability(),
            'meso': meso_engine.capability(),
            'ssp': lattice_dynamics_engine.capability(),
            'multibody': mujoco_engine.capability()}
    for req in requirements:
        parts = str(req).split('.')
        node = caps.get(parts[0])
        if node is None and parts[0] in _extra_roots():
            # mpe-1: the multiphysics cells' roots (always, ngspice, kwant,
            # darcy), probed by the same function the coverage grid uses.
            from materialsScience.multiphysics_coverage import \
                default_capability
            ok, detail = default_capability(req)
            if not ok:
                missing.append({'requirement': req, 'detail': detail})
                sugg = (detail or {}).get('suggestion') \
                    if isinstance(detail, dict) else None
                if sugg:
                    suggestions.append(sugg)
            continue
        if node is None:
            missing.append({'requirement': req,
                            'error': f"unknown capability root "
                                     f"'{parts[0]}'"})
            continue
        for part in parts[1:]:
            node = (node or {}).get(part)
        available = (node or {}).get('available') \
            if isinstance(node, dict) else None
        if not available:
            missing.append({'requirement': req,
                            'detail': node if isinstance(node, dict)
                            else caps.get(parts[0])})
            layer = caps.get(parts[0]) or {}
            for s in ([layer.get('suggestion')] if layer.get('suggestion')
                      else []) + (layer.get('suggestions') or []):
                if s:
                    suggestions.append(s)
    return {'ok': not missing, 'missing': missing,
            'suggestions': suggestions}


def execute_model(manager, name, stage_context=None) -> Dict:
    """Execute a model definition end to end. Returns
    {'ok', 'model', 'modelClass', 'template', 'engine', 'inputs',
     'resolved', 'result'|'error'+'suggestion(s)', 'executedAt',
     'persisted'}.

    xsim-2: model executes count as sims under the strict single-writer
    policy — a standalone call takes a short lease through the gate;
    stage machinery / scale executes ride the ambient (or
    stage-context-carried) run context as tied children."""
    from simulationLocks.gate import simulation_gate
    from simulationLocks.run_context import from_stage_context
    with simulation_gate(manager, 'model', name,
                         run_context=from_stage_context(stage_context)
                         ) as slot:
        if not slot['ok']:
            return {'ok': False, 'model': name, 'queued': True,
                    'error': slot.get('error'),
                    'position': slot.get('position'),
                    'suggestion': slot.get('suggestion')}
        return _execute_model_body(manager, name, stage_context)


def prepare_model(manager, name, stage_context=None) -> Dict:
    """Everything before the engine call: find the row, resolve its cell
    (mpe-1), validate, gate on capability, resolve the inputs. Returns a
    refusal (the exact dict execute_model returns for it) or
    {'ok': True, 'name', 'row', 'modelClass', 'study', 'template', 'templateRef',
     'engine', 'runner', 'inputs', 'resolution', 'picked'}. mpe-6: the
    coupledModels stage prepares each study once and then calls `runner`
    with transferred inputs, never mutating the rows."""
    model, model_class = find_model(manager, name)
    if model is None:
        return {'ok': False, 'model': name,
                'error': f"no FEMModelDefinition or DFTModelDefinition "
                         f"named '{name}'"}
    if not getattr(model, 'enabled', True):
        return {'ok': False, 'model': name,
                'error': f"'{name}' is disabled (enabled=False is a "
                         'knob on the row)'}
    template_ref = (getattr(model, 'physics_ref', '')
                    or getattr(model, 'calculation_ref', ''))
    # mpe-1: a study that names domain.physics + domain.dimension instead
    # of a template is resolved to the cheapest live cell (or refuses,
    # naming the gap). A row with physics_ref never enters this branch.
    picked, study = None, model
    if not template_ref and model_class == 'FEMModelDefinition':
        from materialsScience.multiphysics_resolver import (
            StudyView, resolve_for_model)
        picked = resolve_for_model(manager, model)
        if not picked.get('ok'):
            return {'ok': False, 'model': name,
                    'error': picked.get('error', 'no cell resolved'),
                    'resolver': picked}
        template_ref = picked['template']
        study = StudyView(model, template_ref)
    template = find_template(manager, template_ref)
    if template is None:
        return {'ok': False, 'model': name,
                'error': f"template '{template_ref}' not found"}

    # Configuration errors refuse before any engine work.
    verdict = validate_model(manager, study)
    config_errors = [f for f in verdict['findings']
                     if f['level'] == 'error']
    if config_errors:
        return {'ok': False, 'model': name, 'template': template_ref,
                'error': 'model configuration invalid',
                'findings': config_errors,
                'suggestions': verdict['suggestions']}

    # Capability gate BEFORE resolving/solving.
    cap = check_capability_requirements(template)
    if not cap['ok']:
        return {'ok': False, 'model': name, 'template': template_ref,
                'engine': getattr(template, 'engine_key', ''),
                'error': 'required capability layer unavailable',
                'missing': cap['missing'],
                'suggestions': cap['suggestions']}

    resolution = resolve_model(manager, study, stage_context)
    if not resolution['ok']:
        return {'ok': False, 'model': name, 'template': template_ref,
                'engine': getattr(template, 'engine_key', ''),
                'error': 'binding resolution refused',
                'refusals': resolution['refusals'],
                'resolved': resolution['resolved']}

    from materialsScience.scale_execution import (
        ENGINE_REGISTRY, _resolve_structure_input,
    )
    engine_key = getattr(template, 'engine_key', '')
    runner = ENGINE_REGISTRY.get(engine_key)
    if runner is None:
        return {'ok': False, 'model': name, 'template': template_ref,
                'engine': engine_key,
                'error': f"engine '{engine_key}' not in ENGINE_REGISTRY",
                'suggestion': {'evidence': sorted(ENGINE_REGISTRY)}}
    inputs, refusal = _resolve_structure_input(
        manager, engine_key, resolution['inputs'])
    if refusal is not None:
        return {'ok': False, 'model': name, 'template': template_ref,
                'engine': engine_key, **{
                    k: v for k, v in refusal.items() if k != 'ok'}}
    return {'ok': True, 'name': name, 'row': model, 'modelClass': model_class,
            'study': study, 'template': template, 'templateRef': template_ref,
            'engine': engine_key, 'runner': runner, 'inputs': inputs,
            'resolution': resolution, 'picked': picked}


def _execute_model_body(manager, name, stage_context=None) -> Dict:
    prep = prepare_model(manager, name, stage_context)
    if not prep['ok']:
        return prep
    model, model_class = prep['row'], prep['modelClass']
    template_ref, engine_key = prep['templateRef'], prep['engine']
    runner, inputs, picked = prep['runner'], prep['inputs'], prep['picked']
    resolution = prep['resolution']
    try:
        result = runner(inputs)
    except Exception as e:                       # engine crash =
        result = {'ok': False, 'error': str(e)}  # honest refusal
    report = {'ok': bool(result.get('ok')), 'model': name,
              'modelClass': model_class, 'template': template_ref,
              'engine': engine_key,
              'inputs': resolution['inputs'],
              'resolved': resolution['resolved']}
    if picked is not None:
        report['resolver'] = picked
    if result.get('ok'):
        payload = {k: v for k, v in result.items() if k != 'ok'}
        report['result'] = payload
        model.last_result_json = json.dumps(payload)
        model.last_executed_at = _now()
        report['executedAt'] = model.last_executed_at
        try:
            manager.db.saveInstanceInDB(model)
            report['persisted'] = True
        except Exception:
            report['persisted'] = False
        # mpe-2: a run that returned a field leaves a FieldResultSet (VTU +
        # manifest) named after the study; a failed export is reported, never
        # a failed run.
        try:
            from materialsScience.field_results import persist_from_run
            from materialsScience.multiphysics_resolver import study_keys
            field_result = persist_from_run(
                manager, name, engine_key, payload, picked=picked,
                reduction=study_keys(model)['reduction'])
        except Exception as e:                   # noqa: BLE001
            field_result = {'ok': False, 'error': str(e)}
        if field_result is not None:
            report['fieldResult'] = field_result
    else:
        report['error'] = result.get('error', 'engine refused')
        for k in ('suggestion', 'suggestions'):
            if k in result:
                report[k] = result[k]
    return report
