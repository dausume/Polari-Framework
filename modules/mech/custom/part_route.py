"""
@module mech.custom.part_route

dma-4 (EMBEDDED_PLAN_SET_REVIEW_R1 R-1, R-2, R-3, §3.1): a part's process route IS a composition RoutingDefinition
(per_unit 'part') with ordered RoutingOperation rows; each operation names the ManufacturingCapability it assumes in
its existing field `capability_rung_ref` (R-2). What routing lacks for a mechanical step lives on one
MechAssemblyOperation per operation (R-1), bound by name: here, the build orientation of a printed step.

AnalysisCall entry point (seeded in mech_route_seed as `mech-part-route`):

  part_route(manager, variant, steps, orientation='', stress_axis='', route='')
      variant      MechPartVariant name
      steps        JSON list, in order, of {process, capability, summary?, orientation?}
                   process: print | fdm-print | cut | saw-cut | drill | tap -> kind shape;
                            anneal | coating -> condition-change; order | procure -> procure; assemble -> join
                   capability: a ManufacturingCapability name, a legacy rung label ('T0', 'W2') or '' (a step that
                            names no capability: routing_report then calls the route INADMISSIBLE, and it is kept so)
      orientation  build orientation for print steps that state none: x-up | y-up | z-up, or flat (= y-up) /
                   standing (= z-up) for a part whose length is its z axis (a lattice beam)
      stress_axis  part axis the structural check stresses ('' = z, the length axis, when the part has a length)
      -> the RoutingDefinition, its operations and their MechAssemblyOperation rows (written), routing_report,
         the capability resolution per operation, and the material condition derived from the orientation.

Two pure functions are the rules:
  printed_condition(build_orientation, stress_axis)  -> printed-XY | printed-Z, with the reason in words
  resolve_route(manager, routing)                    -> per operation: resolved | legacy | unresolved | unstated

Rows are created with manager= (or updated by attribute) and persisted by Polari (schedule_persist), as
part_source.py does; nothing is deleted. A route is keyed by the variant AND a hash of its steps
('part-route:<variant>@<sha12>'), so a different route is a new row set and the old one keeps its meaning.
composition is a required module of mech (polari-app.json requires); its row classes are imported lazily here,
as mech_motion_seed does, and its routing_report is reused, not copied.
"""
import contextlib
import difflib
import hashlib
import io
import json
import re
from types import SimpleNamespace

from mech.custom.library_rows import _all, _g, _persist
from mech.objects.route._shared import BUILD_ORIENTATIONS, ORIENTATION_ALIASES, PRINT_PROCESSES, PROCESS_KINDS

PROV = 'dma-4'
CAP = 'ManufacturingCapability'
#: A pre-R-2 techtree rung label ('T0', 'W2'): valid as a legacy value, not a capability row.
LEGACY_RUNG = re.compile(r'^[A-Z][0-9]+$')


# ---- rules -----------------------------------------------------------------------------------------------------

def normalize_orientation(text):
    """'flat' / 'standing' / 'x-up' ... -> one of BUILD_ORIENTATIONS, or None when not understood."""
    s = str(text or '').strip().lower()
    s = ORIENTATION_ALIASES.get(s, s)
    if s in ('x', 'y', 'z'):
        s += '-up'
    return s if s in BUILD_ORIENTATIONS else None


def printed_condition(build_orientation, stress_axis='z'):
    """The material condition a structural check must use for a printed part, from its build orientation.

    A printed part is strong along the deposited roads (inside a layer) and weak across the layer interfaces. If the
    axis the check stresses is the vertical (layer-stacking) axis on the bed, the stress crosses the layers:
    printed-Z. If it lies in the bed plane, the stress runs along the roads of each layer: printed-XY.
    For a beam in bending the stress is along its length (part z): lying flat (x-up / y-up) -> printed-XY,
    standing (z-up) -> printed-Z.  Returns dict(condition, reason) or dict(condition='', gap=..., reason=...)."""
    up = normalize_orientation(build_orientation)
    axis = str(stress_axis or '').strip().lower()[:1]
    if not up:
        return dict(condition='', gap='build_orientation',
                    reason='no build orientation stated, so the printed condition is not derived '
                           '(knob: orientation = x-up | y-up | z-up, or flat / standing)')
    if axis not in ('x', 'y', 'z'):
        return dict(condition='', gap='stress_axis',
                    reason='no stress axis stated and the part has no length axis, so the printed condition is not '
                           'derived (knob: stress_axis = x | y | z)')
    vertical = up[0]
    if axis == vertical:
        return dict(condition='printed-Z', build_orientation=up, stress_axis=axis,
                    reason='part %s axis is vertical on the bed (%s), so stress along %s crosses the layer '
                           'interfaces: use printed-Z (layer-to-layer strength)' % (axis, up, axis))
    return dict(condition='printed-XY', build_orientation=up, stress_axis=axis,
                reason='part %s axis lies in the bed plane (%s, part %s vertical), so stress along %s runs along the '
                       'deposited roads of each layer: use printed-XY' % (axis, up, vertical, axis))


