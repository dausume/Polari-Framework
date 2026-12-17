"""
@module openmachines.openmachines_hydraulics

mpm-4 (arc mpm, D-mpm-2 hydraulics / Power Cube first; D-mpm-4 objective chosen per study): the hydraulic modules as
parameter spaces. METRIC throughout (mpm-4m): kW, rev/min, cm^3/rev, bar, L/min, mm, mm^2, kN, N·m, mm/s.

- EQUATIONS: OSE's own hydraulic formulas, restated in metric. Each keeps OSE's imperial form (`ose_latex`), the
  quote it comes from and, where the page works an example, that example. The selftest proves every metric form
  equals OSE's form under the exact unit definitions, and reproduces OSE's worked numbers. They become
  EquationDefinition rows, evaluated by polariNoCode.equation_executor (pi bound explicitly as `c`).
- ARCHETYPES: Power Cube, hydraulic cylinder and hydraulic motor as PartArchetypeDefinition rows (composition).
- OBSERVATIONS: MachineModuleParameter rows, the values OSE machines state for those knobs, converted to metric; the
  printed value and unit are kept on the row.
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

# ---- units: the exact definitions live in openmachines_units (shared with the spec table's metric values) --------
from openmachines.openmachines_units import IN as _IN, LBF as _LBF, PSI as _PSI, HP as _HP, SOURCE as UNITS_SOURCE  # noqa: E402,E501
#: imperial unit -> (metric unit, factor): metric value = imperial value * factor
TO_METRIC = {
    'in': ('mm', _IN * 1e3), 'in^2': ('mm^2', (_IN * 1e3) ** 2), 'in^3/rev': ('cm^3/rev', (_IN * 1e2) ** 3),
    'gal/min': ('L/min', 231 * (_IN * 10) ** 3), 'psi': ('bar', _PSI / 1e5), 'hp': ('kW', _HP / 1e3),
    'ft-lb': ('N·m', 12 * _IN * _LBF), 'in-lb': ('N·m', _IN * _LBF), 'lbf': ('kN', _LBF / 1e3),
    'in/min': ('mm/s', _IN * 1e3 / 60), 'rev/min': ('rev/min', 1.0), 'fraction': ('fraction', 1.0)}
#: how specs print a unit -> the unit above (metric spellings map to themselves, factor 1)
PRINTED = {'hp': 'hp', 'HP': 'hp', 'cu in': 'in^3/rev', 'Cu In': 'in^3/rev', 'cubic inch': 'in^3/rev',
           'CIPR': 'in^3/rev', 'PSI': 'psi', 'psi': 'psi', 'in': 'in', 'inch': 'in',
           'kW': 'kW', 'KW': 'kW', 'cc': 'cm^3/rev', 'bar': 'bar', 'mm': 'mm'}
_METRIC = {m for m, _ in TO_METRIC.values()}


def to_metric(value, printed_unit):
    """(value, unit as printed) -> (metric value, metric unit). Raises on a unit it does not know."""
    u = PRINTED.get(printed_unit, printed_unit)
    if u in _METRIC:
        return float(value), u
    m, f = TO_METRIC[u]
    return float(value) * f, m


#: name -> metric latex + symbols, and OSE's own form: ose_latex + ose_symbols (imperial, as quoted), the quote, and
#: check = (imperial bindings, OSE's worked result in OSE's unit, rel tol) where the page works an example.
EQUATIONS = {
    'eq-om-pump-flow': dict(
        latex=r'\frac{V \cdot n \cdot e}{1000}', returns=('flow', 'L/min'),
        symbols={'V': ('pump displacement', 'cm^3/rev'), 'n': ('shaft speed', 'rev/min'),
                 'e': ('volumetric efficiency (OSE assumes 0.97 here)', 'fraction')},
        ose_latex=r'\frac{V \cdot n \cdot e}{231}', ose_returns='gal/min',
        ose_symbols={'V': 'in^3/rev', 'n': 'rev/min', 'e': 'fraction'},
        source=SRC_HOSE, quote='Pump Displacement (CIPR): D = Q * 231 / (RPM * 0.97)',
        check=({'V': 2.5, 'n': 2700, 'e': 0.97}, 28.34, 1e-3), check_quote='2.5 * 0.97 * 2700 / 231 = 28.34',
        notes='the page states D = Q*231/(RPM*0.97); this is the same relation solved for Q, with 0.97 a knob'),
    'eq-om-hydraulic-power': dict(
        latex=r'\frac{p \cdot Q}{600}', returns=('hydraulic power', 'kW'),
        symbols={'p': ('pressure', 'bar'), 'Q': ('flow', 'L/min')},
        ose_latex=r'\frac{p \cdot Q}{1714}', ose_returns='hp', ose_symbols={'p': 'psi', 'Q': 'gal/min'},
        source=SRC_PUMP, quote='Hp to drive hydraulic pump = Psi x GPM / 1714',
        check=({'p': 2000, 'Q': 12}, 14.0, 0.01), check_quote='Ex - 12 gpm at 2000 psi is 14 hp',
        notes='600 is exact (1 bar x 1 L/min = 1/600 kW); OSE\'s 1714 is rounded (1714.29)'),
    'eq-om-shaft-torque': dict(
        latex=r'\frac{60000 \cdot P}{2 \cdot c \cdot n}', returns=('shaft torque', 'N·m'),
        symbols={'P': ('shaft power', 'kW'), 'n': ('shaft speed', 'rev/min')},
        ose_latex=r'\frac{P \cdot 33000}{2 \cdot c \cdot n}', ose_returns='ft-lb',
        ose_symbols={'P': 'hp', 'n': 'rev/min'}, source=SRC_PC1710,
        quote='Torque (ft-lb) = HP * 33000 / 2 * pi * RPM = 16 * 33000 / 2 * pi * 3600 = 23.34 ft-lb',
        check=({'P': 16, 'n': 3600}, 23.34, 1e-3), check_quote='16 * 33000 / 2 * pi * 3600 = 23.34 ft-lb',
        notes='written on the page without brackets; its worked result 23.34 needs 2*pi*RPM in the denominator'),
    'eq-om-motor-torque': dict(
        latex=r'\frac{p \cdot V}{20 \cdot c}', returns=('motor torque (theoretical, no efficiency)', 'N·m'),
        symbols={'p': ('pressure', 'bar'), 'V': ('motor displacement', 'cm^3/rev')},
        ose_latex=r'\frac{p \cdot V}{2 \cdot c}', ose_returns='in-lb', ose_symbols={'p': 'psi', 'V': 'in^3/rev'},
        source=SRC_PUMP,
        quote='Hydraulic motor torque (in-lb) = Pressure (Psi) x motor displacement (in3/rev) / (2 x Pi)',
        check=None, check_quote='', notes='the page works no example'),
    'eq-om-motor-speed': dict(
        latex=r'\frac{1000 \cdot Q}{V}', returns=('motor speed (theoretical)', 'rev/min'),
        symbols={'Q': ('flow', 'L/min'), 'V': ('motor displacement', 'cm^3/rev')},
        ose_latex=r'\frac{231 \cdot Q}{V}', ose_returns='rev/min', ose_symbols={'Q': 'gal/min', 'V': 'in^3/rev'},
        source=SRC_PUMP, quote='Hydraulic motor speed (RPM) = 231 x GPM / motor displacement (in3/rev)',
        check=None, check_quote='', notes='the page works no example'),
    'eq-om-motor-power': dict(
        latex=r'\frac{2 \cdot c \cdot T \cdot n}{60000}', returns=('motor power', 'kW'),
        symbols={'T': ('torque', 'N·m'), 'n': ('speed', 'rev/min')},
        ose_latex=r'\frac{T \cdot n}{63025}', ose_returns='hp', ose_symbols={'T': 'in-lb', 'n': 'rev/min'},
        source=SRC_PUMP, quote='Hydraulic motor power (Hp) = Torque (in-lb) x RPM / 63025',
        check=None, check_quote='', notes='the page works no example; OSE\'s 63025 is rounded (63025.0 vs 63024.8)'),
    'eq-om-cylinder-area': dict(
        latex=r'\frac{c \cdot d^{2}}{4}', returns=('piston area', 'mm^2'), symbols={'d': ('bore', 'mm')},
        ose_latex=r'\frac{c \cdot d^{2}}{4}', ose_returns='in^2', ose_symbols={'d': 'in'},
        source=SRC_CEB, quote='Main cylinder piston area = π/4 * d^2 = π/4 * (5in)^2 = 19.6in^2',
        check=({'d': 5}, 19.6, 3e-3), check_quote='π/4 * (5in)^2 = 19.6in^2', notes=''),
    'eq-om-cylinder-net-area': dict(
        latex=r'\frac{c \cdot \left(d^{2} - r^{2}\right)}{4}', returns=('rod-side (net) area', 'mm^2'),
        symbols={'d': ('bore', 'mm'), 'r': ('rod diameter', 'mm')},
        ose_latex=r'\frac{c \cdot \left(d^{2} - r^{2}\right)}{4}', ose_returns='in^2',
        ose_symbols={'d': 'in', 'r': 'in'},
        source=SRC_CEB, quote='Main cylinder net area (rod side) = A1 - A2',
        check=({'d': 5, 'r': 2}, 19.6 - 3.1, 5e-3),
        check_quote='Main cylinder rod area = π/4 * d^2 = π/4 * (2in)^2 = 3.1in^2',
        notes='A1 - A2 with A = pi/4 d^2 for the bore (A1) and the rod (A2), as the page computes each'),
    'eq-om-cylinder-force': dict(
        latex=r'\frac{p \cdot A}{10000}', returns=('cylinder force', 'kN'),
        symbols={'p': ('pressure', 'bar'), 'A': ('area the pressure acts on', 'mm^2')},
        ose_latex=r'p \cdot A', ose_returns='lbf', ose_symbols={'p': 'psi', 'A': 'in^2'},
        source=SRC_CEB, quote='Brick compression force = P*A = 2300psi * 19.6in^2 = 45080lbf',
        check=({'p': 2300, 'A': 19.6}, 45080, 1e-6), check_quote='2300psi * 19.6in^2 = 45080lbf', notes=''),
    'eq-om-cylinder-speed': dict(
        latex=r'\frac{50000 \cdot Q}{3 \cdot A}', returns=('cylinder speed', 'mm/s'),
        symbols={'Q': ('flow', 'L/min'), 'A': ('area the flow fills', 'mm^2')},
        ose_latex=r'\frac{231 \cdot Q}{A}', ose_returns='in/min', ose_symbols={'Q': 'gal/min', 'A': 'in^2'},
        source=SRC_CEB, quote='Main cylinder rising speed = Q/A = 24gpm * 231in^3/gal / 19.6in^2 = 283in/min',
        check=({'Q': 24, 'A': 19.6}, 283, 2e-3), check_quote='24gpm * 231in^3/gal / 19.6in^2 = 283in/min',
        notes='1 L/min over 1 mm^2 = 1e6/60 mm/min = 50000/3 mm/s'),
    # mpm-9: the Universal Axis (not hydraulic; it shares this table so every OSE equation seeds one way)
    'eq-om-ua-belt-length': dict(
        latex=r'2 \cdot x + 127', returns=('GT2 belt length per Universal Axis', 'mm'),
        symbols={'x': ('x as printed ("2x + 5\u201d per axis"); the sheet does not say what x is', 'mm')},
        ose_latex=r'2 \cdot x + 5', ose_returns='in', ose_symbols={'x': 'in'},
        source='https://wiki.opensourceecology.org/wiki/D3D_Mega_v23.05_BOM',
        quote='2x + 5\u201d per axis. Approx 66\u2019 or 22 yds', check=None, check_quote='',
        notes='quoted from the GT2 belt row of the BOM sheet that page embeds (row 12); 127 mm = 5 in exactly. '
              'No worked example: the sheet gives only the total for its 11 axes'),
}
CONSTANTS = {'c': math.pi}


def equation_rows():
    """EquationDefinition seed rows (polariApiServer.equationDefinition), metric, each carrying OSE's own form."""
    rows = []
    for name, e in EQUATIONS.items():
        what, unit = e['returns']
        rows.append(dict(name=name, description='%s, %s (OSE, quoted: "%s")' % (what, unit, e['quote']),
                         source_class='MachineModuleGroup', definition=json.dumps({
                             'latexExpression': e['latex'], 'operationType': 'evaluate',
                             'variableBindings': [{'symbol': s, 'meaning': m, 'unit': u, 'source': {'type': 'runtime'}}
                                                  for s, (m, u) in e['symbols'].items()]
                             + ([{'symbol': 'c', 'meaning': 'pi', 'unit': '',
                                  'source': {'type': 'constant', 'value': CONSTANTS['c']}}]
                                if 'c' in re.findall(r'[A-Za-z]', e['latex']) else []),
                             'resultSpec': {'type': 'scalar', 'unit': unit}, 'returns': what,
                             'ose_form': {'latexExpression': e['ose_latex'], 'units': e['ose_symbols'],
                                          'returns_unit': e['ose_returns']},
                             'units_source': UNITS_SOURCE,
                             'source': e['source'], 'quote': e['quote'], 'check_quote': e['check_quote'],
                             'notes': e['notes'], 'provenance': PROV}, sort_keys=True)))
    return rows


