"""
@module magnetics.custom.magnetics_read

The /api/magnetics/* reads as analysis entry points (`fn(manager, **params) -> dict`), so pages and solutions reach
them through seeded AnalysisDefinition + SolutionDefinition rows (magnetics_read_seed) instead of the door. Each
function answers exactly the payload its door handler answered; a refusal is `ok: False` with `http_status`, the status
the door would have set (400 / 404 / 409). Backend-first (Dustin 2026-12-09); the door (magnet_api) was retired
2026-12-10 once MagneticsService read these solutions (frontend regression: scripts/test-door-retirement.ts).

@consumers magnetics.magnetics_read_seed (analyses / solutions)
"""
from magnetics.custom.magnet_analysis import (
    _named, _rows, composite_predict, gates_for, laddered_answer, viability_matrix,
)


def _status(out, status):
    """A refusal carries the door's HTTP status; an answer is left as it is."""
    if not out.get('ok'):
        out = dict(out, http_status=status)
    return out


def catalog(manager, **_):
    rows = []
    for opt in _rows(manager, 'MagneticMaterialOption'):
        gates = gates_for(manager, opt)
        rows.append({
            'name': getattr(opt, 'name', ''),
            'displayName': getattr(opt, 'display_name', ''),
            'family': getattr(opt, 'family', ''),
            'itemRef': getattr(opt, 'item_ref', ''),
            'msciMaterialRef': getattr(opt, 'msci_material_ref', ''),
            'forms': getattr(opt, 'forms_json', '[]'),
            'properties': getattr(opt, 'properties_json', '{}'),
            'referenceOnly': getattr(opt, 'is_reference_only', False),
            'notes': getattr(opt, 'notes', ''),
            **gates})
    rows.sort(key=lambda r: (r['family'], r['name']))
    return {'ok': True, 'options': rows, 'count': len(rows)}


def roles(manager, **_):
    rows = [{'name': getattr(role, 'name', ''),
             'displayName': getattr(role, 'display_name', ''),
             'description': getattr(role, 'description', ''),
             'predicates': getattr(role, 'predicates_json', '{}'),
             'applicableForms': getattr(role, 'applicable_forms_json', '[]'),
             'honestyNote': getattr(role, 'honesty_note', '')}
            for role in _rows(manager, 'MaterialUseRole')]
    return {'ok': True, 'roles': rows, 'count': len(rows)}


def viability(manager, option='', **_):
    opt = _named(manager, 'MagneticMaterialOption', option)
    if opt is None:
        return {'ok': False, 'refusal': f'no MagneticMaterialOption named "{option}"', 'http_status': 404}
    from magnetics.custom.magnet_analysis import role_viability
    verdicts = [role_viability(manager, opt, role) for role in _rows(manager, 'MaterialUseRole')]
    return {'ok': True, 'option': option, 'gates': gates_for(manager, opt), 'roles': verdicts}


def search(manager, role='', form='', **_):
    return _status(viability_matrix(manager, role_name=role or '', form=form or ''), 404)


def powders(manager, **_):
    rows = [{'name': getattr(p, 'name', ''),
             'displayName': getattr(p, 'display_name', ''),
             'isTheoretical': getattr(p, 'is_theoretical', False),
             'itemRef': getattr(p, 'item_ref', ''),
             'muI': getattr(p, 'mu_i', None),
             'bSatT': getattr(p, 'b_sat_t', None),
             'hCkAm': getattr(p, 'h_c_ka_m', None),
             'bRT': getattr(p, 'b_r_t', None),
             'densityKgM3': getattr(p, 'density_kg_m3', None),
             'sigmaSM': getattr(p, 'sigma_s_m', None),
             'provenance': getattr(p, 'property_provenance', ''),
             'notes': getattr(p, 'notes', '')}
            for p in _rows(manager, 'MagneticPowderDefinition')]
    return {'ok': True, 'powders': rows, 'count': len(rows)}


def predict(manager, powder='', matrix='', volPct=0, **_):
    """volPct in percent, as the door's ?volPct= (an unreadable value counts as 0, as there)."""
    try:
        vol = float(volPct or 0) / 100.0
    except (TypeError, ValueError):
        vol = 0.0
    return _status(composite_predict(manager, powder or '', matrix or '', vol), 400)