def resolve_route(manager, routing):
    """Per operation of a route, what its capability_rung_ref names (R-2):
        resolved    a ManufacturingCapability row of that name (its kind is compared with the operation's)
        legacy      a pre-R-2 rung label ('T0', 'W2'): valid, not a capability row, not an error
        unresolved  a name that is neither: a NAMED GAP (feasibility cannot use it)
        unstated    '' (routing_report already calls the route inadmissible)"""
    from composition.objects.routing._shared import routing_operations
    caps = {_g(c, 'name'): c for c in _all(manager, CAP)}
    out = []
    for op in routing_operations(manager, routing):
        ref = getattr(op, 'capability_rung_ref', '') or ''
        kind = getattr(op, 'kind', '')
        item = dict(operation=getattr(op, 'name', ''), sequence=getattr(op, 'sequence', 0), kind=kind, ref=ref,
                    warnings=[])
        if not ref:
            item.update(status='unstated', message='operation %s names no capability' % item['operation'])
        elif ref in caps:
            c = caps[ref]
            item.update(status='resolved', capability=dict(name=ref, operation_kind=_g(c, 'operation_kind'),
                                                           process=_g(c, 'process'), tool_ref=_g(c, 'tool_ref', '')),
                        message='capability %s' % ref)
            if _g(c, 'operation_kind') and _g(c, 'operation_kind') != kind:
                item['warnings'].append('operation kind %s but capability %s is kind %s'
                                        % (kind, ref, _g(c, 'operation_kind')))
        elif LEGACY_RUNG.match(ref):
            item.update(status='legacy', message='legacy rung label %s (pre-R-2; not a capability row)' % ref)
        else:
            item.update(status='unresolved',
                        message='operation %s names capability %s, which is not a ManufacturingCapability row'
                                % (item['operation'], ref),
                        suggestion=difflib.get_close_matches(ref, list(caps), n=3, cutoff=0.4),
                        knob='ManufacturingCapability rows' if not caps else 'capability')
        out.append(item)
    counts = {}
    for item in out:
        counts[item['status']] = counts.get(item['status'], 0) + 1
    return dict(routing=routing, operations=out, counts=counts,
                gaps=[i['message'] for i in out if i['status'] in ('unresolved', 'unstated')])


# ---- rows ------------------------------------------------------------------------------------------------------

def _put_row(manager, cls, fields):
    """Create (manager=) or update (attributes) one row by name. A stub selftest tree gets a real instance built
    without a manager, so the class's own validation (e.g. RoutingOperation.kind) still runs."""
    tables = manager.objectTables
    row = next((r for r in tables.get(cls.__name__, {}).values() if _g(r, 'name') == fields['name']), None)
    if row is not None:
        for k, v in fields.items():
            if isinstance(row, dict):
                row[k] = v
            elif getattr(row, k, None) != v:
                setattr(row, k, v)
        return row
    if isinstance(manager, SimpleNamespace):
        with contextlib.redirect_stdout(io.StringIO()):         # treeObject warns when built without a manager
            row = cls(**fields)
        tables.setdefault(cls.__name__, {})[fields['name']] = row
        return row
    return cls(manager=manager, **fields)


def _steps(steps):
    if isinstance(steps, str):
        steps = json.loads(steps) if steps.strip() else []
    if not isinstance(steps, list):
        raise ValueError('steps must be a JSON list')
    out = []
    for s in steps:
        if isinstance(s, str):
            s = dict(process=s)
        if not isinstance(s, dict):
            raise ValueError('each step is an object {process, capability, summary?, orientation?}')
        out.append(dict(process=str(s.get('process', '')).strip().lower(), capability=str(s.get('capability', '') or '').strip(),
                        summary=str(s.get('summary', '') or ''), orientation=str(s.get('orientation', '') or '')))
    return out


def _length_axis(variant):
    try:
        dims = json.loads(_g(variant, 'dims_json') or '{}')
    except ValueError:
        dims = {}
    return 'z' if (float(_g(variant, 'length_mm') or -1) > 0 or float(dims.get('L', -1) or -1) > 0) else ''


