"""
@module resources.plan_evaluation_selftest

aic-9: evaluating a saved plan KEEPS its answer as rows (TrainingPlanEvaluation + TrainingPlanOption) for the
training-plans page, through the seeded solution; the page and its graph are well-formed and name only columns the
row classes have. Run: `pol modules selftest resources` or `python3 -m resources.plan_evaluation_selftest`.
"""
import inspect
import json
import types

from polariNoCode import graph_builder as gb

from resources.custom import plan_evaluation as pe
from resources.compute_basis import TrainingPlanEvaluation, TrainingPlanOption, TrainingPlan, ComputeOffer
from resources.compute_offers_seed import (SEED_COMPUTE_OFFERS, SEED_TRAINING_PLANS, SEED_RESOURCES_PLAN_ANALYSES,
                                           SEED_RESOURCES_PLAN_SOLUTIONS)
from resources.resources_page import SEED_RESOURCES_PAGE_DISPLAYS, SEED_RESOURCES_GRAPHS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


def fresh():
    return types.SimpleNamespace(objectTables={
        'ComputeOffer': {o['name']: dict(o) for o in SEED_COMPUTE_OFFERS},
        'TrainingPlan': {p['name']: dict(p) for p in SEED_TRAINING_PLANS},
        'NodeComputeReading': {}, 'AcceleratorBenchmark': {},
        'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_RESOURCES_PLAN_ANALYSES},
        'SolutionDefinition': {x['name']: types.SimpleNamespace(**x) for x in SEED_RESOURCES_PLAN_SOLUTIONS}}, idList=[])


mgr = fresh()
EX = 'example-1b-four-used-3090s'
out = pe.evaluate_plan(mgr, plan=EX, now='2026-12-28T12:00:00+00:00')
ev = mgr.objectTables['TrainingPlanEvaluation'].get(EX)
check('evaluate: the four-3090 example is written as ONE evaluation row, named as the plan', out['ok'] and ev, out)
check('evaluate: just past 14 days = practical-slow (graded), with its time and priced cost',
      ev['train_feasible'] == 'feasible' and ev['train_practical'] == 'practical-slow'
      and ev['train_time'] == '2.14 weeks' and ev['train_usd'] > 8000, ev)
check('evaluate: the trade-off in words - dominated to own, the cheapest practical, the cheapest rental',
      ev['trade_off'].startswith('dominated to own: buy-radeon-ai-pro-r9700 x2')
      and ev['cheapest_practical'].startswith('buy-rtx-pro-4000-sff x4') and 'less' in ev['cheapest_practical']
      and 'nothing kept' in ev['cheapest_rented'], (ev['trade_off'], ev['cheapest_practical']))
check('evaluate: fine-tune and run verdicts kept too', ev['finetune_feasible'] == 'feasible'
      and ev['run_feasible'] == 'feasible' and ev['run_tokens_per_s'] > 0, ev)
opts = {k: v for k, v in mgr.objectTables['TrainingPlanOption'].items() if v['plan_name'] == EX}
check('evaluate: one option row per point, named plan|option, the plan itself among them',
      out['options_written'] == len(opts) > 10 and '%s|buy-rtx-3090-used x4' % EX in opts, (out['options_written'], len(opts)))
check('evaluate: each option carries days (hours / 24), cost, its own verdict and both frontier flags',
      all(abs(o['days'] - o['hours'] / 24) < 0.01 and o['usd'] > 0 and o['practical'] and isinstance(o['frontier'], bool)
          and isinstance(o['frontier_to_own'], bool) and o['is_current'] for o in opts.values()))
check('evaluate: the frontier to own holds no rentals; 4 R9700s are on it',
      not any(o['frontier_to_own'] and o['kind'].startswith('rent') for o in opts.values())
      and opts['%s|buy-radeon-ai-pro-r9700 x4' % EX]['frontier_to_own'])
ok = pe.evaluate_plan(mgr, plan='tier-100m-one-gpu')
check('evaluate: a plainly practical plan is weighed too (the page weighs every plan)',
      ok['ok'] and ok['options_written'] > 0 and mgr.objectTables['TrainingPlanEvaluation']['tier-100m-one-gpu']['trade_off'])

# a re-evaluation after an offer is gone: its old points stay, marked not current
mgr.objectTables['ComputeOffer'].pop('buy-rtx-pro-4000-sff')
pe.evaluate_plan(mgr, plan=EX)
opts = {k: v for k, v in mgr.objectTables['TrainingPlanOption'].items() if v['plan_name'] == EX}
gone = [o for k, o in opts.items() if '|buy-rtx-pro-4000-sff' in k]
check('re-evaluate: points this evaluation did not repeat stay, is_current False; the rest are current',
      gone and not any(o['is_current'] for o in gone) and opts['%s|buy-radeon-ai-pro-r9700 x4' % EX]['is_current'])

n_eval, n_opt = len(mgr.objectTables['TrainingPlanEvaluation']), len(mgr.objectTables['TrainingPlanOption'])
for label, plan in (('no plan', ''), ('an unknown plan', 'nope'), ('a plan that does not estimate (no readings)',
                                                                  'tier-1m-any-computer')):
    r = pe.evaluate_plan(mgr, plan=plan)
    check('refuses %s and writes nothing' % label, not r['ok'] and r['error']
          and len(mgr.objectTables['TrainingPlanEvaluation']) == n_eval
          and len(mgr.objectTables['TrainingPlanOption']) == n_opt, r)
