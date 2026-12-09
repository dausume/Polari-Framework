"""
@module materialsScience.multiphysics_adapters

mpe-1 (MULTIPHYSICS_ENGINE_PLAN.md §2.4): registry adapters that make the catalog-only cells of mpe-0 runnable through
the ONE engine calling convention, `ENGINE_REGISTRY[key](inputs: dict) -> {'ok': ...}`. The engines are untouched: each
adapter imports its engine lazily (so scale_execution stays light and a missing module is a refusal, not an import
error at boot), passes the inputs dict on by the engine's own parameter names, and normalises the return to a dict
with 'ok'.

Not adapted (they stay catalog-only and run through their own modules' analyses; recorded on the cell row):
  - engines that take a `manager` and read rows (magnetic_netlist_seed.solve_network, spice_temperature.sweep,
    esd_events.run_event, si_device.si_device_model, cnt_kwant.f3_oracle, electrothermal.settle): the registry
    convention has no manager; their analyses already exist;
  - cnt_vs_model.iv_family / cnt_tob.tob_iv: need the parameter block cnt_derive builds from several rows;
  - computelod lod3_devices.run: a whole-library characterisation, run through computelod's own analysis;
  - motors stepper_dynamics.simulate: Codex's uncommitted work (CLAUDE-CODEX-WORK-SPLIT); adapted once it lands.
"""
import importlib
import inspect

from materialsScience.engines.analytic_references import ANALYTIC_CELLS


def _call(ref, inputs, positional=()):
    """Call module:function with inputs by parameter name. Unknown keys and missing required parameters refuse,
    naming them; an engine exception is a refusal carrying its message (never a crash of the caller)."""
    mod, fn_name = ref.split(':')
    try:
        fn = getattr(importlib.import_module(mod), fn_name)
    except Exception as e:                                   # module absent on this host
        return {'ok': False, 'error': 'engine %s unavailable here: %s' % (ref, e)}
    inputs = dict(inputs or {})
    params = inspect.signature(fn).parameters
    unknown = sorted(k for k in inputs if k not in params)
    if unknown:
        return {'ok': False, 'error': 'unknown input(s) for %s: %s' % (ref, ', '.join(unknown)),
                'suggestion': {'accepted': sorted(params)}}
    missing = [n for n, p in params.items() if p.default is inspect.Parameter.empty and n not in inputs
               and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
    if missing:
        return {'ok': False, 'error': 'missing input(s) for %s: %s' % (ref, ', '.join(missing)), 'missing': missing}
    for k in positional:                                     # engines that expect tuples get them from JSON lists
        if isinstance(inputs.get(k), list):
            inputs[k] = tuple(tuple(x) if isinstance(x, list) else x for x in inputs[k])
    try:
        return fn(**inputs)
    except Exception as e:
        return {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)}


def _normalise(result, key='value'):
    if isinstance(result, dict):
        return result if 'ok' in result else {'ok': True, **result}
    if result is None:
        return {'ok': False, 'error': 'the engine returned nothing for these inputs'}
    return {'ok': True, key: result}


def _point_field(fn_name):
    """field_views point fields: inputs {point: [x,y,z] m, ...params} -> {'ok', 'B_T': [Bx,By,Bz]}."""
    def run(inputs):
        inputs = dict(inputs or {})
        point = inputs.pop('point', None)
        if not (isinstance(point, (list, tuple)) and len(point) == 3):
            return {'ok': False, 'error': 'point must be [x, y, z] in metres', 'missing': ['point']}
        res = _call('magnetics.custom.field_views:' + fn_name, {'point': point, 'params': inputs})
        if isinstance(res, dict) and res.get('ok') is False:
            return res
        if res is None:
            return {'ok': False, 'error': 'the field is singular at that point (on the source)'}
        return {'ok': True, 'B_T': list(res), 'basis': 'cartesian (x, y, z)', 'unit': 'T'}
    return run


def _thermal_rc(inputs):
    stages = inputs.get('stages')
    if not stages or any(len(s) != 2 for s in stages):
        return {'ok': False, 'error': 'stages must be [[R_K_W, tau_s], ...]', 'missing': ['stages']}
    from materialsScience.engines import thermal_rc
    try:
        stages = [(float(r), float(t)) for r, t in stages]
        out = {'ok': True, 'rth_K_W': thermal_rc.rth(stages)}
        if inputs.get('times') is not None:
            times, powers = [float(t) for t in inputs['times']], [float(w) for w in inputs.get('powers') or []]
            if len(powers) != len(times):
                return {'ok': False, 'error': 'powers must have one entry per time (powers[0] unused)'}
            out['rise_K'] = thermal_rc.junction_trajectory(stages, times, powers)
    except (TypeError, ValueError) as e:
        return {'ok': False, 'error': 'stages/times/powers must be numbers: %s' % e}
    return out


