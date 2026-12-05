"""
@module materialsScience.multiphysics_coverage

mpe-0 (MULTIPHYSICS_ENGINE_PLAN.md §2.4): the coverage grid — every PhysicsInterface x every dimension, built from
rows (PhysicsInterface + tagged EngineModelTemplate), each cell with a state and its evidence:

  runnable         an implementing template has an ENGINE_REGISTRY key and its capability is live
  catalog-only     the engine exists and its capability is live, but no registry adapter yet (mpe-1)
  needs-capability implementations exist but none is reachable now (worker down, binary missing) — with suggestions
  planned          no implementation; the interface names the slice that adds one
  gap              no implementation and nothing planned; the interface names the gap
  not-meaningful   the dimension does not apply to this physics
  undeclared       the interface did not say (a data problem, listed in `problems`)

Pure function over the manager's object tables; never raises. `capability_fn(requirement) -> (ok, detail)` can be
injected (selftests); the default asks the engines' own capability() reports.
"""

import json

from materialsScience.physics_interface import DIMENSIONS, TIERS, interface_problems, template_cell_problems

STATES = ('runnable', 'catalog-only', 'needs-capability', 'planned', 'gap', 'not-meaningful', 'undeclared')


def _rows(manager, class_name):
    table = (getattr(manager, 'objectTables', None) or {}).get(class_name) or {}
    return list(table.values()) if isinstance(table, dict) else list(table)


def _loads(text, default):
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


#: capability roots probed here, beyond model_execution's (fem, dft, md, meso, ssp)
EXTRA_ROOTS = ('always', 'ngspice', 'kwant', 'darcy')


def default_capability(requirement):
    """One dotted requirement -> (available, detail). Roots beyond model_execution's: EXTRA_ROOTS."""
    root = str(requirement).split('.')[0]
    try:
        if root == 'always':
            return True, {'available': True}
        if root == 'ngspice':
            if str(requirement) == 'ngspice.cntfet-ladder':   # computelod/cntfet: worker URL, local binary or image
                from cntfet.custom.cnt_osdi import find_ngspice
                path, why = find_ngspice()
                return bool(path), {'available': bool(path), 'path': path or '',
                                    'suggestion': None if path else {'knob': 'CNTFET_ENGINES_URL or a local ngspice',
                                                                     'why': str(why)}}
            from electrodevice.custom.ngspice_shared import capability   # executable OR shared library
            cap = capability()
            return bool(cap.get('available')), cap
        if root == 'kwant':
            from cntfet.custom.cnt_kwant import find_kwant_python
            found = find_kwant_python()
            return bool(found), {'available': bool(found), 'python': found or '',
                                 'suggestion': None if found else {'knob': 'kwant venv / worker (CNT_FET plan F3)'}}
        if root == 'darcy':
            from materialsScience.engines.darcy_engine import capability
            cap = capability()
            return bool(cap.get('available', cap.get('ok'))), cap
        from types import SimpleNamespace
        from materialsScience.model_execution import check_capability_requirements
        verdict = check_capability_requirements(
            SimpleNamespace(capability_requirements_json=json.dumps([requirement])))
        return bool(verdict.get('ok')), verdict
    except Exception as exc:  # an engine's own report failing is itself the evidence
        return False, {'available': False, 'error': '%s: %s' % (type(exc).__name__, exc)}


def _registry_keys():
    try:
        from materialsScience.scale_execution import ENGINE_REGISTRY
        return set(ENGINE_REGISTRY)
    except Exception:
        return set()


def _implementation(template, registry, capability_fn, cache):
    reqs = _loads(getattr(template, 'capability_requirements_json', ''), [])
    missing, details = [], {}
    for req in reqs:
        if req not in cache:
            cache[req] = capability_fn(req)
        ok, detail = cache[req]
        details[req] = detail
        if not ok:
            missing.append(req)
    engine_key = getattr(template, 'engine_key', '') or ''
    runnable = bool(engine_key) and engine_key in registry
    return {
        'template': getattr(template, 'name', ''), 'display_name': getattr(template, 'display_name', ''),
        'tier': getattr(template, 'tier', ''), 'linearity': getattr(template, 'linearity', ''),
        'time_mode': getattr(template, 'time_mode', ''), 'engine_key': engine_key,
        'implementation_ref': getattr(template, 'implementation_ref', '') or '',
        'reference_check': _loads(getattr(template, 'reference_check_json', ''), {}),
        'available': not missing, 'missing': missing,
        'execution': 'runnable' if runnable else 'catalog-only',
        'suggestions': [d.get('suggestion') for d in details.values()
                        if isinstance(d, dict) and d.get('suggestion')],
    }


