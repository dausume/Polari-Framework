"""
@module resources.resources_page

`/display/resources/training` - Training plans (aic-9): the no-code screen of the AI-capacity arc. Pick a saved
plan, press Evaluate, and read what it comes to: train from scratch / fine-tune / run, each feasible and practical
(graded: practical, practical-slow, impractical), its time and cost, and its time-cost trade-off - as a table and as
a graph of every option on record (days across, dollars up). Save a new plan with the form. Generic tables, a
door-form, a seeded graph and seeded solutions only: the answers are rows (TrainingPlanEvaluation,
TrainingPlanOption), served by the engine's own API.
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _table

_P = '{scope:plan}'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


_SAVE_FIELDS = (('name', 'Plan name'), ('model_name', 'What it is (optional)'), ('params', 'Model size, params (e.g. 1e9)'),
                ('substrate_kind', 'Trains on: offer | node | isle | benchmark | cluster'),
                ('substrate', 'The offer / node / benchmark / cluster members'), ('count', 'Copies (1)'),
                ('link_gbps', 'Network between them, Gb/s (1)'), ('sync_every', 'Steps between syncs (1; 8 = local SGD)'),
                ('practical_days', 'Practical within, days (14)'), ('slow_factor', 'Practical-slow up to this x (2)'),
                ('usd_per_day', 'What a day sooner is worth, USD (blank = not weighed)'),
                ('link_efficiency', 'Share of the link a sync gets (0.9 wired; 0.26 measured on WiFi)'))
_SAVE = {'fields': [{'name': n, 'label': l} for n, l in _SAVE_FIELDS],
         'action': _run('resources-run-training-plan-record', 'Save the plan', {n: '{%s}' % n for n, _l in _SAVE_FIELDS}),
         'submit_label': 'Save the plan', 'success_text': 'Saved - pick it in the table and press Evaluate.'}


def _graph_config():
    """GraphConfigData for the trade-off dot graph; keys as the frontend model (showLegend, a real aggregation)."""
    return {'renderStyle': 'dot', 'xDimension': 'days', 'yDimensions': ['usd'], 'seriesColors': ['#2e6fbd'],
            'options': {'width': 800, 'height': 360, 'marginTop': 20, 'marginRight': 30, 'marginBottom': 40,
                        'marginLeft': 70, 'showLegend': False, 'showGrid': True,
                        'xLabel': 'days of continuous running (buffered)', 'yLabel': 'cost, USD (buffered)'},
            'aggregation': {'enabled': False, 'strategy': 'average'}}


SEED_RESOURCES_GRAPHS = [{
    'name': 'resources-training-trade-off',
    'description': 'One dot = one way to do the picked plan\'s job (an offer at 1, 2 or 4 copies, the plan itself '
                   'included): its time across and its cost up. Down and to the left is better; a dot with no other '
                   'dot both below and to its left is on the frontier. Rentals are priced for the one job and leave '
                   'nothing; bought cards stay.',
    'source_class': 'TrainingPlanOption',
    'definition': _json.dumps({'graphConfig': _graph_config()})}]

SEED_RESOURCES_PAGE_DISPLAYS = [_page(
    'resources-training', 'resources/training',
    'Training plans: how big a model this compute can train from scratch, fine-tune and run - in AI units, with a '
    '1.2x buffer - and whether it is feasible at all (given any time) and, apart from that, practical. Practical is '
    'graded: within practical_days; practical-slow up to slow_factor x it (worth it when it costs less); then '
    'impractical. The trade-off puts the plan among every option on record, so cost and time are weighed by you '
    '(or by a day rate you give), not by a cut-off.',
    'TrainingPlan',
    [_row(0, [_table('training-plans', 0, 8, 'Plans - click one, then Evaluate', 'TrainingPlan',
                     columns='name,model_name,params,substrate_kind,substrate,count,link_gbps,sync_every,'
                             'practical_days,slow_factor,usd_per_day',
                     select_field='name', select_scope='plan', selected_value=_P, searchable=True,
                     row_action=_run('resources-run-training-plan-evaluate', 'Evaluate', dict(plan='{name}')),
                     description='One row = one training plan: a model size on a substrate (an offer, a node, the '
                                 'isle, a measured benchmark, or a cluster). Evaluate writes what it comes to below.'),
              _component('training-plan-save', 1, 4, 'Save a plan', 'door-form', _SAVE,
                         description='Blank fields keep the defaults. A cluster lists members: '
                                     'offer:buy-rtx-3090-used*2, benchmark:box.')], min_height=300),
     _row(1, [_table('training-evaluation', 0, 12, 'What it comes to', 'TrainingPlanEvaluation',
                     columns='params,substrate,train_feasible,train_practical,train_time,train_usd,finetune_feasible,'
                             'finetune_practical,finetune_time,run_feasible,run_practical,run_tokens_per_s,'
                             'evaluated_at',
                     filter_field='plan_name', filter_value=_P, empty_text='Pick a plan and press Evaluate.',
                     description='Three verdicts: TRAIN from scratch (ATU), FINE-TUNE a pretrained model of that size '
                                 '(QLoRA, AFTU), RUN it (AIU). Feasible = at all, given any time; practical = worth '
                                 'doing as asked. Costs in USD with the buffer (0 = not priced).'),
              ]),
     _row(2, [_table('training-trade-off-words', 0, 12, 'The trade-off', 'TrainingPlanEvaluation',
                     columns='trade_off,cheapest_practical,cheapest_rented,best_weighed,train_why,cost_note',
                     filter_field='plan_name', filter_value=_P, empty_text='Pick a plan and press Evaluate.',
                     description='What beats it (faster and no dearer, or cheaper and no slower), the cheapest option '
                                 'that is plainly practical and what it saves or costs, and the cheapest rental.')]),
     _row(3, [_component('training-trade-off-graph', 0, 6, 'Time against cost', 'named-graph-panel',
                         {'graphName': 'resources-training-trade-off', 'filterField': 'plan_name',
                          'filterValue': _P, 'refreshKey': '{scope:rev}'},
                         description='The picked plan\'s options: down and to the left is better.'),
              _table('training-options', 1, 6, 'Every option, fastest first', 'TrainingPlanOption',
                     columns='option,kind,time_text,usd,practical,frontier,frontier_to_own,weighed_usd,is_current',
                     filter_field='plan_name', filter_value=_P, empty_text='Pick a plan and press Evaluate.',
                     searchable=True,
                     description='frontier: nothing is both faster and no dearer. frontier_to_own: the same among '
                                 'bought options only. weighed_usd: cost + days x the plan\'s usd_per_day.')],
          min_height=380),
     _row(4, [_table('compute-offers', 0, 12, 'Compute on record - with sources', 'ComputeOffer',
                     columns='name,kind,gpu_name,memory_gb,tflops_bf16,backend,price,currency,needs_host,host_price,'
                             'verified,source,read_on', searchable=True,
                     description='One row = one way to get compute: rent by the hour or month, or buy. '
                                 'verified = the figures were read from the maker\'s own document.')])],
    title='Training plans',
    scope_query=['plan'])]

for _display in SEED_RESOURCES_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
