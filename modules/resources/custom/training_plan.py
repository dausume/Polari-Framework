"""
@module resources.custom.training_plan

Training plans (aic-6): one model on one substrate, estimated in AI units (resources.custom.ai_units), with a buffer
on the bare minimum, and an honest verdict on whether it can be done at all.

  plan_training(manager, plan='', **fields)   estimate a saved TrainingPlan row (by name) or fields given inline
  training_plans(manager)                     estimate every saved plan
  record_training_plan(manager, **fields)     save (or update) a plan row
  estimate(plan, offers, readings)            the pure estimate (the selftest's door)

The estimate:
  job         ATU = params x tokens / 1e18 (tokens default tokens_per_param x params); buffered = ATU x buffer (1.2)
  substrate   offer: its ATU an hour on the stack; node: its CPU from its measured reading; isle: every recorded node
              sharded together, at ai-capacity's sharded network efficiency (not the ideal sum)
  time        buffered ATU / ATU an hour, read as days / weeks / months of continuous running
  cost        offer only: hourly x hours; monthly: setup + whole months; buy: card + host + electricity
  feasible?   (first that applies)
    infeasible    it cannot hold the model to train (params x 16 bytes > usable memory): no amount of time helps;
                  the offers and nodes that could hold it are named
    unknown       its ATU rate is unknown (no stated TFLOP/s, or an ASIC with no stated efficiency)
    impractical   it could, but takes longer than practical_months of continuous running (default 12)
    over-limit    past max_days or max_usd
    feasible      none of the above
  limits      with max_days / max_usd: the largest compute-optimal model the substrate trains within them (buffered)
"""
import math

from resources.custom import ai_units as au
from resources.custom import ai_capacity as ac
from resources.custom import compute_offers as co

ROW = 'TrainingPlan'
FIELDS = ('name', 'model_name', 'params', 'tokens', 'tokens_per_param', 'substrate_kind', 'substrate', 'stack',
          'buffer', 'headroom', 'max_days', 'max_usd', 'practical_months', 'kwh_price', 'usd_per_eur', 'notes')
DEFAULTS = {'model_name': '', 'params': 0.0, 'tokens': 0.0, 'tokens_per_param': 20.0, 'substrate_kind': 'offer',
            'substrate': '', 'stack': 'tuned', 'buffer': 1.2, 'headroom': 0.7, 'max_days': 0.0, 'max_usd': 0.0,
            'practical_months': 12.0, 'kwh_price': 0.15, 'usd_per_eur': 1.10, 'notes': ''}
_NUM = ('params', 'tokens', 'tokens_per_param', 'buffer', 'headroom', 'max_days', 'max_usd', 'practical_months',
        'kwh_price', 'usd_per_eur')
_MIB = 1024.0 * 1024.0
_g = co._g


def _clean(fields):
    p = dict(DEFAULTS)
    p.update({k: v for k, v in fields.items() if k in FIELDS and v not in (None, '')})
    for k in _NUM:
        try:
            p[k] = float(p[k])
        except (TypeError, ValueError):
            return None, '%s is not a number: %r' % (k, p[k])
        if math.isnan(p[k]) or p[k] < 0:
            return None, '%s must be >= 0' % k
    if not p['params'] > 0:
        return None, 'params must be > 0'
    if p['buffer'] < 1:
        return None, 'buffer must be >= 1 (it is a margin on the bare minimum)'
    if not 0 < p['headroom'] <= 1 or not p['usd_per_eur'] > 0 or not p['practical_months'] > 0:
        return None, 'headroom in (0, 1]; usd_per_eur, practical_months > 0'
    if p['substrate_kind'] not in ('offer', 'node', 'isle'):
        return None, 'substrate_kind must be offer, node or isle'
    if p['substrate_kind'] != 'isle' and not p['substrate']:
        return None, 'name the substrate (a ComputeOffer name or a node name)'
    if p['stack'] not in au.STACK_NAMES:
        return None, 'stack must be one of %s' % ', '.join(au.STACK_NAMES)
    if not p['tokens']:
        p['tokens'] = p['tokens_per_param'] * p['params']
    if not p['tokens'] > 0:
        return None, 'tokens (or tokens_per_param) must be > 0'
    return p, ''


