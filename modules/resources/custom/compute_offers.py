"""
@module resources.custom.compute_offers

Rent or buy (aic-4, in AI units since aic-5): the ways to get more AI compute than the isle has, as ComputeOffer rows,
and a comparison of them for a stated need. Every offer, and every device the isle already has, is read on the same
deterministic scale (resources.custom.ai_units): ATU (training: 1e18 parameter-tokens) and AIU (running: 1e15
parameter-tokens decoded at int4), delivered at its ACHIEVED speed on its software stack (CUDA, ROCm, XPU, CPU, or an
ASIC with a stated figure), with its parameter ceilings (the largest model it can train, the largest it can run).

  offers_listed(manager)                      the ComputeOffer rows
  compare_offers(manager, months, ...)        each offer against a need, plus the isle's own devices in the same units
  compare(offers, isle_rows=(), months, ...)  the same over plain dicts (pure; the selftest's door)

The need (exactly one of):
  hours_per_month     the hours a month the work keeps the compute busy (the same on every offer: an hour of a slow
                      card is not an hour of a fast one, and the answer says so in `caution`), or
  train_params        a model to train, in parameters (train_tokens tokens; default 20 per parameter, compute-optimal):
                      the job is train_params x train_tokens / 1e18 ATU, and an offer must be able to hold it, or
  atu                 a training job given directly in ATU, or
  work_pflop          a training job in PFLOP of model work (converted: 1 ATU = 6000 PFLOP)
A job's hours on an offer = its ATU / the offer's ATU an hour (unknown rate: the offer cannot be timed, and says so).
need_memory_gb: the GPU memory the work needs (0 = any).

The cost over `months` (every total in USD; EUR at `usd_per_eur`, a knob):
  rent_hourly     price x GPUs x hours                                (prepaid: you set the credit, nothing else)
  rent_monthly    setup + price x months; refused when the hours need more than one machine (over 730 h a month)
  buy             price (+ the host when the card needs one and it is priced) + power x hours x electricity
                  - resale_fraction x price
  electricity     `kwh_price` USD (a knob, default 0.15: an assumption until set to the real tariff)
And per unit: USD per ATU and per AIU at the stated use (a purchase gets cheaper per unit the more it is used).
Break-evens of each purchase against each rental: hours a month (hourly rentals, need in hours), jobs (hourly rentals,
need as a job), or months (monthly rentals).
Budget rule (D-mfc-12, 2026-12-23): only fixed, budgetable cost: a purchase, a flat month, or prepaid credit whose
amount we set. An offer billed by usage that can fluctuate is marked as not fitting it.
"""
import math

from resources.custom import ai_units as au

ROW = 'ComputeOffer'
KINDS = ('rent_hourly', 'rent_monthly', 'buy')
BACKENDS = tuple(au.STACKS)
HOURS_PER_MONTH = 730.0
_MIB = 1024.0 * 1024.0
DEFAULTS = {'months': 12.0, 'hours_per_month': '', 'train_params': '', 'train_tokens': '', 'atu': '', 'work_pflop': '',
            'need_memory_gb': 0.0, 'kwh_price': 0.15, 'usd_per_eur': 1.10, 'resale_fraction': 0.0, 'headroom': 0.7,
            'stack': 'tuned', 'train_days': 7.0}
FIELDS = ('name', 'kind', 'provider', 'title', 'currency', 'price', 'setup_fee', 'gpu_name', 'gpus', 'backend',
          'memory_gb', 'tflops_bf16', 'mem_gbps', 'train_efficiency', 'bw_efficiency', 'efficiency_source', 'power_w',
          'needs_host', 'host_price', 'host_note', 'prepaid', 'fits_sff', 'source', 'read_on', 'verified', 'notes')


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values())


def offers_listed(manager):
    out = [{f: _g(r, f) for f in FIELDS} for r in _rows(manager, ROW)]
    return {'ok': True, 'offers': sorted(out, key=lambda o: (o['kind'] or '', o['name'] or '')), 'count': len(out),
            'units': [au.ATU_TEXT, au.AFTU_TEXT, au.AIU_TEXT, au.UNITS_VERSION]}


