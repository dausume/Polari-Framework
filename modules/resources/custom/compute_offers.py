"""
@module resources.custom.compute_offers

Rent or buy (aic-4): the ways to get more AI compute than the isle has, as ComputeOffer rows, and a comparison of
them for a stated need. An offer is a rental (by the hour, prepaid, or by the month) or a purchase (a card, and the
host it needs when it cannot go in a box we have). Every price and spec on a row names its source and the day it was
read; a figure derived rather than stated says so (`verified` false).

  offers_listed(manager)                      the ComputeOffer rows
  compare_offers(manager, months, ...)        each offer against a need: does it meet it, what it costs over the
                                              horizon, what it adds (ai_capacity's rules), and buy-vs-rent break-evens
  compare(offers, months, ...)                the same over plain dicts (pure; the selftest's door)

The need (one of):
  hours_per_month     the hours the work keeps a GPU busy each month (the same hours on every offer), or
  work_pflop          the compute the work needs in all, PFLOP: hours on an offer = work / (its TFLOP/s x mfu)
                      (an offer with no stated TFLOP/s cannot be timed, and says so)
and need_memory_gb (the GPU memory the work needs, 0 = any).

The cost over `months`:
  rent_hourly     price x hours                                       (prepaid: you set the credit, nothing else)
  rent_monthly    setup + price x months; refused when the hours need more than one machine (over 730 h a month)
  buy             price (+ the host when the card needs one and it is priced) + power x hours x electricity
                  - resale_fraction x price at the end (default 0: no resale counted)
  currencies      every total in USD; EUR at `usd_per_eur` (a knob: set it, it is not looked up)
  electricity     `kwh_price` USD (a knob, default 0.15: an assumption until set to the real tariff)
The break-even of a purchase against a rental: the hours a month at which the purchase costs the same over the horizon
(hourly rentals, need in hours), the number of such jobs until it does (hourly rentals, need as work_pflop), or the
months until it does (monthly rentals, at the stated hours).
Budget rule (D-mfc-12, 2026-12-23): only fixed, budgetable cost: a purchase, a flat month, or prepaid credit whose
amount we set. An offer billed by usage that can fluctuate is marked as not fitting it.
"""
import json
import math
from types import SimpleNamespace

from resources.custom import ai_capacity as ac

ROW = 'ComputeOffer'
KINDS = ('rent_hourly', 'rent_monthly', 'buy')
HOURS_PER_MONTH = 730.0
DEFAULTS = {'months': 12.0, 'hours_per_month': '', 'work_pflop': '', 'need_memory_gb': 0.0, 'kwh_price': 0.15,
            'usd_per_eur': 1.10, 'resale_fraction': 0.0, 'mfu': 0.4, 'headroom': 0.7, 'quant': 'int4',
            'min_tokens_per_s': 5.0, 'train_days': 7.0}


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


FIELDS = ('name', 'kind', 'provider', 'title', 'currency', 'price', 'setup_fee', 'gpu_name', 'gpus', 'memory_gb',
          'tflops_bf16', 'mem_gbps', 'power_w', 'needs_host', 'host_price', 'host_note', 'prepaid', 'fits_sff',
          'source', 'read_on', 'verified', 'notes')


def offers_listed(manager):
    rows = ((getattr(manager, 'objectTables', None) or {}).get(ROW) or {}).values()
    out = [{f: _g(r, f) for f in FIELDS} for r in rows]
    return {'ok': True, 'offers': sorted(out, key=lambda o: (o['kind'] or '', o['name'] or '')), 'count': len(out)}


def _f(v, default=None):
    if v in (None, ''):
        return default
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
        for key in ('months', 'need_memory_gb', 'kwh_price', 'usd_per_eur', 'resale_fraction', 'mfu', 'headroom',
                    'min_tokens_per_s', 'train_days'):
            k[key] = _f(k[key])
        k['hours_per_month'] = _f(k['hours_per_month'])
        k['work_pflop'] = _f(k['work_pflop'])
    except ValueError as exc:
        return None, str(exc)
    if (k['hours_per_month'] is None) == (k['work_pflop'] is None):
        return None, 'state the need as exactly one of hours_per_month or work_pflop'
    if k['hours_per_month'] is not None and k['hours_per_month'] > HOURS_PER_MONTH:
        return None, 'hours_per_month is above the %d hours a month has' % HOURS_PER_MONTH
    if not (k['months'] > 0 and 0 < k['mfu'] <= 1 and 0 < k['headroom'] <= 1 and k['resale_fraction'] <= 1
            and k['usd_per_eur'] > 0 and k['min_tokens_per_s'] > 0 and k['train_days'] > 0):
        return None, 'months, usd_per_eur, min_tokens_per_s, train_days > 0; mfu, headroom in (0, 1]; resale_fraction <= 1'
    if k['quant'] not in ac.QUANT:
        return None, 'quant must be one of %s' % ', '.join(ac.QUANT)
    return k, ''