def evaluate(name, bindings, form='metric'):
    """One equation through the no-code executor (pi bound as c). form='ose' evaluates OSE's imperial form.
    -> float (raises if the executor fails)."""
    from polariNoCode.equation_executor import execute_equation
    e = EQUATIONS[name]
    latex, syms = (e['latex'], e['symbols']) if form == 'metric' else (e['ose_latex'], e['ose_symbols'])
    b = {'c': CONSTANTS['c']} if 'c' in re.findall(r'[A-Za-z]', latex) else {}
    b.update(bindings)
    missing = set(syms) - set(b)
    if missing:
        raise ValueError('%s needs %s' % (name, sorted(missing)))
    r = execute_equation(latex_expression=latex, operation_type='evaluate', variable_bindings=b)
    if not r.get('success') or r.get('result_numeric') is None:
        raise ValueError('%s did not evaluate: %s' % (name, r.get('error')))
    return float(r['result_numeric'])


def check_example(name):
    """OSE's worked example run through the METRIC form: imperial inputs converted in, the metric result converted
    back to OSE's unit. -> (value in OSE's unit, OSE's stated value, ok) or None where the page works no example."""
    e = EQUATIONS[name]
    if not e['check']:
        return None
    b, want, tol = e['check']
    got = evaluate(name, {s: to_metric(v, e['ose_symbols'][s])[0] for s, v in b.items()})
    got /= TO_METRIC[e['ose_returns']][1]
    return got, want, abs(got - want) <= tol * abs(want)


