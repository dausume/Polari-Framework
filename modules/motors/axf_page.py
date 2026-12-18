"""
@module motors.axf_page

`/display/motor-axf` - the axial-flux motors in one place: pick a design, compute its model card once (a row button), then
read the stored card, its torque-speed and output-power curves, whether it can be put together, which mechanical parts are
suggested for it, which physics models it needs and its air gap per tolerance level. Generic tables, structured panels and
named graphs over seeded solutions only (no page-specific code); `?design=<name>` opens a design directly.

Why the card is a button and not a panel: the SRM card takes about 47 s on a desktop host; the panels read the STORED card
(motors-axf-stored-card), which runs no engine, so every pick is quick and the curve and the card always agree.

@consumers polariServer (seed pass - motors_page.seed_motors_pages), the motors manifest (pages)
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _table


def _graph(name, y, y_label, description):
    return {'name': name, 'source_class': 'MotorModelEntry', 'description': description, '_converge': ('definition',),
            'definition': _json.dumps({'graphConfig': {
                'renderStyle': 'lineY', 'xDimension': 'speed_rps', 'yDimensions': [y], 'seriesColors': [],
                'options': {'width': 640, 'height': 320, 'marginTop': 20, 'marginRight': 30, 'marginBottom': 50,
                            'marginLeft': 70, 'showLegend': False, 'showGrid': True,
                            'xLabel': 'speed (rev/s)', 'yLabel': y_label},
                'aggregation': {'enabled': False, 'strategy': 'average'}}})}


#: The two curves of a stored card (rows = motors-axf-stored-card's `curve`).
SEED_AXF_GRAPHS = [
    _graph('axf-card-torque-speed', 'torque_nm', 'torque (N m)',
           'Torque against speed from the stored model card (model, not measured; the conditions are on the card).'),
    _graph('axf-card-output-power', 'out_w', 'output power (W)',
           'Shaft output power against speed, P = 2 pi n T from the same curve.'),
]

_PICK = 'Pick a design in the table above.'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


def _read(item_id, index, segments, title, solution, pick='', hide='', description='', extra=''):
    """A structured panel over a solution answer for the picked design; waits (emptyText) until one is picked."""
    return _component(item_id, index, segments, title, 'api-structured-panel',
                      {'path': 'solution:%s?design={scope:design}%s' % (solution, extra), 'pick': pick,
                       'hideKeys': hide, 'title': '', 'emptyText': _PICK}, description=description)


def _chart(item_id, index, title, graph, description):
    return _component(item_id, index, 6, title, 'named-graph-panel',
                      {'graphName': graph, 'emptyText': _PICK,
                       'dataPath': 'solution:motors-run-axf-stored-card?design={scope:design}&rev=r{scope:rev}#curve'},
                      description=description)


_STORED = '&rev=r{scope:rev}'

SEED_AXF_PAGE_DISPLAYS = [_page(
    'motor-axf', 'motor-axf',
    'Axial-flux motors: every design with its model card (computed once from its row, then read), torque-speed and '
    'output-power curves, the assembly check, the suggested mechanical parts, the physics models it needs and the air '
    'gap per tolerance level. Every card is a MODEL, NOT MEASURED until test runs are entered.',
    'MotorDesignDefinition',
    [_row(0, [_table('axf-designs', 0, 12, 'Axial-flux designs', 'MotorDesignDefinition',
                     columns='name,display_name,topology,tolerance_tier',
                     filter_field='ladder_rung', filter_value='M3',
                     select_field='name', select_scope='design', selected_value='{scope:design}',
                     row_actions=[_run('motors-run-axf-card', 'Compute the card', {'design': '{name}'},
                                       then_scope={'key': 'design', 'from': 'design'})],
                     description='One row = one M3 motor design. Click a row to read it below; "Compute the card" '
                                 'runs its engine (PM or SRM, by topology) and stores the card - the SRM card takes '
                                 'about a minute. Topology: axial-dual-rotor-coreless = PM, axial-dual-stator = SRM.')],
          min_height=300),
     _row(1, [_read('axf-card', 0, 12, 'Model card (stored)', 'motors-run-axf-stored-card', pick='card', extra=_STORED,
                    description='The stored card headline. "no stored card yet" means press Compute the card.')],
          min_height=200),
     _row(2, [_chart('axf-torque', 0, 'Torque against speed', 'axf-card-torque-speed',
                     'From the stored card; conditions (bus, drive, current, winding hot) are on the card.'),
              _chart('axf-power', 1, 'Output power against speed', 'axf-card-output-power',
                     'P = 2 pi n T from the same points.')], min_height=380, css_class='side-by-side'),
     _row(3, [_read('axf-gaps', 0, 12, 'What the card does not cover', 'motors-run-axf-stored-card',
                    hide='ok,design,row,card,curve,basis', extra=_STORED,
                    description='The validity statement and the gaps, as stored with the card.')], min_height=160),
     _row(4, [_read('axf-assembly', 0, 6, 'Can it be put together?', 'motors-run-axf-assembly-check', pick='results.0',
                    description='Shaft, bearings, collars and rotor bores against each other (IS 5692 / IS 919-1 fits). '
                                'A design without mechanical parts is unknown, never buildable by default.'),
              _read('axf-suggest', 1, 6, 'Suggested mechanical parts', 'motors-run-axf-mechanical-suggest',
                    pick='results.0',
                    description='A suggestion only: shown, never written into the design.')],
          min_height=300, css_class='side-by-side'),
     _row(5, [_read('axf-regimes', 0, 6, 'Which physics models it needs', 'motors-run-axf-regime-check',
                    hide='ok,design,model_ref'),
              _read('axf-gap', 1, 6, 'Air gap per tolerance level', 'motors-run-axf-gap-stack', hide='ok,design')],
          min_height=300, css_class='side-by-side')],
    title='Axial-flux motors', scope_query=['design'])]

for _display in SEED_AXF_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
