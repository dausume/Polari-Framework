"""
@module openmachines.openmachines_hydraulics

mpm-4 (arc mpm, D-mpm-2 hydraulics / Power Cube first; D-mpm-4 objective chosen per study): the hydraulic modules as
parameter spaces.

- EQUATIONS: OSE's own hydraulic formulas, each with the quote it comes from and, where the page works an example,
  that example as a check. They become EquationDefinition rows, evaluated by polariNoCode.equation_executor (the
  formula is data, not code; pi is bound explicitly as `c`, as the motors equations do).
- ARCHETYPES: Power Cube, hydraulic cylinder and hydraulic motor as PartArchetypeDefinition rows (composition): the
  knobs, the equations by reference, and the checks a selection must pass.
- OBSERVATIONS: MachineModuleParameter rows, the values OSE machines actually state for those knobs (from cited
  OpenDesignSpec rows only), i.e. the populated region of each parameter space.
- study_rows(): an ExperimentCampaign for one study, built on request, never seeded. The caller names the targets
  and modes (no default objective, D-mpm-4); bounds come from the observations or are given with a basis.
"""
import json
import math
import re

PROV = 'mpm-4'
_P = 'https://wiki.opensourceecology.org/wiki/'
SRC_PUMP = _P + 'Hydraulic_Pump'
SRC_CEB = _P + 'CEB_Press/Research_Development/Hydraulic_Design'
SRC_HOSE = _P + 'Hydraulic_Hose_Sizing'
SRC_PC1710 = _P + 'Power_Cube_v17.10'