#: archetype -> its knobs, and its MODEL: outputs computed in order from knobs and earlier outputs.
ARCHETYPES = {
    'at-om-power-cube': dict(
        display_name='Power Cube (engine + hydraulic pump)', group='mgrp:power-cube',
        summary='an engine driving a fixed-displacement pump: the shared hydraulic power source of the GVCS',
        knobs=[('engine_power', 'kW', 'engine (prime mover) power'), ('shaft_speed', 'rev/min', 'pump shaft speed'),
               ('pump_displacement', 'cm^3/rev', 'pump displacement'),
               ('volumetric_efficiency', 'fraction', 'pump volumetric efficiency'),
               ('relief_pressure', 'bar', 'relief (maximum working) pressure')],
        model=[('flow', 'L/min', 'eq-om-pump-flow', {'V': 'pump_displacement', 'n': 'shaft_speed',
                                                     'e': 'volumetric_efficiency'}),
               ('hydraulic_power', 'kW', 'eq-om-hydraulic-power', {'p': 'relief_pressure', 'Q': 'flow'}),
               ('engine_torque', 'N·m', 'eq-om-shaft-torque', {'P': 'engine_power', 'n': 'shaft_speed'})],
        checks=[('hydraulic_power <= engine_power', 'the pump at relief pressure would need more power than the '
                 'engine has (it stalls the engine)')],
        roles=['moving', 'static-structural']),
    'at-om-hydraulic-cylinder': dict(
        display_name='Hydraulic cylinder (double acting)', group='mgrp:hydraulic-cylinder',
        summary='a bore and rod moved by pressure and flow: lifts, presses and arms across the GVCS',
        knobs=[('bore', 'mm', 'bore diameter'), ('rod', 'mm', 'rod diameter'), ('stroke', 'mm', 'stroke'),
               ('pressure', 'bar', 'working pressure'), ('flow', 'L/min', 'supplied flow')],
        model=[('area', 'mm^2', 'eq-om-cylinder-area', {'d': 'bore'}),
               ('net_area', 'mm^2', 'eq-om-cylinder-net-area', {'d': 'bore', 'r': 'rod'}),
               ('extend_force', 'kN', 'eq-om-cylinder-force', {'p': 'pressure', 'A': 'area'}),
               ('retract_force', 'kN', 'eq-om-cylinder-force', {'p': 'pressure', 'A': 'net_area'}),
               ('extend_speed', 'mm/s', 'eq-om-cylinder-speed', {'Q': 'flow', 'A': 'area'}),
               ('retract_speed', 'mm/s', 'eq-om-cylinder-speed', {'Q': 'flow', 'A': 'net_area'})],
        checks=[('rod < bore', 'the rod must be smaller than the bore')],
        roles=['moving', 'sliding', 'static-structural']),
    'at-om-hydraulic-motor': dict(
        display_name='Hydraulic motor', group='mgrp:hydraulic-motor',
        summary='a fixed-displacement motor turned by pressure and flow: wheels, rotors, augers, saws',
        knobs=[('displacement', 'cm^3/rev', 'motor displacement'), ('pressure', 'bar', 'working pressure'),
               ('flow', 'L/min', 'supplied flow')],
        model=[('torque', 'N·m', 'eq-om-motor-torque', {'p': 'pressure', 'V': 'displacement'}),
               ('speed', 'rev/min', 'eq-om-motor-speed', {'Q': 'flow', 'V': 'displacement'}),
               ('power', 'kW', 'eq-om-motor-power', {'T': 'torque', 'n': 'speed'})],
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
            notes='openmachines module group %s; metric; equations quoted from OSE pages and restated in metric '
                  '(openmachines_hydraulics)' % a['group']))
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