def _usd(amount, currency, k):
    return amount * (k['usd_per_eur'] if str(currency).upper() == 'EUR' else 1.0)


def _adds(o, k):
    """What the offer would add, by ai_capacity's rules: the model it runs alone and the model it trains in
    train_days (None where the offer states no figure to compute it from)."""
    gpus = max(1, int(_g(o, 'gpus') or 1))
    mem = float(_g(o, 'memory_gb') or 0) * 1e9 * gpus
    gbps = float(_g(o, 'mem_gbps') or 0) * 1e9
    tf = float(_g(o, 'tflops_bf16') or 0) * 1e12 * gpus
    d = {'node': _g(o, 'name'), 'target': 'gpu', 'flops': tf * k['mfu'], 'usable_bytes': mem * k['headroom'],
         'bandwidth': gbps, 'nic_mbps': 0, 'notes': []}
    kk = {'quant': k['quant'], 'min_tokens_per_s': k['min_tokens_per_s'], 'prompt_tokens': 1000}
    run = ac._run_single(d, kk) if gbps and mem else None
    train = ac._single(d, k['train_days'] * 86400.0) if tf and mem else None
    return {'runs_params_text': run['run_params_text'] if run else None,
            'runs_tokens_per_s': run['tokens_per_s_at_that_size'] if run else None,
            'fits_bf16_text': run['per_quant']['bf16']['fits_text'] if run else None,
            'trains_params_text': train['train_params_text'] if train else None,
            'trains_bound_by': train['bound_by'] if train else None}


def _hours(o, k):
    if k['hours_per_month'] is not None:
        return k['hours_per_month'] * k['months'], ''
    tf = float(_g(o, 'tflops_bf16') or 0) * max(1, int(_g(o, 'gpus') or 1))
    if not tf:
        return None, 'states no TFLOP/s, so the work cannot be timed on it'
    return k['work_pflop'] * 1e15 / (tf * 1e12 * k['mfu']) / 3600.0, ''


def _cost(o, hours, k):
    """(total USD over the horizon, why-not or '', the parts)."""
    kind, cur = _g(o, 'kind'), _g(o, 'currency') or 'USD'
    price = float(_g(o, 'price') or 0)
    if kind == 'rent_hourly':
        return _usd(price * hours, cur, k), '', {'hours': round(hours, 1), 'rate': price}
    if kind == 'rent_monthly':
        if hours / k['months'] > HOURS_PER_MONTH + 1e-6:
            return None, 'needs %.0f hours a month, more than one machine gives (%d)' % (hours / k['months'], HOURS_PER_MONTH), {}
        setup = float(_g(o, 'setup_fee') or 0)
        return _usd(setup + price * math.ceil(k['months']), cur, k), '', {'months': math.ceil(k['months']), 'setup': setup}
    if kind == 'buy':
        if hours / k['months'] > HOURS_PER_MONTH + 1e-6:
            return None, 'needs %.0f hours a month, more than one card gives (%d)' % (hours / k['months'], HOURS_PER_MONTH), {}
        host = float(_g(o, 'host_price') or 0) if _g(o, 'needs_host') else 0.0
        if _g(o, 'needs_host') and not _g(o, 'host_price'):
            host_why = 'needs a host that is not priced (%s)' % (_g(o, 'host_note') or 'a box that can take it')
        else:
            host_why = ''
        power_kwh = float(_g(o, 'power_w') or 0) / 1000.0 * hours
        energy = power_kwh * k['kwh_price']
        resale = k['resale_fraction'] * price
        total = _usd(price + host - resale, cur, k) + energy
        return total, '', {'price': price, 'host': host, 'energy_usd': round(energy, 2), 'kwh': round(power_kwh, 1),
                           'resale': resale, 'host_unpriced': host_why}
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