#: name -> dict(latex, symbols, returns, source, quote, check=(bindings, expected, rel tol) from the page's own example)
EQUATIONS = {
    'eq-om-pump-flow': dict(
        latex=r'\frac{D \cdot n \cdot e}{231}', returns='pump flow, gal/min (GPM)',
        symbols={'D': 'pump displacement, in^3/rev (CIPR)', 'n': 'shaft speed, rev/min',
                 'e': 'volumetric efficiency, fraction (OSE assumes 0.97 here)'},
        source=SRC_HOSE, quote='Pump Displacement (CIPR): D = Q * 231 / (RPM * 0.97)',
        check=({'D': 2.5, 'n': 2700, 'e': 0.97}, 28.34, 1e-3),
        check_quote='2.5 * 0.97 * 2700 / 231 = 28.34',
        notes='the page states D = Q*231/(RPM*0.97); this is the same relation solved for Q, with 0.97 a knob'),
    'eq-om-hydraulic-hp': dict(
        latex=r'\frac{p \cdot Q}{1714}', returns='hydraulic power, hp',
        symbols={'p': 'pressure, psi', 'Q': 'flow, gal/min'},
        source=SRC_PUMP, quote='Hp to drive hydraulic pump = Psi x GPM / 1714',
        check=({'p': 2000, 'Q': 12}, 14.0, 0.01), check_quote='Ex - 12 gpm at 2000 psi is 14 hp', notes=''),
    'eq-om-shaft-torque': dict(
        latex=r'\frac{H \cdot 33000}{2 \cdot c \cdot n}', returns='shaft torque, ft-lb',
        symbols={'H': 'shaft power, hp', 'n': 'shaft speed, rev/min', 'c': 'pi (bound explicitly)'},
        source=SRC_PC1710,
        quote='Torque (ft-lb) = HP * 33000 / 2 * pi * RPM = 16 * 33000 / 2 * pi * 3600 = 23.34 ft-lb',
        check=({'H': 16, 'n': 3600}, 23.34, 1e-3),
        check_quote='16 * 33000 / 2 * pi * 3600 = 23.34 ft-lb',
        notes='written on the page without brackets; its worked result 23.34 needs 2*pi*RPM in the denominator'),
    'eq-om-motor-torque': dict(
        latex=r'\frac{p \cdot D}{2 \cdot c}', returns='motor torque, in-lb (theoretical, no efficiency)',
        symbols={'p': 'pressure, psi', 'D': 'motor displacement, in^3/rev', 'c': 'pi (bound explicitly)'},
        source=SRC_PUMP,
        quote='Hydraulic motor torque (in-lb) = Pressure (Psi) x motor displacement (in3/rev) / (2 x Pi)',
        check=None, check_quote='', notes='the page works no example'),
    'eq-om-motor-speed': dict(
        latex=r'\frac{231 \cdot Q}{D}', returns='motor speed, rev/min (theoretical)',
        symbols={'Q': 'flow, gal/min', 'D': 'motor displacement, in^3/rev'},
        source=SRC_PUMP, quote='Hydraulic motor speed (RPM) = 231 x GPM / motor displacement (in3/rev)',
        check=None, check_quote='', notes='the page works no example'),
    'eq-om-motor-hp': dict(
        latex=r'\frac{T \cdot n}{63025}', returns='motor power, hp',
        symbols={'T': 'torque, in-lb', 'n': 'speed, rev/min'},
        source=SRC_PUMP, quote='Hydraulic motor power (Hp) = Torque (in-lb) x RPM / 63025',
        check=None, check_quote='', notes='the page works no example'),
    'eq-om-cylinder-area': dict(
        latex=r'\frac{c \cdot d^{2}}{4}', returns='piston area, in^2',
        symbols={'d': 'bore, in', 'c': 'pi (bound explicitly)'},
        source=SRC_CEB, quote='Main cylinder piston area = π/4 * d^2 = π/4 * (5in)^2 = 19.6in^2',
        check=({'d': 5}, 19.6, 3e-3), check_quote='π/4 * (5in)^2 = 19.6in^2', notes=''),
    'eq-om-cylinder-net-area': dict(
        latex=r'\frac{c \cdot \left(d^{2} - r^{2}\right)}{4}', returns='rod-side (net) area, in^2',
        symbols={'d': 'bore, in', 'r': 'rod diameter, in', 'c': 'pi (bound explicitly)'},
        source=SRC_CEB, quote='Main cylinder net area (rod side) = A1 - A2',
        check=({'d': 5, 'r': 2}, 19.6 - 3.1, 5e-3),
        check_quote='Main cylinder rod area = π/4 * d^2 = π/4 * (2in)^2 = 3.1in^2',
        notes='A1 - A2 with A = pi/4 d^2 for the bore (A1) and the rod (A2), as the page computes each'),
    'eq-om-cylinder-force': dict(
        latex=r'p \cdot A', returns='cylinder force, lbf',
        symbols={'p': 'pressure, psi', 'A': 'area the pressure acts on, in^2'},
        source=SRC_CEB, quote='Brick compression force = P*A = 2300psi * 19.6in^2 = 45080lbf',
        check=({'p': 2300, 'A': 19.6}, 45080, 1e-6), check_quote='2300psi * 19.6in^2 = 45080lbf', notes=''),
    'eq-om-cylinder-speed': dict(
        latex=r'\frac{231 \cdot Q}{A}', returns='cylinder speed, in/min',
        symbols={'Q': 'flow, gal/min', 'A': 'area the flow fills, in^2'},
        source=SRC_CEB, quote='Main cylinder rising speed = Q/A = 24gpm * 231in^3/gal / 19.6in^2 = 283in/min',
        check=({'Q': 24, 'A': 19.6}, 283, 2e-3), check_quote='24gpm * 231in^3/gal / 19.6in^2 = 283in/min', notes=''),
}
CONSTANTS = {'c': math.pi}


def equation_rows():
    """EquationDefinition seed rows (polariApiServer.equationDefinition), in the motors module's shape."""
    rows = []
    for name, e in EQUATIONS.items():
        rows.append(dict(name=name, description='%s (OSE, quoted: "%s")' % (e['returns'], e['quote']),
                         source_class='MachineModuleGroup', definition=json.dumps({
                             'latexExpression': e['latex'], 'operationType': 'evaluate',
                             'variableBindings': [{'symbol': s, 'meaning': m,
                                                   'source': ({'type': 'constant', 'value': CONSTANTS[s]}
                                                              if s in CONSTANTS else {'type': 'runtime'})}
                                                  for s, m in e['symbols'].items()],
                             'resultSpec': {'type': 'scalar'}, 'returns': e['returns'],
                             'source': e['source'], 'quote': e['quote'], 'check_quote': e['check_quote'],
                             'notes': e['notes'], 'provenance': PROV}, sort_keys=True)))
    return rows