def part_route(manager, variant='', steps='', orientation='', stress_axis='', route='', **_):
    """mech-part-route: a RoutingDefinition (per_unit 'part') + operations naming capabilities + one
    MechAssemblyOperation each, for one MechPartVariant (see module doc)."""
    from composition.routing_basis import RoutingDefinition, RoutingOperation, routing_report
    from mech.mech_route_basis import MechAssemblyOperation
    variant = str(variant or '').strip()
    v = next((r for r in _all(manager, 'MechPartVariant') if _g(r, 'name') == variant), None)
    if v is None:
        names = [_g(r, 'name') for r in _all(manager, 'MechPartVariant')]
        return dict(ok=False, error='no MechPartVariant named %r' % variant,
                    suggestion=dict(knob='variant', evidence=difflib.get_close_matches(variant, names, n=5, cutoff=0.3)))
    try:
        plan = _steps(steps or '')
    except ValueError as exc:
        return dict(ok=False, error=str(exc), suggestion=dict(knob='steps', evidence=[
            {'process': 'print', 'capability': '<ManufacturingCapability>', 'orientation': 'flat'},
            {'process': 'drill', 'capability': '<ManufacturingCapability>'}]))
    if not plan:
        return dict(ok=False, error='no steps: a route with no steps builds nothing',
                    suggestion=dict(knob='steps', evidence=sorted(PROCESS_KINDS)))
    bad = [s['process'] for s in plan if s['process'] not in PROCESS_KINDS]
    if bad:
        return dict(ok=False, error='unknown process %s (it would silently become kind shape)' % bad,
                    suggestion=dict(knob='steps[].process', evidence=sorted(PROCESS_KINDS)))
    top = normalize_orientation(orientation) if orientation else ''
    if top is None:
        return dict(ok=False, error='orientation %r not understood' % orientation,
                    suggestion=dict(knob='orientation', evidence=list(BUILD_ORIENTATIONS[1:]) + sorted(ORIENTATION_ALIASES)))
    for s in plan:
        o = normalize_orientation(s['orientation']) if s['orientation'] else (top if s['process'] in PRINT_PROCESSES else '')
        if o is None:
            return dict(ok=False, error='step orientation %r not understood' % s['orientation'],
                        suggestion=dict(knob='steps[].orientation', evidence=list(BUILD_ORIENTATIONS[1:])))
        s['orientation'] = o if s['process'] in PRINT_PROCESSES else ''
    axis = str(stress_axis or '').strip().lower() or _length_axis(v)
    digest = hashlib.sha256(json.dumps(dict(v=variant, steps=plan, axis=axis), sort_keys=True).encode()).hexdigest()[:12]
    route = str(route or '').strip() or 'part-route:%s@%s' % (variant, digest)
    before = any(_g(r, 'name') == route for r in _all(manager, 'RoutingDefinition'))
    _put_row(manager, RoutingDefinition, dict(
        name=route, display_name='Route for %s' % (_g(v, 'designation') or variant), variant_ref=variant,
        per_unit='part', is_prior=True, provenance_id=PROV,
        notes='Part route (dma-4). variant_ref names a mech MechPartVariant. Planned; feasibility: mech-part-feasibility.'))
    ops, conditions = [], []
    for i, s in enumerate(plan, start=1):
        name = '%s/%d-%s' % (route, i, s['process'])
        kind = PROCESS_KINDS[s['process']]
        _put_row(manager, RoutingOperation, dict(
            name=name, display_name='%d. %s' % (i, s['process']), routing_ref=route, sequence=i, kind=kind,
            summary=s['summary'] or '%s %s' % (s['process'], variant), capability_rung_ref=s['capability'],
            purpose_class='physics', is_prior=True, provenance_id=PROV,
            notes='Planned operation; capability named in capability_rung_ref (R-2).'))
        _put_row(manager, MechAssemblyOperation, dict(
            name=name, routing_operation_ref=name, build_orientation=s['orientation'], is_prior=True,
            provenance_id=PROV, notes='dma-4 extension of %s; reserved fields empty until asi.' % name))
        cond = printed_condition(s['orientation'], axis) if s['process'] in PRINT_PROCESSES else None
        if cond is not None:
            conditions.append(dict(cond, operation=name))
        ops.append(dict(operation=name, sequence=i, process=s['process'], kind=kind, capability=s['capability'],
                        build_orientation=s['orientation']))
    _persist(manager, 'mech-part-route')
    if conditions:
        material_condition = conditions[0]
    else:
        material_condition = dict(condition='', reason='the route has no print step, so no printed condition applies; '
                                                       'the material keeps the condition its own process gives')
    return dict(ok=True, route=route, created=not before, variant=variant, per_unit='part', operations=ops,
                report=routing_report(manager, route), resolution=resolve_route(manager, route),
                material_condition=material_condition, print_conditions=conditions)