def _f(v):
    if v in (None, ''):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError('not a number: %r' % (v,))
    if math.isnan(x) or x < 0:
        raise ValueError('not a number >= 0: %r' % (v,))
    return x


def _knobs(knobs):
    k = dict(DEFAULTS)
    k.update({key: v for key, v in knobs.items() if key in DEFAULTS and v not in (None, '')})
    try:
        for key in ('months', 'hours_per_month', 'train_params', 'train_tokens', 'atu', 'work_pflop',
                    'need_memory_gb', 'kwh_price', 'usd_per_eur', 'resale_fraction', 'headroom', 'train_days'):
            k[key] = _f(k[key])
    except ValueError as exc:
        return None, str(exc)
    if k['train_tokens'] is not None and k['train_params'] is None:
        return None, 'train_tokens goes with train_params'
    given = [n for n in ('hours_per_month', 'train_params', 'atu', 'work_pflop') if k[n] is not None]
    if len(given) != 1:
        return None, 'state the need as exactly one of hours_per_month, train_params, atu or work_pflop'
    if k['hours_per_month'] is not None and k['hours_per_month'] > HOURS_PER_MONTH:
        return None, 'hours_per_month is above the %d hours a month has' % HOURS_PER_MONTH
    if not (k['months'] and k['months'] > 0 and k['usd_per_eur'] and k['train_days'] and 0 < (k['headroom'] or 0) <= 1
            and k['resale_fraction'] <= 1 and (k['train_params'] is None or k['train_params'] > 0)):
        return None, 'months, usd_per_eur, train_days, train_params > 0; headroom in (0, 1]; resale_fraction <= 1'
    if k['stack'] not in au.STACK_NAMES:
        return None, 'stack must be one of %s' % ', '.join(au.STACK_NAMES)
    if k['train_params'] is not None:
        tokens = k['train_tokens'] if k['train_tokens'] is not None else au.TOKENS_PER_PARAM_OPTIMAL * k['train_params']
        k['train_tokens'] = tokens
        k['job_atu'] = au.job_atu(k['train_params'], tokens)
    elif k['atu'] is not None:
        k['job_atu'] = k['atu']
    elif k['work_pflop'] is not None:
        k['job_atu'] = k['work_pflop'] * 1e15 / au.ATU_FLOP
    else:
        k['job_atu'] = None
    return k, ''


def _usd(amount, currency, k):
    return amount * (k['usd_per_eur'] if str(currency).upper() == 'EUR' else 1.0)


def _fmt(p):
    return au.fmt_params(p)


def _offer_units(o, k):
    gpus = max(1, int(_g(o, 'gpus') or 1))
    return au.rate(float(_g(o, 'tflops_bf16') or 0) * 1e12 * gpus, float(_g(o, 'mem_gbps') or 0) * 1e9 * gpus,
                   float(_g(o, 'memory_gb') or 0) * 1e9 * gpus * k['headroom'], _g(o, 'backend') or '', k['stack'],
                   _g(o, 'train_efficiency'), _g(o, 'bw_efficiency'), _g(o, 'efficiency_source') or '')


def _adds(units, k):
    """In units and parameters: its rates, its ceilings, and the compute-optimal model it trains in train_days."""
    opt = au.optimal_params(units['atu_per_hour'] * 24 * k['train_days'], units['trainable_params']) \
        if units['atu_per_hour'] else None
    return {'atu_per_day': _r(units['atu_per_day']), 'aftu_per_day': _r(units['aftu_per_day']),
            'aiu_per_hour': _r(units['aiu_per_hour']), 'finetunes_up_to': _fmt(units['finetunable_params']),
            'trains_up_to': _fmt(units['trainable_params']), 'runs_up_to': _fmt(units['runnable_params']),
            'optimal_model_in_train_days': _fmt(opt['params']) if opt else None,
            'optimal_bound_by': opt['bound_by'] if opt else None,
            'stack': units['stack'], 'efficiency': units['efficiency'], 'basis': units['basis'], 'source': units['source']}