def _node_rate(r, p):
    return au.rate(float(_g(r, 'cpu_gflops') or 0) * 1e9, float(_g(r, 'mem_gbps') or 0) * 1e9,
                   float(_g(r, 'ram_available_mb') or 0) * _MIB * p['headroom'], 'cpu', p['stack'])


def _substrate(p, offers, readings):
    """(description, units, offer row or None, notes) or (None, why)."""
    kind, name = p['substrate_kind'], p['substrate']
    k = {'headroom': p['headroom'], 'stack': p['stack']}
    if kind == 'offer':
        o = next((x for x in offers if _g(x, 'name') == name), None)
        if o is None:
            return None, 'no ComputeOffer named %r' % name
        notes = []
        if _g(o, 'kind') == 'rent_hourly' and 'stops at 24 h' in str(_g(o, 'notes') or ''):
            notes.append('a run stops at 24 h there: the job must checkpoint and resume')
        if not _g(o, 'verified'):
            notes.append('a figure on this offer is derived or remembered: confirm it')
        return ({'kind': 'offer', 'name': name, 'backend': _g(o, 'backend'), 'title': _g(o, 'title')},
                co._offer_units(o, k), o, notes)
    if kind == 'node':
        r = next((x for x in readings if _g(x, 'node_name') == name), None)
        if r is None:
            return None, 'no compute reading for node %r (pol resources compute --record %s)' % (name, name)
        notes = ['measured while busy: this is what was free'] if _g(r, 'busy') else []
        return {'kind': 'node', 'name': name, 'backend': 'cpu'}, _node_rate(r, p), None, notes
    if not readings:
        return None, 'no compute readings recorded for the isle'
    units = [_node_rate(r, p) for r in readings]
    eff, enote = 1.0, 'ideal sum (ai-capacity gave no sharded figure)'
    try:
        cap = ac.capacity([dict(_row_dict(r)) for r in readings], days=7, headroom=p['headroom'])
        sh = (cap.get('training') or {}).get('cluster_equivalent', {}).get('sharded') or {}
        if sh.get('largest_that_fits_efficiency'):
            eff = float(sh['largest_that_fits_efficiency'])
            enote = 'sharded over the network at %.0f%% efficiency (ai-capacity)' % (eff * 100)
    except Exception as exc:                                   # noqa: BLE001 - report, do not fail the estimate
        enote = 'ideal sum (ai-capacity failed: %s)' % exc
    atu_h = sum(u['atu_per_hour'] or 0 for u in units) * eff
    merged = dict(units[0], atu_per_hour=atu_h or None, atu_per_day=atu_h * 24 or None,
                  trainable_params=sum(u['trainable_params'] for u in units), basis='prior', source=enote)
    return ({'kind': 'isle', 'name': 'isle (%d nodes)' % len(readings), 'backend': 'cpu'}, merged, None, [enote])


def _row_dict(r):
    if isinstance(r, dict):
        return r
    return {k: getattr(r, k, None) for k in ac.READING_KEYS + ('node_name', 'name', 'busy', 'observed_at')}


