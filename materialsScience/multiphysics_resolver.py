"""
@module materialsScience.multiphysics_resolver

mpe-1 (MULTIPHYSICS_ENGINE_PLAN.md §2.4-2.5): the resolver and the dimension-neutral study keys.

A study (FEMModelDefinition) that names its PHYSICS and DIMENSION instead of a template is resolved to the cheapest live
cell of the coverage grid (multiphysics_coverage): runnable through ENGINE_REGISTRY, its capability requirements met,
able to solve the study's linearity and time mode. Cheapest = lowest tier (T0 < T1 < T2 < T3), then cost class, then
name. Tier X (cross-check solvers) is never picked unless asked for. When no cell qualifies the refusal NAMES THE GAP
the grid records: planned (and the slice), gap, not meaningful (and why), needs a capability (and the suggestion),
catalog-only (and which module's analyses run it instead).

Study keys (additive, inside the existing JSON sections; a row that has `physics_ref` is untouched and runs as before):
    domain_json.physics      PhysicsInterface name
    domain_json.dimension    one of DIMENSIONS
    domain_json.reduction    {"axis": {"point": [..3], "direction": [..3]}} for 2d-axisymmetric,
                             {"plane": {"point": [..3], "normal": [..3]}} for 2d-planar (optional),
                             {"thickness_m": t} for 2d-plate
    domain_json.geometry_ref a part / CAD shape / primitive set (optional until the reducer, mpe-4)
    domain_json.linearity    optional: what the study needs (default linear)
    domain_json.time_mode    optional: static / transient / frequency (default static)
    domain_json.<region>     named regions; materials / BCs / sources refer to region names (§2.5)
    mesh_json.mesher         structured | skfem | gmsh (optional)
Switching dimension = changing domain_json.dimension; the resolver finds the cell for the new one or names the gap.
"""
import json

from materialsScience import multiphysics_coverage as mc
from materialsScience.physics_interface import DIMENSIONS, LINEARITY, TIME_MODES, TIERS

TIER_RANK = {'T0': 0, 'T1': 1, 'T2': 2, 'T3': 3}
COST_RANK = {'cheap': 0, 'moderate': 1, 'expensive': 2}
MESHERS = ('structured', 'skfem', 'gmsh')
#: which cell linearity can solve which study need (a nonlinear cell solves the linear case; not the reverse)
SOLVES = {'linear': {'linear', 'nonlinear-material', 'nonlinear-geometric'},
          'nonlinear-material': {'nonlinear-material'},
          'nonlinear-geometric': {'nonlinear-geometric'}}


def _loads(text, default):
    try:
        v = json.loads(text) if isinstance(text, str) else text
    except (TypeError, ValueError):
        return default
    return default if v is None else v


def study_keys(model):
    """The dimension-neutral keys of a study row (empty strings where absent)."""
    domain = _loads(getattr(model, 'domain_json', '') or '{}', {})
    mesh = _loads(getattr(model, 'mesh_json', '') or '{}', {})
    domain = domain if isinstance(domain, dict) else {}
    mesh = mesh if isinstance(mesh, dict) else {}
    return {'physics': domain.get('physics', '') or '', 'dimension': domain.get('dimension', '') or '',
            'reduction': domain.get('reduction') or {}, 'geometry_ref': domain.get('geometry_ref', '') or '',
            'linearity': domain.get('linearity', '') or 'linear', 'time_mode': domain.get('time_mode', '') or 'static',
            'mesher': mesh.get('mesher', '') or ''}


def _vec3(v):
    return isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)


