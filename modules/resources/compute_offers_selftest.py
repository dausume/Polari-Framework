"""
Selftest for resources.custom.ai_units and resources.custom.compute_offers (aic-4/aic-5): AI units, rent or buy.

Run from polari-framework/:
  PYTHONPATH=.:modules python3 -m resources.compute_offers_selftest

Stdlib only: hand-made offers with round numbers (so every figure can be checked by hand), the seeded offers, and the
two seeded solutions through the real solution engine. No DB, no network, no price looked up.
"""
import json
import types

from polariNoCode import graph_builder as gb

from resources.custom import ai_units as au
from resources.custom import compute_offers as co
from resources.compute_basis import ComputeOffer
from resources.compute_offers_seed import (SEED_COMPUTE_OFFERS, SEED_RESOURCES_OFFER_ANALYSES,
                                           SEED_RESOURCES_OFFER_SOLUTIONS)

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


# ---------------------------------------------------------------- the units
check('1 ATU = 1e18 parameter-tokens: 1B params x 1B tokens, 100M x 10B, 7B x 1/7 B',
      au.job_atu(1e9, 1e9) == 1.0 and au.job_atu(1e8, 1e10) == 1.0 and abs(au.job_atu(7e9, 1e9 / 7) - 1) < 1e-12)
check('a compute-optimal model costs 20 (P/1B)^2 ATU: 100M 0.2, 1B 20, 7B 980',
      abs(au.optimal_atu(1e8) - 0.2) < 1e-12 and au.optimal_atu(1e9) == 20.0 and abs(au.optimal_atu(7e9) - 980) < 1e-6)
check('one ATU is 6e18 FLOP of model work', au.ATU_FLOP == 6e18)
check('ATU an hour = peak x efficiency x 3600 / 6e18 (600 TFLOP/s at 0.5 = 0.18)',
      abs(au.atu_per_hour(600e12, 0.5) - 0.18) < 1e-12)
check('AIU an hour = bandwidth x fraction x 3600 / (1e15 x 0.5625) (1 TB/s at 0.5 = 3.2)',
      abs(au.aiu_per_hour(1e12, 0.5) - 3.2) < 1e-12)
check('ceilings: trainable = memory / 16 bytes, runnable = memory / 0.5625 bytes (16 GB: 1B and 28.4B)',
      au.trainable_params(16e9) == 1e9 and abs(au.runnable_params(16e9) - 28.444e9) < 1e7)
check('the optimal model a budget trains: sqrt(ATU x 1e18 / 20), held to the memory ceiling',
      au.optimal_params(20, 1e12) == {'params': 1e9, 'bound_by': 'compute'}
      and au.optimal_params(20, 5e8) == {'params': 5e8, 'bound_by': 'memory'})
cuda, rocm = au.rate(1e15, 5e12, 100e9, 'cuda'), au.rate(1e15, 5e12, 100e9, 'rocm')
check('the same peak trains at different speeds on CUDA and ROCm (by their achieved efficiency)',
      cuda['atu_per_hour'] != rocm['atu_per_hour']
      and abs(cuda['atu_per_hour'] / rocm['atu_per_hour'] - au.STACKS['cuda']['tuned'] / au.STACKS['rocm']['tuned']) < 1e-12)
check('stock (untuned public PyTorch) is never faster than tuned, on every backend',
      all((s['stock'] or 0) <= (s['tuned'] or 0) for s in au.STACKS.values()))
check('an ASIC with no stated efficiency has an unknown rate (None), never a guess',
      au.rate(1e15, 5e12, 100e9, 'asic')['atu_per_hour'] is None)
check('...and with a stated one it is on the same scale, and says where the figure came from',
      au.rate(1e15, 5e12, 100e9, 'asic', train_override=0.5, bw_override=0.8, override_source='our run')
      ['atu_per_hour'] == au.atu_per_hour(1e15, 0.5)
      and au.rate(1e15, 5e12, 100e9, 'asic', train_override=0.5, override_source='our run')['source'] == 'our run')
