"""
Selftest for resources.custom.compute_offers (aic-4): rent or buy.

Run from polari-framework/:
  PYTHONPATH=.:modules python3 -m resources.compute_offers_selftest

Stdlib only: hand-made offers with round numbers (so every total can be checked by hand), the seeded offers, and the
two seeded solutions through the real solution engine. No DB, no network, no price looked up.
"""
import json
import types

from polariNoCode import graph_builder as gb

from resources.custom import compute_offers as co
from resources.compute_basis import ComputeOffer
from resources.compute_offers_seed import (SEED_COMPUTE_OFFERS, SEED_RESOURCES_OFFER_ANALYSES,
                                           SEED_RESOURCES_OFFER_SOLUTIONS)

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


HOURLY = dict(name='hourly', kind='rent_hourly', currency='USD', price=2.0, memory_gb=80, tflops_bf16=500,
              mem_gbps=3000, prepaid=True)
METERED = dict(HOURLY, name='metered', prepaid=False)
MONTHLY = dict(name='monthly', kind='rent_monthly', currency='EUR', price=200.0, setup_fee=100.0, memory_gb=24,
               mem_gbps=400)
CARD = dict(name='card', kind='buy', currency='USD', price=1000.0, memory_gb=24, tflops_bf16=100, mem_gbps=900,
            power_w=500)
BIGCARD = dict(CARD, name='bigcard', needs_host=True, host_note='full height')
OFFERS = [HOURLY, METERED, MONTHLY, CARD, BIGCARD]


def by(r, name):
    return next(o for o in r['offers'] if o['name'] == name)


r = co.compare(OFFERS, months=10, hours_per_month=100, kwh_price=0.2, usd_per_eur=1.0)
check('the answer is ok and names the cheapest', r['ok'] and r['cheapest'], r)
check('rent by the hour: price x hours (2 x 1000 = 2000)', by(r, 'hourly')['total_usd'] == 2000.0, by(r, 'hourly'))
check('rent by the month: setup + price x months (100 + 200 x 10 = 2100, EUR at 1.0)',
      by(r, 'monthly')['total_usd'] == 2100.0, by(r, 'monthly'))
check('buy: price + power x hours x tariff (1000 + 0.5 kW x 1000 h x 0.2 = 1100)',
      by(r, 'card')['total_usd'] == 1100.0, by(r, 'card'))
check('EUR converts at the usd_per_eur knob (2100 x 1.2 = 2520)',
      by(co.compare(OFFERS, months=10, hours_per_month=100, usd_per_eur=1.2), 'monthly')['total_usd'] == 2520.0)
check('resale_fraction takes that part of the price off a purchase (1100 - 500 = 600)',
      by(co.compare(OFFERS, months=10, hours_per_month=100, kwh_price=0.2, resale_fraction=0.5), 'card')['total_usd'] == 600.0)
check('a card that needs an unpriced host is shown but does not count as meeting the need, and says why',
      by(r, 'bigcard')['meets'] is False and 'not priced' in by(r, 'bigcard')['why'], by(r, 'bigcard'))
check('...and once the host is priced it counts (1100 + 400 = 1500)',
      by(co.compare([dict(BIGCARD, host_price=400)], months=10, hours_per_month=100, kwh_price=0.2), 'bigcard')
      ['total_usd'] == 1500.0)
check('the cheapest that meets the need is the card here', r['cheapest'] == 'card', r['cheapest'])
check('budget rule: prepaid hourly, monthly and a purchase fit; metered hourly does not',
      by(r, 'hourly')['budget_fit'] and by(r, 'monthly')['budget_fit'] and by(r, 'card')['budget_fit']
      and not by(r, 'metered')['budget_fit'])
check('cheapest within the budget rule skips an offer that does not fit it',
      co.compare([METERED, dict(HOURLY, price=3.0)], months=1, hours_per_month=10)['cheapest_within_budget_rule'] == 'hourly')

be = {b['against']: b for b in by(r, 'card')['break_even']}
check('break-even vs an hourly rental: price / ((rate - electricity per hour) x months) = 1000 / ((2 - 0.1) x 10) = 52.6 h/month',
      be['hourly']['buy_pays_off_at_hours_per_month'] == 52.6, be['hourly'])
check('break-even vs a monthly rental: (price - setup) / (monthly - electricity a month) = 900 / (200 - 10) = 4.7 months',
      be['monthly']['buy_pays_off_after_months'] == 4.7, be['monthly'])
cheap = co.compare([dict(HOURLY, price=0.05), CARD], months=10, hours_per_month=100, kwh_price=0.2)
check('a rental cheaper per hour than the card\'s electricity: the purchase never pays off, and it says so',
      by(cheap, 'card')['break_even'][0]['buy_pays_off_at_hours_per_month'] is None
      and 'never' in by(cheap, 'card')['break_even'][0]['note'])

# the need as work
w = co.compare([HOURLY, CARD, MONTHLY], months=1, work_pflop=360, kwh_price=0.2, mfu=0.5)
check('work: hours on an offer = work / (TFLOP/s x mfu): 360 PFLOP on 500 TFLOP/s at 0.5 = 0.4 h',
      by(w, 'hourly')['hours'] == 0.4, by(w, 'hourly'))