def study_problems(model):
    """Configuration problems of the dimension-neutral keys, in words ([] = fine, or the row does not use them)."""
    k = study_keys(model)
    out = []
    if not (k['physics'] or k['dimension']):
        return out
    if not k['physics']:
        out.append('domain.dimension is set but domain.physics is not: name the PhysicsInterface')
    if k['dimension'] not in DIMENSIONS:
        out.append('domain.dimension %r is not one of %s' % (k['dimension'], ', '.join(DIMENSIONS)))
    if k['linearity'] not in LINEARITY:
        out.append('domain.linearity %r is not one of %s' % (k['linearity'], ', '.join(LINEARITY)))
    if k['time_mode'] not in TIME_MODES:
        out.append('domain.time_mode %r is not one of %s' % (k['time_mode'], ', '.join(TIME_MODES)))
    if k['mesher'] and k['mesher'] not in MESHERS:
        out.append('mesh.mesher %r is not one of %s' % (k['mesher'], ', '.join(MESHERS)))
    red = k['reduction'] if isinstance(k['reduction'], dict) else None
    if red is None:
        out.append('domain.reduction must be an object')
        red = {}
    if k['dimension'] == '2d-axisymmetric':
        axis = red.get('axis') or {}
        if not (_vec3(axis.get('point')) and _vec3(axis.get('direction'))
                and any(abs(x) > 0 for x in axis.get('direction'))):
            out.append('2d-axisymmetric needs domain.reduction.axis = {point: [x,y,z], direction: [x,y,z] (non-zero)}')
    elif k['dimension'] == '2d-plate':
        t = red.get('thickness_m')
        if not (isinstance(t, (int, float)) and t > 0):
            out.append('2d-plate needs domain.reduction.thickness_m > 0')
    elif k['dimension'] == '2d-planar' and red.get('plane') is not None:
        plane = red['plane'] or {}
        if not (_vec3(plane.get('point')) and _vec3(plane.get('normal'))):
            out.append('domain.reduction.plane needs point and normal, each [x,y,z]')
    elif red and k['dimension'] in ('analytic', 'lumped', '1d', '3d') and set(red) & {'axis', 'thickness_m'}:
        out.append('a %s study takes no axis/thickness reduction (that belongs to 2d-axisymmetric / 2d-plate)'
                   % k['dimension'])
    return out


def _refusal(physics, dimension, cell, considered, why):
    out = {'ok': False, 'physics': physics, 'dimension': dimension, 'state': (cell or {}).get('state', ''),
           'error': '%s x %s: %s' % (physics, dimension, why), 'considered': considered}
    if cell:
        out.update(planned=cell.get('planned', ''), gap=cell.get('gap', ''), assumption=cell.get('assumption', ''))
    return out


def fits_study(model, template):
    """'' when the study fills every required parameter of the cell's schema, else the reason in words. Analytic cells
    of one physics answer different questions (a long solenoid, a single loop): the study's filled inputs say which."""
    from materialsScience.component_binding import _section_value
    schema = _loads(getattr(template, 'parameter_schema_json', '') or '[]', [])
    if not schema:
        return 'declares no study parameters yet (run it by its registry key with explicit inputs)'
    paths = _loads(getattr(template, 'section_map_json', '') or '{}', {})
    missing = [e['key'] for e in schema if e.get('required') and e.get('default') is None
               and not _section_value(model, paths.get(e['key'], ''))[0]]
    return ('the study does not fill: ' + ', '.join('%s (%s)' % (k, paths.get(k, '?')) for k in missing)) if missing else ''


