"""
@module thermal_schematics.thermal_bench_page

`/display/thermal-bench` - the THERMAL BENCH (arc tsc-3; Dustin 2026-12-12: "A Thermal Schematic and Thermal Bench is
likely something we need in general"). A configured page over the thermal_schematics rows; every table reads a row class
through the generic CRUDE door and every button runs a seeded solution. No custom door, no custom Angular.

  schematics     one row per thermal schematic (click one = scope `schematic`); Solve runs tsc-run-solve, Faults runs
                 the fault derivation over its windows (mfd-run-derive thermal=...)
  runs           the selected schematic's runs: each ambient case's node temperatures, heat flows (W and BTU/h), heater
                 duty, and every window graded
  nodes / elements of the selected schematic
  windows        every required temperature range (cells' charge ranges, fans, grease, winding classes, magnet grades,
                 the press oil limit, CTE fits) with its basis and source
  environments / element kinds

The drawing of a schematic (nodes and elements as a circuit) is a request to Codex (visualization); the bench works from
the tables first.
"""
import json as _json

from polariApiServer.module_pages_seed import _page, _row, _table

_S = '{scope:schematic}'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


SEED_THERMAL_BENCH_PAGE_DISPLAYS = [_page(
    'thermal-bench', 'thermal-bench',
    'Thermal Bench: thermal schematics - heat paths as circuits (conduction, contact, convection, radiation, fans and '
    'pumps moving air or water, heat sources, heaters on thermostats) solved at both ends of an ambient range, with every '
    'required temperature window graded: a cell that may only charge inside its range, a part that must stay under a '
    'temperature or its fit closes, oil under its limit.',
    'ThermalSchematic',
    [_row(0, [_table('thermal-schematics', 0, 12, 'Thermal schematics - click one', 'ThermalSchematic',
                     columns='name,display_name,subject_ref,environment_ref,states,gaps_json',
                     select_field='name', select_scope='schematic', selected_value=_S,
                     row_action=_run('tsc-run-solve', 'Solve', dict(schematic='{name}')),
                     row_actions=[_run('mfd-run-derive', 'Faults', dict(thermal='{name}'))],
                     empty_text='No thermal schematics yet.',
                     description='One row = one heat network for one subject. Solve = both ambient ends of its '
                                 'environment, a new run each time; Faults = the fault derivation over its windows '
                                 '(over- / under-temperature, fit closure).')], min_height=240),
     _row(1, [_table('thermal-runs', 0, 12, 'Runs of the selected schematic', 'ThermalRun',
                     columns='seq,environment_ref,mode,verdict,windows_json,cases_json,gaps_json',
                     filter_field='schematic_ref', filter_value=_S,
                     row_action=_run('tsc-run-solve-all', 'Solve all', {}),
                     empty_text='Pick a schematic above and press Solve.',
                     description='verdict = the worst window: occurs (outside the band), near (inside, within its '
                                 'margin), clear, unknown (a value missing - never a pass). cases_json: node '
                                 'temperatures, heat flows in W and BTU/h, heater duty, per ambient end.')]),
     _row(2, [_table('thermal-nodes', 0, 5, 'Nodes (lumps at one temperature)', 'ThermalNode',
                     columns='key,display_name,part_ref,material_ref,boundary,fixed_C',
                     filter_field='schematic_ref', filter_value=_S, empty_text='Pick a schematic above.'),
              _table('thermal-elements', 1, 7, 'Elements (heat paths, sources, heaters)', 'ThermalElement',
                     columns='key,kind_ref,node_a,node_b,params_json,source_note',
                     filter_field='schematic_ref', filter_value=_S, empty_text='Pick a schematic above.')],
          css_class='side-by-side'),
     _row(3, [_table('thermal-windows', 0, 12, 'Required temperature windows', 'ThermalWindow',
                     columns='display_name,subject_ref,purpose,applies_during,t_min_C,t_max_C,given,basis,source',
                     searchable=True,
                     description='A window applies to a node by name or to every node carrying its part key; '
                                 'applies_during limits it to a state (charging). given says which ends hold; '
                                 'cte-clearance windows are derived from the core materials on each run.')]),
     _row(4, [_table('thermal-environments', 0, 5, 'Environments (ambient ranges)', 'ThermalEnvironment',
                     columns='display_name,ambient_min_C,ambient_max_C,source'),
              _table('thermal-element-kinds', 1, 7, 'Element kinds', 'ThermalElementKind',
                     columns='display_name,role,law,params_doc_json')], css_class='side-by-side')],
    title='Thermal Bench',
    scope_query=['schematic'])]

for _display in SEED_THERMAL_BENCH_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