def _cost(o, hours, p):
    if o is None:
        return None, ''
    kind, cur = _g(o, 'kind'), _g(o, 'currency') or 'USD'
    usd = lambda x: x * (p['usd_per_eur'] if str(cur).upper() == 'EUR' else 1.0)
    price, gpus = float(_g(o, 'price') or 0), max(1, int(_g(o, 'gpus') or 1))
    if kind == 'rent_hourly':
        return usd(price * gpus * hours), ''
    if kind == 'rent_monthly':
        months = max(1, math.ceil(hours / au.HOURS_PER_MONTH_CONTINUOUS))
        return usd(float(_g(o, 'setup_fee') or 0) + price * months), ''
    if kind == 'buy':
        host = float(_g(o, 'host_price') or 0) if _g(o, 'needs_host') else 0.0
        energy = float(_g(o, 'power_w') or 0) / 1000.0 * hours * p['kwh_price']
        why = ('needs a host that is not priced (%s)' % (_g(o, 'host_note') or 'a box that can take it')
               if _g(o, 'needs_host') and not _g(o, 'host_price') else '')
        return usd(price + host) + energy, why
    return None, ''


def _hourly_usd(o, p):
    if o is None or _g(o, 'kind') != 'rent_hourly':
        return None
    cur = _g(o, 'currency') or 'USD'
    return float(_g(o, 'price') or 0) * max(1, int(_g(o, 'gpus') or 1)) * (
        p['usd_per_eur'] if str(cur).upper() == 'EUR' else 1.0)


def _could_hold(params, p, offers, readings):
    k = {'headroom': p['headroom'], 'stack': p['stack']}
    names = [_g(o, 'name') for o in offers if co._offer_units(o, k)['trainable_params'] >= params]
    names += ['node:%s' % _g(r, 'node_name') for r in readings if _node_rate(r, p)['trainable_params'] >= params]
    return names


def estimate(plan, offers=(), readings=()):
    p, why = _clean(plan)
    if p is None:
        return {'ok': False, 'error': why}
    sub = _substrate(p, list(offers), list(readings))
    if sub[0] is None:
        return {'ok': False, 'error': sub[1]}
    desc, units, offer, notes = sub
    atu = au.job_atu(p['params'], p['tokens'])
    atu_buf = atu * p['buffer']
    out = {'ok': True, 'plan': p.get('name') or '(inline)', 'model_name': p['model_name'], 'substrate': desc,
           'job': {'params': au.fmt_params(p['params']), 'tokens': au.fmt_params(p['tokens']),
                   'tokens_per_param': round(p['tokens'] / p['params'], 2), 'atu_bare': co._r(atu),
                   'buffer': p['buffer'], 'atu_buffered': co._r(atu_buf),
                   'memory_to_train_gb': round(p['params'] * au.TRAIN_BYTES_PER_PARAM / 1e9, 2)},
           'rate': {'atu_per_day': co._r(units['atu_per_day']), 'stack': p['stack'], 'efficiency': units['efficiency'],
                    'basis': units['basis'], 'source': units['source'],
                    'trains_up_to': au.fmt_params(units['trainable_params'])},
           'notes': notes, 'units': au.ATU_TEXT}
    hours = atu_buf / units['atu_per_hour'] if units['atu_per_hour'] else None
    bare_h = atu / units['atu_per_hour'] if units['atu_per_hour'] else None
    out['time'] = {'bare_text': au.fmt_duration(bare_h, True), 'buffered_text': au.fmt_duration(hours, True),
                   'buffered_hours': co._r(hours), 'buffered_days': co._r(hours / 24) if hours else None}
    cost, cwhy = _cost(offer, hours, p) if hours else (None, '')
    out['cost'] = {'usd_buffered': round(cost, 2) if cost is not None else None, 'note': cwhy}
    # feasibility, first that applies
    if units['trainable_params'] < p['params']:
        holders = _could_hold(p['params'], p, offers, readings)
        out['feasible'] = {'verdict': 'infeasible', 'why': (
            'it cannot hold %s parameters to train (%.1f GB with Adam; it has room for %s): no amount of time helps'
            % (out['job']['params'], out['job']['memory_to_train_gb'], out['rate']['trains_up_to'])),
            'could_hold_it': holders or ['none of the recorded offers or nodes']}
    elif hours is None:
        out['feasible'] = {'verdict': 'unknown', 'why': 'its ATU rate is unknown (%s)' % (
            'no stated TFLOP/s' if units['efficiency'] else 'no achieved efficiency for its stack: state one')}
    elif hours > p['practical_months'] * au.HOURS_PER_MONTH_CONTINUOUS:
        out['feasible'] = {'verdict': 'impractical', 'why': 'it fits, but takes %s, past %g months of continuous running'
                           % (out['time']['buffered_text'], p['practical_months'])}
    else:
        over = []
        if p['max_days'] and hours > p['max_days'] * 24:
            over.append('takes %s, past the %g-day deadline' % (out['time']['buffered_text'], p['max_days']))
        if p['max_usd'] and cost is not None and cost > p['max_usd']:
            over.append('costs $%.0f, past the $%.0f limit' % (cost, p['max_usd']))
        out['feasible'] = ({'verdict': 'over-limit', 'why': '; '.join(over)} if over else
                           {'verdict': 'feasible', 'why': 'fits in memory and finishes in %s (buffered)'
                            % out['time']['buffered_text']})
        if cwhy and out['feasible']['verdict'] == 'feasible':
            out['feasible']['why'] += '; ' + cwhy
    # the largest compute-optimal model within the limits (buffered)
    lim = {}
    if units['atu_per_hour']:
        if p['max_days']:
            m = au.optimal_params(units['atu_per_hour'] * p['max_days'] * 24 / p['buffer'], units['trainable_params'])
            lim['largest_in_max_days'] = {'params': au.fmt_params(m['params']), 'bound_by': m['bound_by']}
        rate_usd = _hourly_usd(offer, p)
        if p['max_usd'] and rate_usd:
            m = au.optimal_params(units['atu_per_hour'] * (p['max_usd'] / rate_usd) / p['buffer'],
                                  units['trainable_params'])
            lim['largest_in_max_usd'] = {'params': au.fmt_params(m['params']), 'bound_by': m['bound_by']}
    out['limits'] = lim
    return out