check('work: the slower card takes 5x the hours (2 h)', by(w, 'card')['hours'] == 2.0, by(w, 'card'))
check('work: an offer with no stated TFLOP/s cannot be timed, and says so',
      by(w, 'monthly')['total_usd'] is None and 'cannot be timed' in by(w, 'monthly')['why'])
jobs = {b['against']: b for b in by(w, 'card')['break_even']}
check('work: the break-even against an hourly rental is in jobs: 1000 / (2 x 0.4 - 0.1 x 2) = 1666.7',
      jobs['hourly']['buy_pays_off_after_jobs'] == 1666.7, jobs['hourly'])

# what an offer adds, by ai_capacity's rules
adds = by(r, 'card')['adds']
check('adds: the model it runs alone (24 GB x 0.7 / 0.5625 bytes = 29.9B at int4)', adds['runs_params_text'] == '29.9B', adds)
check('adds: the model it trains in 7 days, with stated TFLOP/s', adds['trains_params_text'], adds)
check('adds: no TFLOP/s, no training ceiling (not guessed)', by(r, 'monthly')['adds']['trains_params_text'] is None)

# memory need, knobs, refusals
m = co.compare(OFFERS, months=10, hours_per_month=100, need_memory_gb=40)
check('memory need: a 24 GB offer does not meet a 40 GB need, and says how much it has',
      by(m, 'card')['meets'] is False and 'has 24 GB' in by(m, 'card')['why'] and by(m, 'hourly')['meets'])
check('more hours a month than one machine has are refused for a monthly rental and a card',
      by(co.compare([MONTHLY, CARD], months=1, work_pflop=200000, mfu=0.5), 'card')['total_usd'] is None)  # 1111 h
check('the need must be exactly one of hours or work', co.compare(OFFERS, months=1)['ok'] is False
      and co.compare(OFFERS, months=1, hours_per_month=1, work_pflop=1)['ok'] is False)
check('hours above a month\'s 730 are refused', co.compare(OFFERS, hours_per_month=800)['ok'] is False)
check('a negative or non-number knob is refused', co.compare(OFFERS, hours_per_month=-1)['ok'] is False
      and co.compare(OFFERS, hours_per_month='x')['ok'] is False)

# the seeded offers
check('seed: every offer has a kind, a price, a source and the day it was read',
      all(o['kind'] in co.KINDS and o['price'] > 0 and o['source'] and o['read_on'] for o in SEED_COMPUTE_OFFERS))
check('seed: a figure derived or remembered is marked verified False (the 3090\'s TFLOP/s, the B60\'s BF16)',
      not next(o for o in SEED_COMPUTE_OFFERS if o['name'] == 'buy-rtx-3090-used')['verified']
      and not next(o for o in SEED_COMPUTE_OFFERS if o['name'] == 'buy-arc-pro-b60')['verified'])
check('seed: the row class takes every seeded field',
      all(set(o) <= set(getattr(getattr(ComputeOffer.__init__, '__wrapped__', ComputeOffer.__init__), '__code__').co_varnames)
          for o in SEED_COMPUTE_OFFERS))
s = co.compare(SEED_COMPUTE_OFFERS, months=12, hours_per_month=300)
check('seeded, 300 h a month for a year: buying the SFF card is cheapest and pays off against Hetzner within a year',
      s['cheapest'] == 'buy-rtx-pro-4000-sff'
      and by(s, 'buy-rtx-pro-4000-sff')['break_even'][0]['buy_pays_off_after_months'] < 12, by(s, 'buy-rtx-pro-4000-sff'))
s = co.compare(SEED_COMPUTE_OFFERS, months=12, hours_per_month=20)
check('seeded, 20 h a month: prepaid rental by the hour is cheapest', s['cheapest'] == 'featherless-mi325x-runjob', s['cheapest'])

# rows, analyses, solutions
mgr = types.SimpleNamespace(objectTables={
    'ComputeOffer': {o['name']: dict(o) for o in SEED_COMPUTE_OFFERS},
    'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_RESOURCES_OFFER_ANALYSES},
    'SolutionDefinition': {x['name']: types.SimpleNamespace(**x) for x in SEED_RESOURCES_OFFER_SOLUTIONS}}, idList=[])
check('seed: two analyses pointing at functions that exist',
      all(callable(getattr(co, a['callable_ref'].split(':')[1])) for a in SEED_RESOURCES_OFFER_ANALYSES))


def run(solution, params):
    sol = next(x for x in SEED_RESOURCES_OFFER_SOLUTIONS if x['name'] == solution)
    return getattr(gb.execute(json.loads(sol['definition']), manager=mgr, params=params), 'final_return_value', None)


ret = run('resources-run-compute-offers', {})
check('solution resources-run-compute-offers lists the rows', isinstance(ret, dict) and ret.get('count') == len(SEED_COMPUTE_OFFERS), str(ret)[:200])
ret = run('resources-run-compute-compare', {'months': '12', 'hours_per_month': '300'})
check('solution resources-run-compute-compare answers with the knobs applied',
      isinstance(ret, dict) and ret.get('ok') and ret['knobs']['hours_per_month'] == 300.0, str(ret)[:300])

print('%d/%d checks passed' % (sum(_results), len(_results)))
raise SystemExit(0 if all(_results) else 1)