def _hertz(inputs):
    res = _call('mech.custom.contact_forces:hertz_point', inputs)
    if not isinstance(res, dict) or res.get('ok') is False:
        return _normalise(res)
    if res.get('status') != 'evaluated':
        return {'ok': False, 'error': res.get('why') or 'not evaluated', 'missing': res.get('missing', []), 'check': res}
    return {'ok': True, **res}


def _motion(inputs):
    return _normalise(_call('mech.custom.motion_engine:integrate', inputs))


#: registry key -> (callable(inputs) -> dict with 'ok', implementation_ref(s) of the engine function(s) it adapts)
ADAPTERS = {
    'analytic.dipole-field': (_point_field('dipole_field'), 'magnetics.custom.field_views:dipole_field'),
    'analytic.wire-field': (_point_field('wire_field'), 'magnetics.custom.field_views:wire_field'),
    'fem.magnetostatic-2d': (lambda i: _normalise(_call('materialsScience.engines.fem_engine:solve_magnetostatic_2d', i)),
                             'materialsScience.engines.fem_engine:solve_magnetostatic_2d'),
    'fem.axisym-magnetostatic': (lambda i: _normalise(_call(
        'materialsScience.engines.fem_axisym_magnetostatic:solve_axisym_magnetostatic', i)),
        'materialsScience.engines.fem_axisym_magnetostatic:solve_axisym_magnetostatic'),
    'fem.axisym-elasticity': (lambda i: _normalise(_call(
        'materialsScience.engines.fem_axisym_elasticity:solve_axisym_elasticity', i)),
        'materialsScience.engines.fem_axisym_elasticity:solve_axisym_elasticity'),
    'fem.axisym-heat': (lambda i: _normalise(_call('materialsScience.engines.fem_scalar_field:solve_axisym_heat', i)),
                         'materialsScience.engines.fem_scalar_field:solve_axisym_heat'),
    'fem.axisym-current': (lambda i: _normalise(_call('materialsScience.engines.fem_scalar_field:solve_axisym_current', i)),
                         'materialsScience.engines.fem_scalar_field:solve_axisym_current'),
    'fem.planar-current': (lambda i: _normalise(_call('materialsScience.engines.fem_scalar_field:solve_planar_current', i)),
                         'materialsScience.engines.fem_scalar_field:solve_planar_current'),
    'fem.heat-1d': (lambda i: _normalise(_call('materialsScience.engines.fem_scalar_field:solve_1d_heat', i)),
                    'materialsScience.engines.fem_scalar_field:solve_1d_heat'),
    # mpe-8 / mpe-9: the plunger L(x) sweep and the actuator transient that steps with it
    'table.solenoid-inductance': (lambda i: _normalise(_call(
        'materialsScience.engines.lookup_tables:solenoid_inductance_table', i)),
        'materialsScience.engines.lookup_tables:solenoid_inductance_table'),
    'lumped.solenoid-actuator': (lambda i: _normalise(_call(
        'materialsScience.engines.solenoid_actuator:simulate_actuator', i)),
        'materialsScience.engines.solenoid_actuator:simulate_actuator'),
    'fem.plate-conduction': (lambda i: _normalise(_call(
        'materialsScience.engines.fem_plate_thermal:solve_plate_conduction_2d', i, positional=('grid',))),
        'materialsScience.engines.fem_plate_thermal:solve_plate_conduction_2d'),
    'fem.plate-transient': (lambda i: _normalise(_call(
        'materialsScience.engines.fem_plate_transient:solve_plate_transient_2d', i, positional=('grid',))),
        'materialsScience.engines.fem_plate_transient:solve_plate_transient_2d'),
    'lumped.thermal-rc': (_thermal_rc, ('materialsScience.engines.thermal_rc:rth',
                                        'materialsScience.engines.thermal_rc:junction_trajectory')),
    'fem.darcy-head': (lambda i: _normalise(_call('materialsScience.engines.darcy_engine:solve_head_field',
                                                  {'payload': i})),
                       'materialsScience.engines.darcy_engine:solve_head_field'),
    'spice.deck': (lambda i: _normalise(_call('electrodevice.custom.ngspice_shared:run', i)),
                   'electrodevice.custom.ngspice_shared:run'),
    'cnt.material-values': (lambda i: _normalise(_call('cntfet.custom.cnt_bandstructure:derive_material_values', i)),
                            'cntfet.custom.cnt_bandstructure:derive_material_values'),
    'mech.motion-1dof': (_motion, 'mech.custom.motion_engine:integrate'),
    'contact.hertz-point': (_hertz, 'mech.custom.contact_forces:hertz_point'),
}


def key_for_ref(ref):
    """The registry key whose adapter runs the engine function `ref` (module:function), or ''."""
    for key, (_fn, refs) in ADAPTERS.items():
        if ref in ((refs,) if isinstance(refs, str) else refs):
            return key
    return ''


def registry_entries():
    """{key: callable} for ENGINE_REGISTRY: the adapters plus the analytic reference cells."""
    out = {k: fn for k, (fn, _ref) in ADAPTERS.items()}
    out.update({k: fn for k, (fn, _p, _d) in ANALYTIC_CELLS.items()})
    return out