def _rows(manager, cls):
    return co._rows(manager, cls)


def plan_training(manager, plan='', **fields):
    if plan:
        row = next((r for r in _rows(manager, ROW) if _g(r, 'name') == plan), None)
        if row is None:
            return {'ok': False, 'error': 'no TrainingPlan named %r' % plan}
        base = {f: _g(row, f) for f in FIELDS}
        base.update({k: v for k, v in fields.items() if v not in (None, '')})
        fields = base
    return estimate(fields, _rows(manager, co.ROW), _rows(manager, 'NodeComputeReading'))


def training_plans(manager):
    out = [plan_training(manager, plan=_g(r, 'name')) for r in _rows(manager, ROW)]
    return {'ok': True, 'plans': sorted(out, key=lambda x: str(x.get('plan'))), 'count': len(out)}


def record_training_plan(manager, **fields):
    if not fields.get('name'):
        return {'ok': False, 'error': 'a plan needs a name'}
    p, why = _clean(fields)
    if p is None:
        return {'ok': False, 'error': why}
    keep = {f: (p[f] if f in p else fields.get(f, '')) for f in FIELDS}
    keep['name'] = fields['name']
    keep['tokens'] = float(fields.get('tokens') or 0)          # 0 stays 0: tokens_per_param decides
    table = ac._table(manager, ROW)
    row = next((r for r in table.values() if _g(r, 'name') == keep['name']), None)
    if row is None:
        if isinstance(manager, ac.SimpleNamespace):
            table[keep['name']] = dict(keep)
        else:
            from resources.objects.inventory.TrainingPlan import TrainingPlan
            TrainingPlan(manager=manager, **keep)
    else:
        for k, v in keep.items():
            row[k] = v if isinstance(row, dict) else setattr(row, k, v)
    ac._persist(manager, 'training-plan')
    return dict(plan_training(manager, plan=keep['name']), saved=keep['name'])