#: (archetype, knob) <- spec keys, with the printed units each spec may state it in (converted by to_metric)
SPEC_KNOBS = [
    ('at-om-power-cube', 'engine_power', r'^(engine_power|power_cube_power)$', ('hp', 'HP', 'kW', 'KW'), 'family'),
    ('at-om-power-cube', 'pump_displacement', r'^pump_displacement$', ('cu in', 'CIPR', 'cc'), 'family'),
    ('at-om-power-cube', 'relief_pressure', r'^(hydraulic_pressure_max|pump_pressure_max|hpu_pressure_max|'
                                            r'relief_pressure_setting)$', ('PSI', 'psi', 'bar'), 'family'),
    ('at-om-hydraulic-motor', 'displacement', r'motor_displacement$', ('cu in', 'Cu In', 'cubic inch', 'cc'), 'any'),
    ('at-om-hydraulic-cylinder', 'bore', r'cylinder_bore$', ('in', 'inch', 'mm'), 'any'),
    ('at-om-hydraulic-cylinder', 'rod', r'cylinder_rod_diameter(_.*)?$', ('in', 'inch', 'mm'), 'any'),
    ('at-om-hydraulic-cylinder', 'stroke', r'^(main_|secondary_|loader_arm_)?cylinder_stroke$', ('in', 'inch', 'mm'),
     'any'),
]
HP_NOTE = 'hp read as mechanical hp (550 ft·lbf/s = 0.7457 kW), the rating US small-engine makers print'