check('an infeasible plan is still evaluated, with no trade-off points',
      pe.evaluate_plan(mgr, plan='tier-7b-finetune-24gb')['options_written'] == 0
      and mgr.objectTables['TrainingPlanEvaluation']['tier-7b-finetune-24gb']['train_feasible'] == 'infeasible')
all_ = pe.evaluate_plans(fresh())
check('evaluate_plans: every saved plan answered (the isle tiers refuse without readings)',
      all_['count'] == len(SEED_TRAINING_PLANS) and sum(1 for x in all_['evaluated'] if x['ok']) == len(SEED_TRAINING_PLANS) - 3)

# through the seeded solution, as the page's Evaluate button calls it
mgr = fresh()
sol = next(x for x in SEED_RESOURCES_PLAN_SOLUTIONS if x['name'] == 'resources-run-training-plan-evaluate')
ret = getattr(gb.execute(json.loads(sol['definition']), manager=mgr, params={'plan': EX}), 'final_return_value', None)
check('solution: resources-run-training-plan-evaluate writes the rows', isinstance(ret, dict) and ret.get('ok')
      and EX in mgr.objectTables['TrainingPlanEvaluation'], str(ret)[:300])

# the page and the graph
fields = lambda C: set(inspect.signature(C.__init__).parameters) - {'self', 'manager'}
COLS = {'TrainingPlan': fields(TrainingPlan), 'TrainingPlanEvaluation': fields(TrainingPlanEvaluation),
        'TrainingPlanOption': fields(TrainingPlanOption), 'ComputeOffer': fields(ComputeOffer)}
page = SEED_RESOURCES_PAGE_DISPLAYS[0]
d = json.loads(page['definition'])
items = {i['id']: i for r in d['rows'] for i in r['items']}
check('page: /display/resources/training, a page, with a title', page.get('pageRoute') == 'resources/training'
      and page.get('isPage') and d.get('title') == 'Training plans', {k: page.get(k) for k in ('pageRoute', 'isPage')})
bad = []
for i in items.values():
    cp = i['componentProps']
    if cp['componentName'] == 'class-rows-table':
        cls, cols = cp['inputs']['className'], [c for c in cp['inputs'].get('columns', '').split(',') if c]
        bad += ['%s.%s' % (cls, c) for c in cols if c not in COLS[cls]]
        if cp['inputs'].get('filterField'):
            bad += ['%s.%s (filter)' % (cls, cp['inputs']['filterField'])] if cp['inputs']['filterField'] not in COLS[cls] else []
check('page: every table column and filter is a field of its row class', not bad, bad)
check('page: no raw JSON - only generic tables, a door-form and the named graph',
      {i['componentProps']['componentName'] for i in items.values()} == {'class-rows-table', 'door-form', 'named-graph-panel'})
pl = items['training-plans']['componentProps']['inputs']
check('page: picking a plan sets scope plan; its Evaluate button runs the seeded solution with {name}',
      pl['selectScope'] == 'plan' and pl['rowAction']['path'] == '/executeSolutionStepped'
      and pl['rowAction']['body_template']['solutionName'] == 'resources-run-training-plan-evaluate'
      and pl['rowAction']['body_template']['inputParams'] == {'plan': '{name}'})
check('page: the evaluation, words, options and graph all follow the picked plan',
      all(items[k]['componentProps']['inputs'].get('filterValue') == '{scope:plan}'
          for k in ('training-evaluation', 'training-trade-off-words', 'training-options', 'training-trade-off-graph')))
check('page: tables refresh after an action ({scope:rev}), the graph too',
      all(i['componentProps']['inputs'].get('refreshKey') == '{scope:rev}' for i in items.values()
          if i['componentProps']['componentName'] in ('class-rows-table', 'named-graph-panel')))
form = items['training-plan-save']['componentProps']['inputs']
check('page: the save form posts to the record solution with a field each, every one a TrainingPlan field',
      form['action']['body_template']['solutionName'] == 'resources-run-training-plan-record'
      and all(f['name'] in COLS['TrainingPlan'] for f in form['fields']))
g = SEED_RESOURCES_GRAPHS[0]
gc = json.loads(g['definition'])['graphConfig']
check('graph: dots of TrainingPlanOption, days across and USD up (fields that exist), showLegend + a real aggregation',
      g['source_class'] == 'TrainingPlanOption' and gc['renderStyle'] == 'dot' and gc['xDimension'] == 'days'
      and gc['yDimensions'] == ['usd'] and {'days', 'usd'} <= COLS['TrainingPlanOption']
      and 'showLegend' in gc['options'] and gc['aggregation'] == {'enabled': False, 'strategy': 'average'})
check('graph: the page asks for it by name', items['training-trade-off-graph']['componentProps']['inputs']['graphName']
      == g['name'])

print('%d/%d checks passed' % (sum(_results), len(_results)))
raise SystemExit(0 if all(_results) else 1)