def evaluate(name, bindings):
    """One equation through the no-code executor (pi bound as c). -> float (raises if the executor fails)."""
    from polariNoCode.equation_executor import execute_equation
    e = EQUATIONS[name]
    b = {s: CONSTANTS[s] for s in e['symbols'] if s in CONSTANTS}
    b.update(bindings)
    missing = set(e['symbols']) - set(b)
    if missing:
        raise ValueError('%s needs %s' % (name, sorted(missing)))
    r = execute_equation(latex_expression=e['latex'], operation_type='evaluate', variable_bindings=b)
    if not r.get('success') or r.get('result_numeric') is None:
        raise ValueError('%s did not evaluate: %s' % (name, r.get('error')))
    return float(r['result_numeric'])


#: archetype -> its knobs, and its MODEL: outputs computed in order from knobs and earlier outputs.
ARCHETYPES = {
    'at-om-power-cube': dict(
        display_name='Power Cube (engine + hydraulic pump)', group='mgrp:power-cube',
        summary='an engine driving a fixed-displacement pump: the shared hydraulic power source of the GVCS',
        knobs=[('engine_power', 'hp', 'engine (prime mover) power'), ('shaft_speed', 'rev/min', 'pump shaft speed'),
               ('pump_displacement', 'in^3/rev', 'pump displacement (CIPR)'),
               ('volumetric_efficiency', 'fraction', 'pump volumetric efficiency'),
               ('relief_pressure', 'psi', 'relief (maximum working) pressure')],
        model=[('flow', 'gal/min', 'eq-om-pump-flow', {'D': 'pump_displacement', 'n': 'shaft_speed',
                                                       'e': 'volumetric_efficiency'}),
               ('hydraulic_power', 'hp', 'eq-om-hydraulic-hp', {'p': 'relief_pressure', 'Q': 'flow'}),
               ('engine_torque', 'ft-lb', 'eq-om-shaft-torque', {'H': 'engine_power', 'n': 'shaft_speed'})],
        checks=[('hydraulic_power <= engine_power', 'the pump at relief pressure would need more power than the '
                 'engine has (it stalls the engine)')],
        roles=['moving', 'static-structural']),
    'at-om-hydraulic-cylinder': dict(
        display_name='Hydraulic cylinder (double acting)', group='mgrp:hydraulic-cylinder',
        summary='a bore and rod moved by pressure and flow: lifts, presses and arms across the GVCS',
        knobs=[('bore', 'in', 'bore diameter'), ('rod', 'in', 'rod diameter'), ('stroke', 'in', 'stroke'),
               ('pressure', 'psi', 'working pressure'), ('flow', 'gal/min', 'supplied flow')],
        model=[('area', 'in^2', 'eq-om-cylinder-area', {'d': 'bore'}),
               ('net_area', 'in^2', 'eq-om-cylinder-net-area', {'d': 'bore', 'r': 'rod'}),
               ('extend_force', 'lbf', 'eq-om-cylinder-force', {'p': 'pressure', 'A': 'area'}),
               ('retract_force', 'lbf', 'eq-om-cylinder-force', {'p': 'pressure', 'A': 'net_area'}),
               ('extend_speed', 'in/min', 'eq-om-cylinder-speed', {'Q': 'flow', 'A': 'area'}),
               ('retract_speed', 'in/min', 'eq-om-cylinder-speed', {'Q': 'flow', 'A': 'net_area'})],
        checks=[('rod < bore', 'the rod must be smaller than the bore')],
        roles=['moving', 'sliding', 'static-structural']),
    'at-om-hydraulic-motor': dict(
        display_name='Hydraulic motor', group='mgrp:hydraulic-motor',
        summary='a fixed-displacement motor turned by pressure and flow: wheels, rotors, augers, saws',
        knobs=[('displacement', 'in^3/rev', 'motor displacement'), ('pressure', 'psi', 'working pressure'),
               ('flow', 'gal/min', 'supplied flow')],
        model=[('torque', 'in-lb', 'eq-om-motor-torque', {'p': 'pressure', 'D': 'displacement'}),
               ('speed', 'rev/min', 'eq-om-motor-speed', {'Q': 'flow', 'D': 'displacement'}),
               ('power', 'hp', 'eq-om-motor-hp', {'T': 'torque', 'n': 'speed'})],
        checks=[], roles=['moving']),
}