def observation_rows(specs, power_cube_family):
    """MachineModuleParameter rows: every cited spec value of a knob, in the knob's metric unit; the printed value
    and unit stay on the row. 'family' knobs come only from projects in the Power Cube family (a tractor's total
    power is not one Power Cube's)."""
    out = []
    for s in specs:
        for arch, knob, pat, units, scope in SPEC_KNOBS:
            if not re.search(pat, s['key']) or s['unit'] not in units:
                continue
            if scope == 'family' and s['project_ref'] not in power_cube_family:
                continue
            if not (s['value'] > 0 or (s['low'] > 0 and s['high'] >= s['low'])):
                continue
            unit = {k: u for k, u, _ in ARCHETYPES[arch]['knobs']}[knob]
            conv = [to_metric(v, s['unit']) if v else (0.0, unit) for v in (s['value'], s['low'], s['high'])]
            assert all(u == unit for _, u in conv), (s['name'], s['unit'], unit)
            out.append(dict(name='mmp:%s:%s:%s' % (arch, knob, s['name']), archetype_ref=arch,
                            group_ref=ARCHETYPES[arch]['group'], param=knob, unit=unit,
                            value=conv[0][0], low=conv[1][0], high=conv[2][0],
                            printed_value=s['value'], printed_low=s['low'], printed_high=s['high'],
                            printed_unit=s['unit'], project_ref=s['project_ref'],
                            spec_ref=s['name'], source=s['source'], quote=s['quote'], is_prior=True,
                            provenance_id=PROV, notes=HP_NOTE if PRINTED.get(s['unit']) == 'hp' else ''))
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