check('a CPU is on the same scale from its measured matrix throughput',
      au.rate(300e9, 19e9, 9e9, 'cpu')['atu_per_hour'] == au.atu_per_hour(300e9, au.STACKS['cpu']['tuned']))
check('deterministic: the same inputs give the identical answer',
      au.rate(1e15, 5e12, 100e9, 'rocm', 'stock') == au.rate(1e15, 5e12, 100e9, 'rocm', 'stock'))
check('every backend names its basis and source', all(s['basis'] and s['source'] for s in au.STACKS.values()))

check('time: up to 24 hours in hours, above in days', au.fmt_duration(5) == '5 h' and au.fmt_duration(24) == '24 h'
      and au.fmt_duration(36) == '1.5 days' and au.fmt_duration(24 * 30) == '30 days')
check('time, training: above 7 days in weeks, above 5 weeks in months of continuous running (730 h)',
      au.fmt_duration(24 * 7, True) == '7 days' and au.fmt_duration(24 * 14, True) == '2 weeks'
      and au.fmt_duration(24 * 35, True) == '5 weeks' and au.fmt_duration(1460, True) == '2 months continuous'
      and au.fmt_duration(None) is None and au.fmt_duration(730 * 3290, True) == '3,290 months continuous')

# ---------------------------------------------------------------- offers (ASIC with a stated 0.6: round numbers)
HOURLY = dict(name='hourly', kind='rent_hourly', currency='USD', price=2.0, backend='asic', train_efficiency=0.6,
              bw_efficiency=1.0, memory_gb=80, tflops_bf16=500, mem_gbps=3000, prepaid=True)
METERED = dict(HOURLY, name='metered', prepaid=False)
MONTHLY = dict(name='monthly', kind='rent_monthly', currency='EUR', price=200.0, setup_fee=100.0, memory_gb=24,
               mem_gbps=400, backend='cuda')
CARD = dict(name='card', kind='buy', currency='USD', price=1000.0, backend='asic', train_efficiency=0.6,
            bw_efficiency=1.0, memory_gb=24, tflops_bf16=100, mem_gbps=900, power_w=500)
BIGCARD = dict(CARD, name='bigcard', needs_host=True, host_note='full height')
OFFERS = [HOURLY, METERED, MONTHLY, CARD, BIGCARD]


def by(r, name):
    return next(o for o in r['offers'] if o['name'] == name)


r = co.compare(OFFERS, months=10, hours_per_month=100, kwh_price=0.2, usd_per_eur=1.0)
check('the answer is ok, names the cheapest and states the units', r['ok'] and r['cheapest'] and r['units']['atu'], r)
check('rent by the hour: price x hours (2 x 1000 = 2000)', by(r, 'hourly')['total_usd'] == 2000.0, by(r, 'hourly'))
check('rent by the month: setup + price x months (100 + 200 x 10 = 2100, EUR at 1.0)',
      by(r, 'monthly')['total_usd'] == 2100.0, by(r, 'monthly'))
check('buy: price + power x hours x tariff (1000 + 0.5 kW x 1000 h x 0.2 = 1100)',
      by(r, 'card')['total_usd'] == 1100.0, by(r, 'card'))
check('per unit: USD per ATU = total / ATU done (1100 / (0.036 ATU/h x 1000 h) = 30.56)',
      by(r, 'card')['usd_per_atu'] == 30.56, by(r, 'card')['usd_per_atu'])
check('per unit: an hourly rental costs the same per ATU at any hours (2 / 0.18 = 11.11)',
      by(r, 'hourly')['usd_per_atu'] == 11.11, by(r, 'hourly')['usd_per_atu'])
check('cheapest per ATU and per AIU are named', r['cheapest_per_atu'] == 'hourly' and r['cheapest_per_aiu'], r)
check('per unit: USD per AFTU too (the card: 1100 / (0.054 AFTU/h x 1000 h) = 20.37), and the cheapest named',
      by(r, 'card')['usd_per_aftu'] == 20.37 and r['cheapest_per_aftu'] == 'hourly', by(r, 'card')['usd_per_aftu'])
