"""
@module resources.custom.plan_evaluation

aic-9: evaluate a saved TrainingPlan and KEEP the answer as rows, so a no-code page can show it with generic tables
and a graph (no raw JSON, no hand-wired route): one TrainingPlanEvaluation (the three verdicts, the time, the cost,
the trade-off in words) and, when the plan is not plainly practical, one TrainingPlanOption per point of its
time-cost trade-off (the plan itself included, kind 'asked'), for every plan that is feasible.

  evaluate_plan(manager, plan)    estimate the plan (training_plan.plan_training), write its rows, return a summary
  evaluate_plans(manager)         every saved plan
Options of the plan from an earlier evaluation that this one did not repeat stay, marked is_current False.
"""
from datetime import datetime, timezone
from types import SimpleNamespace

from resources.custom import training_plan as tp
from resources.custom import ai_capacity as ac

EVAL_ROW = 'TrainingPlanEvaluation'
OPTION_ROW = 'TrainingPlanOption'
_g = tp._g


def _upsert(manager, cls_name, fields):
    table = ac._table(manager, cls_name)
    row = next((r for r in table.values() if _g(r, 'name') == fields['name']), None)
    if row is None:
        if isinstance(manager, SimpleNamespace):
            table[fields['name']] = row = dict(fields)
        else:
            if cls_name == EVAL_ROW:
                from resources.objects.inventory.TrainingPlanEvaluation import TrainingPlanEvaluation as C
            else:
                from resources.objects.inventory.TrainingPlanOption import TrainingPlanOption as C
            row = C(manager=manager, **fields)
        return row
    for k, v in fields.items():
        if isinstance(row, dict):
            row[k] = v
        else:
            setattr(row, k, v)
    return row


def _words(cp, cr):
    if cp:
        d = cp['costs_more_by_usd']
        a = '%s: %s, $%.0f (%s, %g days sooner)' % (cp['option'], cp['time'], cp['usd'],
                                                   ('$%.0f more' % d) if d > 0 else ('$%.0f less' % -d), cp['saves_days'])
    else:
        a = ''
    b = ('%s: %s, $%.0f for this one job, nothing kept' % (cr['option'], cr['time'], cr['usd'])) if cr else ''
    return a, b


def evaluate_plan(manager, plan='', now=''):
    """Estimate the saved plan and write its TrainingPlanEvaluation and, when it is feasible, a TrainingPlanOption
    for each point of its trade-off. Refuses an unknown plan or one that does not estimate, and then writes nothing."""
    plan = str(plan or '').strip()
    if not plan:
        return {'ok': False, 'error': 'plan is required (a saved TrainingPlan name)'}
    e = tp.plan_training(manager, plan=plan, _weigh='always')     # the page weighs every plan
    if not e.get('ok'):
        return {'ok': False, 'error': e.get('error', 'the plan does not estimate')}
    at = now or datetime.now(timezone.utc).isoformat(timespec='seconds')
    ft, ru, to = e.get('finetune') or {}, e.get('running') or {}, e.get('trade_off') or {}
    cp, cr = _words(to.get('cheapest_practical'), to.get('cheapest_rented'))
    cost = (e.get('cost') or {})
    _upsert(manager, EVAL_ROW, {
        'name': plan, 'plan_name': plan, 'params': e['job']['params'], 'substrate': e['substrate'].get('name', ''),
        'train_feasible': e['feasible']['verdict'], 'train_practical': e['practical']['verdict'],
        'train_time': (e.get('time') or {}).get('buffered_text') or '',
        'train_usd': float(cost.get('usd_buffered') or 0.0), 'train_why': e['practical'].get('why', ''),
        'finetune_feasible': (ft.get('feasible') or {}).get('verdict', ''),
        'finetune_practical': (ft.get('practical') or {}).get('verdict', ''),
        'finetune_time': (ft.get('time') or {}).get('buffered_text') or '',
        'run_feasible': ru.get('verdict', ''), 'run_practical': ru.get('practical', ''),
        'run_tokens_per_s': float(ru.get('tokens_per_s') or 0.0),
        'trade_off': to.get('verdict', '') if to.get('ok') else '', 'cheapest_practical': cp, 'cheapest_rented': cr,
        'best_weighed': to.get('best_weighed') or '', 'cost_note': cost.get('note') or '', 'evaluated_at': at})
    written = []
    if to.get('ok'):
        for x in to.get('options_list') or []:
            name = '%s|%s' % (plan, x['option'])
            _upsert(manager, OPTION_ROW, {
                'name': name, 'plan_name': plan, 'option': x['option'], 'kind': x['kind'], 'hours': float(x['hours']),
                'days': round(float(x['hours']) / 24.0, 2), 'time_text': x['time'], 'usd': float(x['usd']),
                'practical': x['practical'], 'frontier': bool(x['frontier']),
                'frontier_to_own': bool(x.get('frontier_to_own')), 'weighed_usd': float(x.get('weighed_usd') or 0.0),
                'is_current': True, 'evaluated_at': at})
            written.append(name)
    for r in list(ac._table(manager, OPTION_ROW).values()):          # this plan's older points: not current
        if _g(r, 'plan_name') == plan and _g(r, 'name') not in written:
            if isinstance(r, dict):
                r['is_current'] = False
            else:
                r.is_current = False
    ac._persist(manager, 'training-plan-evaluate')
    return {'ok': True, 'plan': plan, 'train': '%s · %s' % (e['feasible']['verdict'], e['practical']['verdict']),
            'time': (e.get('time') or {}).get('buffered_text'), 'usd': cost.get('usd_buffered'),
            'options_written': len(written), 'trade_off': to.get('verdict', '')}


def evaluate_plans(manager):
    out = [evaluate_plan(manager, plan=_g(r, 'name')) for r in ac._table(manager, tp.ROW).values()]
    return {'ok': True, 'count': len(out), 'evaluated': out}