def ladder(manager, role='', form='', **_):
    if not role:
        return {'ok': False, 'refusal': '?role= is required (MaterialUseRole.name)', 'http_status': 400}
    return _status(laddered_answer(manager, role, form=form or ''), 404)


def promotion(manager, option='', **_):
    """Every option's promotion report, or one (`option`)."""
    from magnetics.custom.realization_promotion import promotion_report
    if not option:
        return promotion_report(manager)
    return _status(promotion_report(manager, option_name=option), 404)


def circuits(manager, **_):
    rows = []
    for c in _rows(manager, 'MagneticCircuitDefinition'):
        name = getattr(c, 'name', '')
        rows.append({'name': name,
                     'description': getattr(c, 'description', ''),
                     'analyses': getattr(c, 'analyses_json', '[]'),
                     'elements': [getattr(e, 'name', '') for e in _rows(manager, 'MagneticElementDefinition')
                                  if getattr(e, 'circuit_name', '') == name]})
    return {'ok': True, 'circuits': rows, 'count': len(rows)}


def solve(manager, circuit='', **_):
    from magnetics.magnetic_netlist_seed import run_analyses
    return _status(run_analyses(manager, circuit), 404)


def parity(manager, circuit='', **_):
    from magnetics.magnetic_netlist_seed import parity_run
    return _status(parity_run(manager, circuit), 409)


def layouts(manager, **_):
    rows = []
    for lay in _rows(manager, 'BlockLayoutDefinition'):
        name = getattr(lay, 'name', '')
        rows.append({'name': name,
                     'displayName': getattr(lay, 'display_name', ''),
                     'description': getattr(lay, 'description', ''),
                     'grid': getattr(lay, 'grid_json', '{}'),
                     'placements': [getattr(p, 'name', '') for p in _rows(manager, 'BlockPlacement')
                                    if getattr(p, 'layout_name', '') == name]})
    return {'ok': True, 'layouts': rows, 'count': len(rows)}


def layout_network(manager, layout='', **_):
    from magnetics.custom.magnet_layout import solve_layout
    try:
        out = solve_layout(manager, layout)
    except ValueError as exc:
        out = {'ok': False, 'refusal': str(exc)}
    return _status(out, 404)


def layout_cost(manager, layout='', policy='', **_):
    from magnetics.custom.magnet_layout import layout_cost as _cost
    return _status(_cost(manager, layout, policy_name=policy or ''), 404)


def layout_dryfit(manager, layout='', **_):
    from magnetics.custom.magnet_layout import dry_fit_report
    try:
        out = dry_fit_report(manager, layout)
    except ValueError as exc:
        out = {'ok': False, 'refusal': str(exc)}
    return _status(out, 404)


def fieldviews(manager, **_):
    rows = [{'name': getattr(v, 'name', ''),
             'displayName': getattr(v, 'display_name', ''),
             'fieldKind': getattr(v, 'field_kind', ''),
             'sourceKind': getattr(v, 'source_kind', ''),
             'displayMode': getattr(v, 'display_mode', ''),
             'deviceKind': getattr(v, 'device_kind', ''),
             'deviceRef': getattr(v, 'device_ref', '')}
            for v in _rows(manager, 'FieldViewDefinition')]
    groups = [{'name': getattr(g, 'name', ''),
               'displayName': getattr(g, 'display_name', ''),
               'order': getattr(g, 'view_refs_json', '[]')}
              for g in _rows(manager, 'FieldViewGroup')]
    return {'ok': True, 'views': rows, 'groups': groups}


def fieldview(manager, view='', **_):
    from magnetics.custom.field_views import view_payload
    return _status(view_payload(manager, view), 404)


def fieldview_group(manager, group='', **_):
    from magnetics.custom.field_views import group_payload
    return _status(group_payload(manager, group), 404)


# a solution passes an omitted input as None; the door never sent the key (moduleService.door_reads)
from moduleService.door_reads import absent_none  # noqa: E402
absent_none(globals())
# read-only declarations: these reads run without the single-writer lease; none of them writes
from moduleService.door_reads import mark_read_only  # noqa: E402
mark_read_only(globals(), writes=())