def archetype_rows():
    """PartArchetypeDefinition seed rows (composition)."""
    out = []
    for name, a in ARCHETYPES.items():
        out.append(dict(
            name=name, display_name=a['display_name'], summary=a['summary'],
            parameter_set_json=json.dumps([{'name': k, 'unit': u, 'summary': s} for k, u, s in a['knobs']]),
            equation_refs_json=json.dumps([{'name': eq, 'level': 'part'} for _, _, eq, _ in a['model']]),
            failure_mode_refs_json='[]', role_refs_json=json.dumps(a['roles']),
            selection_procedure_json=json.dumps(
                [{'step': i + 1, 'what': 'compute %s (%s) by %s' % (o, u, eq), 'refuses_on': 'a knob unstated'}
                 for i, (o, u, eq, _) in enumerate(a['model'])]
                + [{'step': len(a['model']) + i + 1, 'what': c, 'refuses_on': why}
                   for i, (c, why) in enumerate(a['checks'])]),
            design_matrix_ref='', is_prior=True, provenance_id=PROV,
            notes='openmachines module group %s; equations quoted from OSE pages (openmachines_hydraulics)' % a['group']))
    return out


def model(archetype, point):
    """Evaluate an archetype's model at one point (every knob given). -> {output: value, 'checks': [...]}"""
    a = ARCHETYPES[archetype]
    vals = dict(point)
    missing = [k for k, _, _ in a['knobs'] if k not in vals]
    if missing:
        raise ValueError('%s needs %s' % (archetype, missing))
    for out, _, eq, binds in a['model']:
        vals[out] = evaluate(eq, {s: vals[v] for s, v in binds.items()})
    checks = []
    for c, why in a['checks']:
        lhs, op, rhs = c.split()
        checks.append(dict(check=c, ok=_OPS[op](vals[lhs], vals[rhs]), refuses_on=why))
    vals['checks'] = checks
    return vals


_OPS = {'<': lambda x, y: x < y, '<=': lambda x, y: x <= y}


#: (archetype, knob) <- spec keys, with the units each spec may state it in (as printed; no conversions)
SPEC_KNOBS = [
    ('at-om-power-cube', 'engine_power', r'^(engine_power|power_cube_power)$', ('hp', 'HP'), 'family'),
    ('at-om-power-cube', 'pump_displacement', r'^pump_displacement$', ('cu in', 'CIPR'), 'family'),
    ('at-om-power-cube', 'relief_pressure', r'^(hydraulic_pressure_max|pump_pressure_max|hpu_pressure_max|'
                                            r'relief_pressure_setting)$', ('PSI', 'psi'), 'family'),
    ('at-om-hydraulic-motor', 'displacement', r'motor_displacement$', ('cu in', 'Cu In', 'cubic inch'), 'any'),
    ('at-om-hydraulic-cylinder', 'bore', r'cylinder_bore$', ('in', 'inch'), 'any'),
    ('at-om-hydraulic-cylinder', 'rod', r'cylinder_rod_diameter(_.*)?$', ('in', 'inch'), 'any'),
    ('at-om-hydraulic-cylinder', 'stroke', r'^(main_|secondary_|loader_arm_)?cylinder_stroke$', ('in', 'inch'), 'any'),
]