def resolve(manager, physics, dimension, linearity='linear', time_mode='static', allow_cross_check=False,
            exclude=(), capability_fn=None, registry=None, fits=None):
    """The cheapest live cell for (physics, dimension). -> {ok, template, engine_key, tier, assumption, considered}
    or a refusal {ok: False, error (names the gap), state, planned, gap, considered}."""
    linearity, time_mode = linearity or 'linear', time_mode or 'static'
    if dimension not in DIMENSIONS:
        return _refusal(physics, dimension, None, [], 'unknown dimension (one of %s)' % ', '.join(DIMENSIONS))
    if linearity not in SOLVES or time_mode not in TIME_MODES:
        return _refusal(physics, dimension, None, [], 'unknown linearity %r or time mode %r' % (linearity, time_mode))
    grid = mc.coverage(manager, physics=physics, capability_fn=capability_fn, registry=registry)
    if not grid.get('ok'):
        return _refusal(physics, dimension, None, [], grid.get('error', 'no coverage grid'))
    cell = grid['rows'][0]['cells'][dimension]
    templates = {getattr(t, 'name', ''): t for t in mc._rows(manager, 'EngineModelTemplate')}
    considered, live = [], []
    for impl in cell['implementations']:
        reason = ''
        if impl['template'] in exclude:
            reason = 'excluded by the caller'
        elif impl['tier'] == 'X' and not allow_cross_check:
            reason = 'tier X is a cross-check solver, not picked unless asked'
        elif impl['execution'] != 'runnable':
            reason = 'catalog-only: runs through its own module (%s), no registry adapter' % impl['implementation_ref']
        elif not impl['available']:
            reason = 'needs %s' % ', '.join(impl['missing'])
        elif impl['linearity'] not in SOLVES[linearity]:
            reason = 'is %s; the study needs %s' % (impl['linearity'] or 'untagged', linearity)
        elif impl['time_mode'] != time_mode:
            reason = 'is %s; the study is %s' % (impl['time_mode'] or 'untagged', time_mode)
        elif fits is not None:
            reason = fits(templates.get(impl['template']))
        considered.append({'template': impl['template'], 'tier': impl['tier'], 'engine_key': impl['engine_key'],
                           'picked': False, 'reason': reason or 'qualifies'})
        if not reason:
            live.append(impl)
    if live:
        live.sort(key=lambda i: (TIER_RANK.get(i['tier'], len(TIERS)),
                                 COST_RANK.get(getattr(templates.get(i['template']), 'cost_class', ''), 9),
                                 i['template']))
        pick = live[0]
        for c in considered:
            if c['template'] == pick['template']:
                c['picked'], c['reason'] = True, 'cheapest qualifying cell'
        return {'ok': True, 'physics': physics, 'dimension': dimension, 'template': pick['template'],
                'engine_key': pick['engine_key'], 'tier': pick['tier'], 'assumption': cell['assumption'],
                'reference_check': pick['reference_check'], 'considered': considered}
    state = cell['state']
    if state == 'not-meaningful':
        why = 'not meaningful for this physics (its PhysicsInterface says so)'
    elif state == 'planned':
        why = 'no cell yet; planned in %s' % cell['planned']
    elif state == 'gap':
        why = 'no cell; gap%s' % (': %s' % cell['gap'] if cell['gap'] else ' (no plan names it yet)')
    elif state == 'undeclared':
        why = 'the PhysicsInterface does not declare this dimension'
    elif not considered:
        why = 'no cell'
    else:
        why = 'no qualifying cell: ' + '; '.join('%s %s' % (c['template'], c['reason']) for c in considered)
        sugg = [s for i in cell['implementations'] for s in i.get('suggestions') or []]
        if sugg:
            out = _refusal(physics, dimension, cell, considered, why)
            out['suggestions'] = sugg
            return out
    return _refusal(physics, dimension, cell, considered, why)


def resolve_for_model(manager, model, **kw):
    """Resolve a study row: its problems refuse first, then the resolver runs on its physics and dimension."""
    problems = study_problems(model)
    k = study_keys(model)
    if problems:
        return {'ok': False, 'error': 'study configuration invalid: ' + '; '.join(problems), 'problems': problems}
    if not k['physics']:
        return {'ok': False, 'error': "the study names neither physics_ref nor domain.physics + domain.dimension"}
    return resolve(manager, k['physics'], k['dimension'], k['linearity'], k['time_mode'],
                   fits=lambda t: fits_study(model, t), **kw)


class StudyView(object):
    """A study row seen with the resolved template as its physics_ref (for validate_model / resolve_model); every
    other attribute is the row's own. Results are persisted on the row itself, never on the view."""

    def __init__(self, row, template_name):
        self._row, self.physics_ref = row, template_name

    def __getattr__(self, name):
        return getattr(self._row, name)


def resolve_analysis(manager, physics='', dimension='', linearity='linear', time_mode='static', probe_workers='1'):
    """AnalysisDefinition entry point (msci-multiphysics-resolve): which cell would run (physics, dimension), or the
    named gap."""
    cap = None
    if str(probe_workers) == '0':
        def cap(req):
            if str(req).split('.')[0] in ('always', 'fem'):
                return mc.default_capability(req)
            return False, {'available': False, 'note': 'not probed (probe_workers=0)'}
    return resolve(manager, physics, dimension, linearity, time_mode, capability_fn=cap)