def _r(x, n=4):
    return None if x is None else float('%.*g' % (n, x))


def _hours(units, k):
    if k['hours_per_month'] is not None:
        return k['hours_per_month'] * k['months'], ''
    if not units['atu_per_hour']:
        return None, 'its ATU rate is unknown (%s), so the job cannot be timed on it' % (
            'no stated TFLOP/s' if units['efficiency'] else 'no achieved efficiency for its stack')
    return k['job_atu'] / units['atu_per_hour'], ''


def _cost(o, hours, k):
    """(total USD over the horizon or None, why-not, parts)."""
    kind, cur = _g(o, 'kind'), _g(o, 'currency') or 'USD'
    price, gpus = float(_g(o, 'price') or 0), max(1, int(_g(o, 'gpus') or 1))
    per_month = hours / k['months']
    if kind == 'rent_hourly':
        return _usd(price * gpus * hours, cur, k), '', {'rate': price, 'gpus': gpus}
    if per_month > HOURS_PER_MONTH + 1e-6:
        return None, 'needs %.0f hours a month, more than one machine gives (%d)' % (per_month, HOURS_PER_MONTH), {}
    if kind == 'rent_monthly':
        setup = float(_g(o, 'setup_fee') or 0)
        return _usd(setup + price * math.ceil(k['months']), cur, k), '', {'months': math.ceil(k['months']), 'setup': setup}
    if kind == 'buy':
        host = float(_g(o, 'host_price') or 0) if _g(o, 'needs_host') else 0.0
        unpriced = ('needs a host that is not priced (%s)' % (_g(o, 'host_note') or 'a box that can take it')
                    if _g(o, 'needs_host') and not _g(o, 'host_price') else '')
        kwh = float(_g(o, 'power_w') or 0) / 1000.0 * hours
        energy = kwh * k['kwh_price']
        resale = k['resale_fraction'] * price
        return _usd(price + host - resale, cur, k) + energy, '', {
            'price': price, 'host': host, 'energy_usd': round(energy, 2), 'kwh': round(kwh, 1), 'resale': resale,
            'host_unpriced': unpriced}
    return None, 'unknown kind %r' % kind, {}


def _budget_fit(o):
    kind = _g(o, 'kind')
    if kind == 'buy':
        return True, 'one-time purchase'
    if kind == 'rent_monthly':
        return True, 'flat monthly price'
    if _g(o, 'prepaid'):
        return True, 'prepaid credit, the amount set by us'
    return False, 'billed by usage, not prepaid: does not fit the fixed-budget rule'


def isle_units(rows, k):
    """The isle's own devices (NodeComputeReading rows) on the same scale: CPU backend, the MEASURED matrix
    throughput as the peak, the measured copy bandwidth, the available memory."""
    out = []
    for r in rows:
        u = au.rate(float(_g(r, 'cpu_gflops') or 0) * 1e9, float(_g(r, 'mem_gbps') or 0) * 1e9,
                    float(_g(r, 'ram_available_mb') or 0) * _MIB * k['headroom'], 'cpu', k['stack'])
        d = dict({'node': _g(r, 'node_name'), 'busy': bool(_g(r, 'busy'))}, **_adds(u, k))
        if k['job_atu'] is not None and u['atu_per_hour']:
            d['job_time_text'] = au.fmt_duration(k['job_atu'] / u['atu_per_hour'], training=True)
            d['job_fits'] = k['train_params'] is None or u['trainable_params'] >= k['train_params']
        out.append(d)
    total = sum(d['atu_per_day'] or 0 for d in out)
    job = {}
    if k['job_atu'] is not None and total:
        # every device at once, ideally (no syncing cost): a floor on the isle's time, not a plan
        job = {'job_time_text_all': au.fmt_duration(k['job_atu'] / total * 24.0, training=True)}
    return dict(job, **{'devices': sorted(out, key=lambda d: d['node'] or ''), 'atu_per_day_all': _r(total),
            'aiu_per_hour_all': _r(sum(d['aiu_per_hour'] or 0 for d in out)),
            'aftu_per_day_all': _r(sum(d['aftu_per_day'] or 0 for d in out))})