def compare(offers, **knobs):
    k, why = _knobs(knobs)
    if k is None:
        return {'ok': False, 'error': why}
    if not offers:
        return {'ok': False, 'error': 'no ComputeOffer rows'}
    rows = []
    for o in offers:
        r = {'name': _g(o, 'name'), 'kind': _g(o, 'kind'), 'title': _g(o, 'title'), 'gpu_name': _g(o, 'gpu_name'),
             'memory_gb': _g(o, 'memory_gb'), 'source': _g(o, 'source'), 'read_on': _g(o, 'read_on'),
             'verified': bool(_g(o, 'verified')), 'fits_sff': bool(_g(o, 'fits_sff'))}
        r['budget_fit'], r['budget_note'] = _budget_fit(o)
        r['adds'] = _adds(o, k)
        mem = float(_g(o, 'memory_gb') or 0) * max(1, int(_g(o, 'gpus') or 1))
        r['meets_memory'] = mem >= k['need_memory_gb']
        hours, hwhy = _hours(o, k)
        if hours is None:
            r.update({'total_usd': None, 'why': hwhy})
        else:
            total, cwhy, parts = _cost(o, hours, k)
            r.update({'hours': round(hours, 1), 'total_usd': round(total, 2) if total is not None else None,
                      'per_month_usd': round(total / k['months'], 2) if total is not None else None,
                      'parts': parts, 'why': cwhy or parts.get('host_unpriced', '')})
        if not r['meets_memory']:
            r['why'] = ('has %.0f GB, the work needs %.0f GB. ' % (mem, k['need_memory_gb'])) + (r.get('why') or '')
        r['meets'] = r['meets_memory'] and r.get('total_usd') is not None and not (r.get('parts') or {}).get('host_unpriced')
        rows.append((o, r))
    # break-evens: each purchase against each rental
    for o, r in rows:
        if r['kind'] != 'buy' or r.get('total_usd') is None:
            continue
        p0 = _usd(float(_g(o, 'price') or 0) + (float(_g(o, 'host_price') or 0) if _g(o, 'needs_host') else 0)
                  - k['resale_fraction'] * float(_g(o, 'price') or 0), _g(o, 'currency') or 'USD', k)
        e_hour = float(_g(o, 'power_w') or 0) / 1000.0 * k['kwh_price']
        evens = []
        for o2, r2 in rows:
            if r2['kind'] == 'rent_hourly' and k['work_pflop'] is not None:
                # the need is a job: compare per job (the rental may finish it in fewer hours than the card)
                if not (r2.get('hours') and r.get('hours')):
                    continue
                per_job_saving = _usd(float(_g(o2, 'price') or 0), _g(o2, 'currency') or 'USD', k) * r2['hours'] \
                    - e_hour * r['hours']
                jobs = p0 / per_job_saving if per_job_saving > 0 else None
                evens.append({'against': r2['name'], 'buy_pays_off_after_jobs': round(jobs, 1) if jobs else None,
                              'note': '' if jobs else 'never: the rental does the job for less than the card\'s electricity'})
                continue
            if r2['kind'] == 'rent_hourly':
                rate = _usd(float(_g(o2, 'price') or 0), _g(o2, 'currency') or 'USD', k)
                per_hour_saving = rate - e_hour
                h = p0 / (per_hour_saving * k['months']) if per_hour_saving > 0 else None
                evens.append({'against': r2['name'], 'buy_pays_off_at_hours_per_month': round(h, 1) if h else None,
                              'note': 'never: the rental costs less per hour than the card\'s electricity' if h is None
                              else ('above %d hours a month: not within one card' % HOURS_PER_MONTH if h > HOURS_PER_MONTH else '')})
            elif r2['kind'] == 'rent_monthly':
                monthly = _usd(float(_g(o2, 'price') or 0), _g(o2, 'currency') or 'USD', k)
                setup = _usd(float(_g(o2, 'setup_fee') or 0), _g(o2, 'currency') or 'USD', k)
                hm = (r['hours'] / k['months']) if r.get('hours') else 0.0
                saving = monthly - e_hour * hm
                m = (p0 - setup) / saving if saving > 0 else None
                evens.append({'against': r2['name'], 'buy_pays_off_after_months': round(m, 1) if m is not None else None,
                              'note': '' if m is not None else 'never at these hours'})
        r['break_even'] = evens
    out = [r for _, r in rows]
    ranked = sorted((r for r in out if r['meets']), key=lambda r: r['total_usd'])
    cheapest_fit = next((r for r in ranked if r['budget_fit']), None)
    return {'ok': True, 'knobs': k, 'offers': sorted(out, key=lambda r: (not r['meets'], r['total_usd'] if r['total_usd'] is not None else 1e18)),
            'cheapest': ranked[0]['name'] if ranked else None,
            'cheapest_within_budget_rule': cheapest_fit['name'] if cheapest_fit else None,
            'basis': 'prices and specs from each row\'s source on its read_on day (verified false = derived or '
                     'unconfirmed); electricity and the EUR rate are knobs; what an offer adds uses ai_capacity\'s '
                     'rules; estimates, not quotes'}


def compare_offers(manager, months='', hours_per_month='', work_pflop='', need_memory_gb='', kwh_price='',
                   usd_per_eur='', resale_fraction='', mfu='', quant='', min_tokens_per_s='', train_days=''):
    offers = list(((getattr(manager, 'objectTables', None) or {}).get(ROW) or {}).values())
    return compare(offers, months=months, hours_per_month=hours_per_month, work_pflop=work_pflop,
                   need_memory_gb=need_memory_gb, kwh_price=kwh_price, usd_per_eur=usd_per_eur,
                   resale_fraction=resale_fraction, mfu=mfu, quant=quant, min_tokens_per_s=min_tokens_per_s,
                   train_days=train_days)