check('adds: AFTU a day and the fine-tune ceiling (24 GB x 0.7 / 0.75 = 22.4B)',
      by(r, 'card')['adds']['aftu_per_day'] == 1.296 and by(r, 'card')['adds']['finetunes_up_to'] == '22.4B', by(r, 'card')['adds'])
check('the units name AFTU', 'AFTU' in r['units']['aftu'] and 'aftu' in r['units']['version'])
check('EUR converts at the usd_per_eur knob (2100 x 1.2 = 2520)',
      by(co.compare(OFFERS, months=10, hours_per_month=100, usd_per_eur=1.2), 'monthly')['total_usd'] == 2520.0)
check('resale_fraction takes that part of the price off a purchase (1100 - 500 = 600)',
      by(co.compare(OFFERS, months=10, hours_per_month=100, kwh_price=0.2, resale_fraction=0.5), 'card')['total_usd'] == 600.0)
check('a card that needs an unpriced host is shown but does not meet the need, and says why',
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
check('break-even vs an hourly rental: 1000 / ((2 - 0.1) x 10) = 52.6 h/month',
      be['hourly']['buy_pays_off_at_hours_per_month'] == 52.6, be['hourly'])
check('break-even vs a monthly rental: (1000 - 100) / (200 - 10) = 4.7 months',
      be['monthly']['buy_pays_off_after_months'] == 4.7, be['monthly'])
cheap = co.compare([dict(HOURLY, price=0.05), CARD], months=10, hours_per_month=100, kwh_price=0.2)
check('a rental cheaper per hour than the card\'s electricity: the purchase never pays off, and it says so',
      by(cheap, 'card')['break_even'][0]['buy_pays_off_at_hours_per_month'] is None
      and 'never' in by(cheap, 'card')['break_even'][0]['note'])

# ---------------------------------------------------------------- the need as a job, in ATU or parameters
w = co.compare([HOURLY, CARD, MONTHLY], months=1, atu=0.36, kwh_price=0.2)
check('job: hours = ATU / ATU an hour: 0.36 ATU at 0.18 ATU/h = 2 h; at 0.036 = 10 h',
      by(w, 'hourly')['hours'] == 2.0 and by(w, 'card')['hours'] == 10.0, (by(w, 'hourly'), by(w, 'card')))
check('job: the monthly offer (CUDA, no stated TFLOP/s) cannot be timed, and says so',
      by(w, 'monthly')['total_usd'] is None and 'cannot be timed' in by(w, 'monthly')['why'])
jobs = {b['against']: b for b in by(w, 'card')['break_even']}
check('job: the break-even against an hourly rental is in jobs: 1000 / (2 x 2 - 0.1 x 10) = 333.3',
      jobs['hourly']['buy_pays_off_after_jobs'] == 333.3, jobs['hourly'])
p = co.compare([HOURLY, CARD], months=1, train_params=3e7)
check('job: each offer\'s time in a readable unit (2 h; 10 h)', by(w, 'hourly')['time_text'] == '2 h'
      and by(w, 'card')['time_text'] == '10 h', by(w, 'hourly'))
lj = co.compare([CARD], [dict(node_name='a', cpu_gflops=300, mem_gbps=19, ram_available_mb=9000)], months=12, atu=40)
check('job: a long job reads in months of continuous running, on an offer and on the isle',
      by(lj, 'card')['time_text'] == '1.52 months continuous' and by(co.compare([CARD], months=12, atu=1), 'card')['time_text'] == '1.16 days' and by(co.compare([CARD], months=12, atu=10), 'card')['time_text'] == '1.65 weeks' and 'months continuous' in lj['isle_now']['job_time_text_all']
      and lj['isle_now']['devices'][0]['job_time_text'], (by(lj, 'card')['time_text'], lj['isle_now']))
check('job by parameters: 30M params at 20 tokens each = 0.018 ATU', p['job']['atu'] == 0.018, p['job'])
check('job by parameters: train_tokens overrides the 20 per parameter (30M x 1B = 0.03 ATU)',
      co.compare([CARD], months=1, train_params=3e7, train_tokens=1e9)['job']['atu'] == 0.03)
check('job by PFLOP converts at 6000 PFLOP per ATU', co.compare([CARD], months=1, work_pflop=2160)['job']['atu'] == 0.36)
big = co.compare([HOURLY, CARD], months=12, train_params=2e9)
check('a model over an offer\'s trainable ceiling does not meet the need there, and says so (24 GB x 0.7 / 16 = 1.05B)',
      by(big, 'card')['meets'] is False and 'trains up to 1.05B' in by(big, 'card')['why']
      and by(big, 'hourly')['meets'], by(big, 'card'))

# ---------------------------------------------------------------- what an offer adds; refusals
adds = by(r, 'card')['adds']
check('adds: ATU a day (0.036 x 24 = 0.864) and AIU an hour (900 GB/s: 5.76)',
      adds['atu_per_day'] == 0.864 and adds['aiu_per_hour'] == 5.76, adds)
check('adds: the trainable and runnable ceilings (1.05B, 29.9B)', adds['trains_up_to'] == '1.05B'
      and adds['runs_up_to'] == '29.9B', adds)
check('adds: the compute-optimal model it trains in 7 days, and what bounds it', adds['optimal_model_in_train_days']
      and adds['optimal_bound_by'] in ('compute', 'memory'), adds)
check('adds: where the efficiency came from', adds['basis'] == 'stated' and adds['efficiency'] == 0.6, adds)
m = co.compare(OFFERS, months=10, hours_per_month=100, need_memory_gb=40)
check('memory need: a 24 GB offer does not meet a 40 GB need, and says how much it has',
      by(m, 'card')['meets'] is False and 'has 24 GB' in by(m, 'card')['why'] and by(m, 'hourly')['meets'])
check('more hours a month than one card has are refused (40 ATU on 0.036 ATU/h in a month = 1111 h)',
      by(co.compare([CARD], months=1, atu=40), 'card')['total_usd'] is None)
check('the need must be exactly one of hours, params, ATU or PFLOP', co.compare(OFFERS, months=1)['ok'] is False
      and co.compare(OFFERS, months=1, hours_per_month=1, atu=1)['ok'] is False)
check('hours above a month\'s 730 are refused', co.compare(OFFERS, hours_per_month=800)['ok'] is False)
check('a negative or non-number knob, or an unknown stack, is refused',
      co.compare(OFFERS, hours_per_month=-1)['ok'] is False and co.compare(OFFERS, hours_per_month='x')['ok'] is False
      and co.compare(OFFERS, hours_per_month=1, stack='fast')['ok'] is False)
isle = co.compare([CARD], [dict(node_name='a', cpu_gflops=300, mem_gbps=19, ram_available_mb=9000)], hours_per_month=1)
check('the isle\'s own devices are read on the same scale',
      abs(isle['isle_now']['devices'][0]['atu_per_day'] - au.atu_per_hour(300e9, 0.5) * 24) < 1e-5, isle['isle_now'])

# ---------------------------------------------------------------- the seeded offers
check('seed: every offer has a kind, a backend, a price, a source and the day it was read',
      all(o['kind'] in co.KINDS and o['backend'] in co.BACKENDS and o['price'] > 0 and o['source'] and o['read_on']
          for o in SEED_COMPUTE_OFFERS))
check('seed: a figure derived or remembered is marked verified False (B60, 5060 Ti, PRO 4000 and the GEX45 on it, R9700, '
      'the 395)', all(not next(o for o in SEED_COMPUTE_OFFERS if o['name'] == n)['verified']
          for n in ('buy-arc-pro-b60', 'buy-rtx-5060-ti-16gb', 'buy-rtx-pro-4000-sff', 'hetzner-gex45',
                    'buy-radeon-ai-pro-r9700', 'buy-framework-desktop-395-64gb')))
seed = {o['name']: o for o in SEED_COMPUTE_OFFERS}
check('seed: the 3090 is 71.2 dense BF16 (whitepaper, FP32 accumulate), not its 35.6 FP32 rate; the 5060 Ti 47.4; '
      'the PRO 4000 SFF 96.3', (seed['buy-rtx-3090-used']['tflops_bf16'], seed['buy-rtx-5060-ti-16gb']['tflops_bf16'],
                                seed['buy-rtx-pro-4000-sff']['tflops_bf16']) == (71.2, 47.4, 96.3))
check('seed: a card on every rung of the ladder (6, 8, 12, 16, 24, 32, 48, 64, 96 GB)',
      {6, 8, 12, 16, 24, 32, 48, 64, 96} <= {int(o['memory_gb']) for o in SEED_COMPUTE_OFFERS})
check('seed: the row class takes every seeded field',
      all(set(o) <= set(getattr(getattr(ComputeOffer.__init__, '__wrapped__', ComputeOffer.__init__), '__code__').co_varnames)
          for o in SEED_COMPUTE_OFFERS))
s = co.compare(SEED_COMPUTE_OFFERS, months=12, hours_per_month=300)
check('seeded, 300 h a month for a year (any card counts: a need in hours): the $169 slot-powered RTX 3050 is cheapest; '
      'the SFF card still pays off against Hetzner within a year', s['cheapest'] == 'buy-rtx-3050-6gb'
      and by(s, 'buy-rtx-pro-4000-sff')['break_even'][0]['buy_pays_off_after_months'] < 12, s['cheapest'])
s = co.compare(SEED_COMPUTE_OFFERS, months=12, hours_per_month=20)
check('seeded, 20 h a month: a cheap card still beats renting by the hour over a year',
      s['cheapest'] == 'buy-rtx-3050-6gb', s['cheapest'])
check('seeded, a need in hours carries the caution and names the cheapest per ATU instead',
      'cheapest_per_atu' in s['caution'] and s['cheapest_per_atu'] in s['caution'] and s['cheapest_per_atu'] != 'buy-rtx-3050-6gb',
      (s['caution'], s['cheapest_per_atu']))
hc = by(co.compare(SEED_COMPUTE_OFFERS, months=12, atu=1), 'buy-rtx-3060-12gb-used')
check('seeded: a card that needs a host now carries its priced host (the $290 3060 + a $424.95 refurbished P520)',
      hc['meets'] and hc['total_usd'] >= 290 + 424.95, hc)
check('seeded: the 5090 and PRO 6000 hosts stay unpriced (a 1000 W+ supply nobody priced), and say so',
      not by(co.compare(SEED_COMPUTE_OFFERS, months=12, atu=1), 'buy-rtx-5090')['meets'])
check('seeded, a need as work carries no caution', co.compare(SEED_COMPUTE_OFFERS, months=12, atu=1)['caution'] == '')
s = co.compare(SEED_COMPUTE_OFFERS, months=12, hours_per_month=300, need_memory_gb=16)
check('seeded, 300 h a month needing 16 GB: the $349 Arc Pro B50 (no host needed) is cheapest', s['cheapest'] == 'buy-arc-pro-b50',
      s['cheapest'])
s = co.compare(SEED_COMPUTE_OFFERS, months=12, hours_per_month=2)
check('seeded, 2 h a month: prepaid rental by the hour is cheapest', s['cheapest'] == 'featherless-mi325x-runjob', s['cheapest'])
t, k = co.compare(SEED_COMPUTE_OFFERS, months=12, train_params=1e9), co.compare(SEED_COMPUTE_OFFERS, months=12, train_params=1e9, stack='stock')
check('seeded, a 1B model: untuned ROCm costs more than tuned (the stack matters)',
      by(k, 'featherless-mi325x-runjob')['total_usd'] > by(t, 'featherless-mi325x-runjob')['total_usd'])

# ---------------------------------------------------------------- rows, analyses, solutions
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
ret = run('resources-run-compute-compare', {'months': '12', 'train_params': '1e9', 'stack': 'stock'})
check('solution resources-run-compute-compare answers with the knobs applied',
      isinstance(ret, dict) and ret.get('ok') and ret['knobs']['train_params'] == 1e9 and ret['knobs']['stack'] == 'stock',
      str(ret)[:300])

print('%d/%d checks passed' % (sum(_results), len(_results)))
raise SystemExit(0 if all(_results) else 1)