def compare(offers, isle_rows=(), **knobs):
    k, why = _knobs(knobs)
    if k is None:
        return {'ok': False, 'error': why}
    if not offers:
        return {'ok': False, 'error': 'no ComputeOffer rows'}
    rows = []
    for o in offers:
        units = _offer_units(o, k)
        r = {'name': _g(o, 'name'), 'kind': _g(o, 'kind'), 'title': _g(o, 'title'), 'gpu_name': _g(o, 'gpu_name'),
             'backend': _g(o, 'backend'), 'memory_gb': _g(o, 'memory_gb'), 'source': _g(o, 'source'),
             'read_on': _g(o, 'read_on'), 'verified': bool(_g(o, 'verified')), 'fits_sff': bool(_g(o, 'fits_sff'))}
        r['budget_fit'], r['budget_note'] = _budget_fit(o)
        r['adds'] = _adds(units, k)
        whys = []
        mem = float(_g(o, 'memory_gb') or 0) * max(1, int(_g(o, 'gpus') or 1))
        if mem < k['need_memory_gb']:
            whys.append('has %.0f GB, the work needs %.0f GB' % (mem, k['need_memory_gb']))
        if k['train_params'] is not None and units['trainable_params'] < k['train_params']:
            whys.append('trains up to %s parameters, the model has %s' % (_fmt(units['trainable_params']),
                                                                            _fmt(k['train_params'])))
        hours, hwhy = _hours(units, k)
        total, parts = None, {}
        if hours is None:
            whys.append(hwhy)
        else:
            total, cwhy, parts = _cost(o, hours, k)
            if cwhy:
                whys.append(cwhy)
            if parts.get('host_unpriced'):
                whys.append(parts['host_unpriced'])
            r['hours'] = round(hours, 1)
            # a job is training to a stated amount: days, then weeks, then months of continuous running
            r['time_text'] = au.fmt_duration(hours, training=k['job_atu'] is not None)
        r.update({'total_usd': round(total, 2) if total is not None else None,
                  'per_month_usd': round(total / k['months'], 2) if total is not None else None, 'parts': parts})
        if total is not None and hours:
            aftu_done = (units['aftu_per_hour'] or 0) * hours
            r['usd_per_aftu'] = round(total / aftu_done, 2) if aftu_done else None
            atu_done = (units['atu_per_hour'] or 0) * hours
            aiu_done = (units['aiu_per_hour'] or 0) * hours
            r['usd_per_atu'] = round(total / atu_done, 2) if atu_done else None
            r['usd_per_aiu'] = round(total / aiu_done, 4) if aiu_done else None
        else:
            r['usd_per_atu'] = r['usd_per_aiu'] = r['usd_per_aftu'] = None
        r['why'] = '; '.join(w for w in whys if w)
        r['meets'] = not r['why']
        rows.append((o, r, units))
    for o, r, units in rows:
        if r['kind'] == 'buy' and r['total_usd'] is not None:
            r['break_even'] = _break_evens(o, r, rows, k)
    out = [r for _, r, _ in rows]
    ranked = sorted((r for r in out if r['meets']), key=lambda r: r['total_usd'])
    within = next((r for r in ranked if r['budget_fit']), None)
    best = lambda key: min((r for r in out if r['meets'] and r[key]), key=lambda r: r[key], default=None)
    return {'ok': True, 'knobs': k, 'units': {'atu': au.ATU_TEXT, 'aftu': au.AFTU_TEXT, 'aiu': au.AIU_TEXT,
                                              'version': au.UNITS_VERSION},
            'job': ({'atu': _r(k['job_atu']), 'params': _fmt(k['train_params']) if k['train_params'] else None,
                     'tokens': _fmt(k['train_tokens']) if k['train_tokens'] else None} if k['job_atu'] else None),
            'isle_now': isle_units(isle_rows, k) if isle_rows else None,
            'offers': sorted(out, key=lambda r: (not r['meets'], r['total_usd'] if r['total_usd'] is not None else 1e18)),
            'cheapest': ranked[0]['name'] if ranked else None,
            'cheapest_within_budget_rule': within['name'] if within else None,
            'cheapest_per_atu': (best('usd_per_atu') or {}).get('name'),
            'cheapest_per_aiu': (best('usd_per_aiu') or {}).get('name'),
            'cheapest_per_aftu': (best('usd_per_aftu') or {}).get('name'),
            'caution': ('a need in hours is an hour of EACH offer: a slow card does far less work in its hour than a '
                        'fast one, so the cheapest here is the cheapest to keep busy, not to get work done. For work, '
                        'read cheapest_per_atu (%s), or state the need as train_params or atu'
                        % ((best('usd_per_atu') or {}).get('name') or 'none')) if k['hours_per_month'] is not None else '',
            'basis': 'units deterministic from each row\'s numbers (%s); prices and specs from each row\'s source on its '
                     'read_on day (verified false = derived or unconfirmed); achieved efficiency per stack from '
                     'ai_units.STACKS (published or prior, each cited) unless a row states its own; electricity and the '
                     'EUR rate are knobs; estimates, not quotes' % au.UNITS_VERSION}