def observation_rows(specs, power_cube_family):
    """MachineModuleParameter rows: every cited spec value of a knob. 'family' knobs come only from projects in the
    Power Cube family (a tractor's total power is not one Power Cube's)."""
    out = []
    for s in specs:
        for arch, knob, pat, units, scope in SPEC_KNOBS:
            if not re.search(pat, s['key']) or s['unit'] not in units:
                continue
            if scope == 'family' and s['project_ref'] not in power_cube_family:
                continue
            if not (s['value'] > 0 or (s['low'] > 0 and s['high'] >= s['low'])):
                continue
            out.append(dict(name='mmp:%s:%s:%s' % (arch, knob, s['name']), archetype_ref=arch,
                            group_ref=ARCHETYPES[arch]['group'], param=knob,
                            unit={k: u for k, u, _ in ARCHETYPES[arch]['knobs']}[knob],
                            value=s['value'], low=s['low'], high=s['high'], project_ref=s['project_ref'],
                            spec_ref=s['name'], source=s['source'], quote=s['quote'], is_prior=True,
                            provenance_id=PROV, notes='unit as printed: %s' % s['unit']))
    return sorted(out, key=lambda r: r['name'])


def study_rows(slug, archetype, targets, observations, params=None, bounds=None, fixed=None, batch_size=3):
    """One study's ExperimentCampaign / Parameter / Target rows (experiment_optimization), built on request.

    targets: [(model output, 'MAX'|'MIN'|'MATCH', low, high, weight)] - the caller's objective (D-mpm-4: no default).
    params:  knobs to vary (default every knob not in `fixed`); bounds: {knob: (low, high, basis)} overrides;
    otherwise a knob's bounds are the min..max OSE machines state for it, and a knob with fewer than two distinct
    stated values is refused (no invented range)."""
    a = ARCHETYPES[archetype]
    if not targets:
        raise ValueError('name the targets: there is no default objective (D-mpm-4)')
    outs = {o: u for o, u, _, _ in a['model']}
    knobs = {k: u for k, u, _ in a['knobs']}
    for t in targets:
        if t[0] not in outs or t[1] not in ('MAX', 'MIN', 'MATCH'):
            raise ValueError('target %r: an output of %s (%s) with mode MAX/MIN/MATCH' % (t[0], archetype, sorted(outs)))
    fixed, bounds = fixed or {}, bounds or {}
    params = params or [k for k in knobs if k not in fixed]
    camp = 'exp:om-%s' % slug
    prow, refused = [], []
    for i, k in enumerate(params):
        if k in bounds:
            lo, hi, basis = bounds[k]
        else:
            vals = sorted({v for o in observations if o['archetype_ref'] == archetype and o['param'] == k
                           for v in ((o['value'],) if o['value'] > 0 else (o['low'], o['high']))})
            if len(vals) < 2:
                refused.append(k)
                continue
            lo, hi = vals[0], vals[-1]
            basis = 'min..max stated by OSE machines: %s' % ', '.join(sorted(
                o['spec_ref'] for o in observations if o['archetype_ref'] == archetype and o['param'] == k))
        prow.append(dict(name='exp-param:%s:%s' % (camp[4:], k), campaign_ref=camp, param=k,
                         kind='numerical-continuous', low=float(lo), high=float(hi), values_json='[]', unit=knobs[k],
                         source_field='', bounds_basis=basis, order=i, is_prior=False, provenance_id=PROV, notes=''))
    if refused:
        raise ValueError('no stated spread for %s: give bounds=(low, high, basis) or fix them' % refused)
    trow = [dict(name='exp-target:%s:%s' % (camp[4:], t[0]), campaign_ref=camp, target=t[0], mode=t[1],
                 low=float(t[2]), high=float(t[3]), weight=float(t[4]), unit=outs[t[0]], source_field='',
                 bounds_basis='given by the study', is_prior=False, provenance_id=PROV, notes='')
            for t in targets]
    crow = dict(name=camp, display_name='%s study: %s' % (a['display_name'], slug), domain='openmachines',
                objective='single' if len(targets) == 1 else 'desirability', batch_size=batch_size,
                measurement_source='', scope_ref=archetype, is_prior=False, provenance_id=PROV,
                notes='fixed: %s; outputs evaluated by openmachines_hydraulics.model' % json.dumps(fixed, sort_keys=True))
    return dict(ExperimentCampaign=[crow], ExperimentParameter=prow, ExperimentTarget=trow)