def coverage(manager, physics='', capability_fn=None, registry=None):
    """The grid. Returns {ok, dimensions, tiers, rows:[{physics, display_name, cells:{dim: cell}}], summary, problems}."""
    capability_fn = capability_fn or default_capability
    registry = _registry_keys() if registry is None else set(registry)
    interfaces = [r for r in _rows(manager, 'PhysicsInterface') if getattr(r, 'enabled', True)]
    if physics:
        interfaces = [r for r in interfaces if getattr(r, 'name', '') == physics]
        if not interfaces:
            return {'ok': False, 'error': 'no enabled PhysicsInterface named %r' % physics}
    names = {getattr(r, 'name', '') for r in _rows(manager, 'PhysicsInterface')}
    templates = [t for t in _rows(manager, 'EngineModelTemplate')
                 if getattr(t, 'physics_interface', '') and getattr(t, 'enabled', True)]
    problems = []
    for t in templates:
        for p in template_cell_problems(t, names):
            problems.append('template %s: %s' % (getattr(t, 'name', '?'), p))
    cache, rows, summary = {}, [], {s: 0 for s in STATES}
    for iface in sorted(interfaces, key=lambda r: getattr(r, 'name', '')):
        name = getattr(iface, 'name', '')
        for p in interface_problems(iface):
            problems.append('physics %s: %s' % (name, p))
        dims = _loads(getattr(iface, 'dimensions_json', ''), {})
        cells = {}
        for dim in DIMENSIONS:
            impls = [_implementation(t, registry, capability_fn, cache) for t in templates
                     if t.physics_interface == name and getattr(t, 'dimension', '') == dim]
            impls.sort(key=lambda i: (TIERS.index(i['tier']) if i['tier'] in TIERS else len(TIERS), i['template']))
            entry = dims.get(dim)
            if impls:
                live = [i for i in impls if i['available']]
                if any(i['execution'] == 'runnable' for i in live):
                    state = 'runnable'
                elif live:
                    state = 'catalog-only'
                else:
                    state = 'needs-capability'
                if entry is not None and not entry.get('meaningful'):
                    problems.append('physics %s: %s declared not meaningful but has implementations' % (name, dim))
            elif entry is None:
                state = 'undeclared'
            elif not entry.get('meaningful'):
                state = 'not-meaningful'
            elif entry.get('planned'):
                state = 'planned'
            else:
                state = 'gap'
            summary[state] += 1
            cells[dim] = {'state': state, 'assumption': (entry or {}).get('assumption', ''),
                          'planned': (entry or {}).get('planned', ''), 'gap': (entry or {}).get('gap', ''),
                          'implementations': impls}
        rows.append({'physics': name, 'display_name': getattr(iface, 'display_name', ''),
                     'lumped_equivalent': getattr(iface, 'lumped_equivalent', ''), 'cells': cells})
    return {'ok': True, 'dimensions': list(DIMENSIONS), 'tiers': list(TIERS), 'states': list(STATES),
            'rows': rows, 'summary': summary, 'problems': problems}


def coverage_analysis(manager, physics='', probe_workers='1'):
    """AnalysisDefinition entry point (msci-multiphysics-coverage). probe_workers='0' skips live worker/binary probes
    and reports those requirements as unprobed (unavailable), for a fast offline look."""
    if str(probe_workers) == '0':
        def capability_fn(req):
            if str(req).split('.')[0] in ('always', 'fem'):
                return default_capability(req)
            return False, {'available': False, 'note': 'not probed (probe_workers=0)'}
        return coverage(manager, physics=physics, capability_fn=capability_fn)
    return coverage(manager, physics=physics)