def _break_evens(o, r, rows, k):
    cur = _g(o, 'currency') or 'USD'
    price = float(_g(o, 'price') or 0)
    p0 = _usd(price + (float(_g(o, 'host_price') or 0) if _g(o, 'needs_host') else 0)
              - k['resale_fraction'] * price, cur, k)
    e_hour = float(_g(o, 'power_w') or 0) / 1000.0 * k['kwh_price']
    evens = []
    for o2, r2, _ in rows:
        cur2, gpus2 = _g(o2, 'currency') or 'USD', max(1, int(_g(o2, 'gpus') or 1))
        if r2['kind'] == 'rent_hourly' and k['job_atu'] is not None:
            if not (r2.get('hours') and r.get('hours')):
                continue
            saving = _usd(float(_g(o2, 'price') or 0) * gpus2, cur2, k) * r2['hours'] - e_hour * r['hours']
            jobs = p0 / saving if saving > 0 else None
            evens.append({'against': r2['name'], 'buy_pays_off_after_jobs': round(jobs, 1) if jobs else None,
                          'note': '' if jobs else 'never: the rental does the job for less than the card\'s electricity'})
        elif r2['kind'] == 'rent_hourly':
            saving = _usd(float(_g(o2, 'price') or 0) * gpus2, cur2, k) - e_hour
            h = p0 / (saving * k['months']) if saving > 0 else None
            evens.append({'against': r2['name'], 'buy_pays_off_at_hours_per_month': round(h, 1) if h else None,
                          'note': 'never: the rental costs less per hour than the card\'s electricity' if h is None
                          else ('above %d hours a month: not within one card' % HOURS_PER_MONTH if h > HOURS_PER_MONTH else '')})
        elif r2['kind'] == 'rent_monthly':
            hm = (r['hours'] / k['months']) if r.get('hours') else 0.0
            saving = _usd(float(_g(o2, 'price') or 0), cur2, k) - e_hour * hm
            m = (p0 - _usd(float(_g(o2, 'setup_fee') or 0), cur2, k)) / saving if saving > 0 else None
            evens.append({'against': r2['name'], 'buy_pays_off_after_months': round(m, 1) if m is not None else None,
                          'note': '' if m is not None else 'never at these hours'})
    return evens


def compare_offers(manager, months='', hours_per_month='', train_params='', train_tokens='', atu='', work_pflop='',
                   need_memory_gb='', kwh_price='', usd_per_eur='', resale_fraction='', headroom='', stack='',
                   train_days=''):
    return compare(_rows(manager, ROW), _rows(manager, 'NodeComputeReading'), months=months,
                   hours_per_month=hours_per_month, train_params=train_params, train_tokens=train_tokens, atu=atu,
                   work_pflop=work_pflop, need_memory_gb=need_memory_gb, kwh_price=kwh_price, usd_per_eur=usd_per_eur,
                   resale_fraction=resale_fraction, headroom=headroom, stack=stack, train_days=train_days)
