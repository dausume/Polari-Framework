"""
Selftest for resources.custom.training_plan (aic-6): a training plan estimated on its substrate, with a buffer, and
whether it is feasible at all.

Run from polari-framework/:
  PYTHONPATH=.:modules python3 -m resources.training_plan_selftest

Stdlib only: hand-made offers and readings with round numbers, the seeded example plan, and the three seeded
solutions through the real solution engine.
"""
import json
import types

from polariNoCode import graph_builder as gb

from resources.custom import ai_units as au
from resources.custom import training_plan as tp
from resources.compute_basis import TrainingPlan
from resources.compute_offers_seed import (SEED_COMPUTE_OFFERS, SEED_TRAINING_PLANS, SEED_RESOURCES_PLAN_ANALYSES,
                                           SEED_RESOURCES_PLAN_SOLUTIONS)

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


# an ASIC card at a stated 0.6 of 100 TFLOP/s: 0.036 ATU an hour; 24 GB x 0.7 / 16 = 1.05B trainable
CARD = dict(name='card', kind='buy', currency='USD', price=1000.0, backend='asic', train_efficiency=0.6,
            bw_efficiency=1.0, memory_gb=24, tflops_bf16=100, mem_gbps=900, power_w=500)
RENT = dict(name='rent', kind='rent_hourly', currency='USD', price=2.0, backend='asic', train_efficiency=0.6,
            bw_efficiency=1.0, memory_gb=80, tflops_bf16=500, mem_gbps=3000, prepaid=True, notes='stops at 24 h')
MYSTERY = dict(name='mystery', kind='rent_hourly', currency='USD', price=1.0, backend='asic', memory_gb=80,
               tflops_bf16=500)
OFFERS = [CARD, RENT, MYSTERY]
READ = [dict(node_name='a', cpu_cores=4, cpu_gflops=300, mem_gbps=19, ram_available_mb=9000, ram_total_mb=16000,
             nic_mbps=1000, load_avg=0.5, accelerators_json='[]', busy=False),
        dict(node_name='b', cpu_cores=6, cpu_gflops=300, mem_gbps=15, ram_available_mb=9000, ram_total_mb=16000,
             nic_mbps=1000, load_avg=4.0, accelerators_json='[]', busy=True)]

r = tp.estimate(dict(params=1e8, tokens=1e9, substrate='card', kwh_price=0.2), OFFERS, READ)
check('job: 100M x 1B tokens = 0.1 ATU bare; buffered x1.2 = 0.12', r['job']['atu_bare'] == 0.1
      and r['job']['atu_buffered'] == 0.12, r['job'])
check('the buffer defaults to 1.2', r['job']['buffer'] == 1.2)
check('time: bare 0.1 / 0.036 = 2.78 h; buffered 3.33 h', r['time']['bare_text'] == '2.78 h'
      and r['time']['buffered_text'] == '3.33 h', r['time'])
check('cost on a purchase: card + electricity over the buffered hours (1000 + 0.5 kW x 3.33 h x 0.2)',
      r['cost']['usd_buffered'] == round(1000 + 0.5 * (0.12 / 0.036) * 0.2, 2), r['cost'])
check('feasible: fits in memory and finishes; practical: in 14 days', r['feasible']['verdict'] == 'feasible'
      and r['practical']['verdict'] == 'practical', (r['feasible'], r['practical']))
check('tokens default to tokens_per_param x params (100M x 20 = 2B: 0.2 ATU)',
      tp.estimate(dict(params=1e8, substrate='card'), OFFERS)['job']['atu_bare'] == 0.2)
check('the buffer is a knob (1.5 x 0.1 = 0.15)',
      tp.estimate(dict(params=1e8, tokens=1e9, substrate='card', buffer=1.5), OFFERS)['job']['atu_buffered'] == 0.15)

big = tp.estimate(dict(params=3e9, substrate='card'), OFFERS, READ)
check('infeasible at any time: the card cannot hold 3B to train (48 GB with Adam), whatever the time',
      big['feasible']['verdict'] == 'infeasible' and 'no amount of time helps' in big['feasible']['why'], big['feasible'])
check('infeasible is not asked whether it is practical', big['practical']['verdict'] == 'n/a', big['practical'])
check('...and it names what could hold it (the 80 GB offers)', set(big['feasible']['could_hold_it']) == {'rent', 'mystery'},
      big['feasible'])
check('unknown: an ASIC with no stated efficiency cannot be timed, and says so',
      tp.estimate(dict(params=1e8, substrate='mystery'), OFFERS)['feasible']['verdict'] == 'unknown')
slow = tp.estimate(dict(params=1e9, substrate='card'), OFFERS)
check('FEASIBLE, PRACTICAL-SLOW: 1B on the card (3.97 weeks) is past the 14-day line but inside 2 x it: graded, '
      'not a cliff', slow['feasible']['verdict'] == 'feasible'
      and slow['practical']['verdict'] == 'practical-slow', (slow['feasible'], slow['practical']))
check('...and impractical with slow_factor 1 (the old hard line) or past 28 days (2B on the card)',
      tp.estimate(dict(params=1e9, substrate='card', slow_factor=1), OFFERS)['practical']['verdict'] == 'impractical'
      and tp.estimate(dict(params=2e9, substrate='card', count=2), OFFERS)['practical']['verdict'] == 'impractical')
check('...slow_factor under 1 is refused', not tp.estimate(dict(params=1e9, substrate='card', slow_factor=0.5), OFFERS)['ok'])
check('...and practical with a longer practical_days (30)',
      tp.estimate(dict(params=1e9, substrate='card', practical_days=30), OFFERS)['practical']['verdict'] == 'practical')
check('impractical reads its time in months of continuous running when long (1B x 2T tokens: 91 months)',
      'months continuous' in tp.estimate(dict(params=1e9, tokens=2e12, substrate='card'), OFFERS)['practical']['why'])
old = tp.estimate(dict(params=1e8, substrate_kind='isle'), OFFERS, READ)
check('100M on old clustered computers: feasible, but impractical', old['feasible']['verdict'] == 'feasible'
      and old['practical']['verdict'] == 'impractical', (old['time'], old['practical']))
dl = tp.estimate(dict(params=1e9, substrate='card', max_days=7, practical_days=60), OFFERS)
check('over-limit: feasible, past a deadline, with the largest compute-optimal model that meets it (buffered)',
      dl['feasible']['verdict'] == 'feasible' and dl['practical']['verdict'] == 'over-limit'
      and 'deadline' in dl['practical']['why']
      and dl['limits']['largest_in_max_days']['params']
      == au.fmt_params(au.optimal_params(0.036 * 7 * 24 / 1.2, 1.05e9)['params']), dl)
mu = tp.estimate(dict(params=1e9, substrate='rent', max_usd=100), OFFERS)
check('over-limit: past a money limit on an hourly rental, with the largest model the money trains',
      mu['practical']['verdict'] == 'over-limit' and 'limit' in mu['practical']['why']
      and mu['limits']['largest_in_max_usd']['params'] == au.fmt_params(au.optimal_params(0.18 * 50 / 1.2, 1e12)['params']), mu)
check('a 24-hour run limit is said', any('24 h' in n for n in mu['notes']), mu['notes'])

n = tp.estimate(dict(params=3e7, substrate_kind='node', substrate='a'), OFFERS, READ)
check('node: a node trains on its measured CPU (0.018 ATU x 1.2 / (300 GFLOP/s x 0.5))',
      n['time']['buffered_hours'] == float('%.4g' % (0.0216 / au.atu_per_hour(300e9, 0.5))), n['time'])
check('node: a busy reading is said', 'busy' in ' '.join(tp.estimate(dict(params=3e7, substrate_kind='node', substrate='b'), OFFERS, READ)['notes']))
i = tp.estimate(dict(params=1e8, substrate_kind='isle'), OFFERS, READ)
check('isle: every node sharded together, slower than the ideal sum (network efficiency from ai-capacity)',
      i['ok'] and i['rate']['atu_per_day'] < 2 * au.atu_per_hour(300e9, 0.5) * 24 and 'efficiency' in i['rate']['source'], i)
check('isle: memory adds up when sharded (two nodes hold more than one)',
      tp.estimate(dict(params=7e8, substrate_kind='isle'), OFFERS, READ)['feasible']['verdict'] != 'infeasible'
      and tp.estimate(dict(params=7e8, substrate_kind='node', substrate='a'), OFFERS, READ)['feasible']['verdict'] == 'infeasible')
for bad, why in ((dict(params=0, substrate='card'), 'params'), (dict(params=1e8, substrate='card', buffer=0.9), 'buffer'),
                 (dict(params=1e8, substrate='nope'), 'no ComputeOffer'), (dict(params=1e8, substrate_kind='node', substrate='z'), 'no compute reading'),
                 (dict(params=1e8, substrate_kind='moon', substrate='x'), 'substrate_kind'), (dict(params=1e8, substrate='card', stack='x'), 'stack')):
    res = tp.estimate(bad, OFFERS, READ)
    check('refused: %s' % why, res['ok'] is False and why in res['error'], res)

# running (AIU), judged apart from training (ATU)
ru = tp.estimate(dict(params=1e9, substrate='card', run_substrate_kind='node', run_substrate='a'), OFFERS, READ)['running']
check('run: on its own substrate (a node), apart from where it trains', ru['on']['name'] == 'a', ru)
check('run: the highest precision that fits and is fast enough: 1B at bf16 = 2 GB, 19 GB/s / 2 GB = 9.5 tokens/s',
      ru['verdict'] == 'feasible' and ru['quant'] == 'bf16' and ru['tokens_per_s'] == 9.5, ru)
ru = tp.estimate(dict(params=1e9, substrate='card', run_substrate_kind='node', run_substrate='a', min_tokens_per_s=12),
                 OFFERS, READ)['running']
check('run: a faster floor moves it to a lower precision (int8: 19 tokens/s)', ru['quant'] == 'int8'
      and ru['tokens_per_s'] == 19.0, ru)
ru = tp.estimate(dict(params=1e9, substrate='card', run_substrate_kind='node', run_substrate='a', min_tokens_per_s=100),
                 OFFERS, READ)['running']
check('run: too slow at every precision is feasible but impractical, not infeasible', ru['verdict'] == 'feasible'
      and ru['practical'] == 'impractical', ru)
check('run: practical when fast enough', tp.estimate(dict(params=1e9, substrate='card', run_substrate_kind='node',
      run_substrate='a'), OFFERS, READ)['running']['practical'] == 'practical')
ru = tp.estimate(dict(params=1e8, substrate='card', run_substrate='mystery', run_substrate_kind='offer'), OFFERS)['running']
check('run: an ASIC with no stated bandwidth efficiency has an unknown speed, said as unknown', ru['verdict'] == 'unknown', ru)
ru = tp.estimate(dict(params=2e10, substrate='rent', run_substrate_kind='node', run_substrate='a'), OFFERS, READ)['running']
check('run: infeasible when it cannot hold the model even at int4 (20B x 0.5625 = 11.25 GB > 6.15 GB)',
      ru['verdict'] == 'infeasible' and 'even at int4' in ru['why'], ru)
both = tp.estimate(dict(params=3e9, substrate_kind='node', substrate='a', run_substrate='rent', run_substrate_kind='offer'),
                   OFFERS, READ)
check('train and run differ: a 3B model infeasible to train on a node can still run on an offer',
      both['feasible']['verdict'] == 'infeasible' and both['running']['verdict'] == 'feasible', both['running'])
check('run: defaults to where it trains; the isle runs on its best single node (no cluster needed to run)',
      tp.estimate(dict(params=1e8, substrate_kind='isle'), OFFERS, READ)['running']['on']['name'] == 'a')
check('run: its AIU an hour is reported', tp.estimate(dict(params=1e8, substrate='card'), OFFERS)['running']['aiu_per_hour'])
check('run: a run node with no reading is unknown on both axes, never a crash',
      tp.estimate(dict(params=1e8, substrate='card', run_substrate_kind='node', run_substrate='zz'), OFFERS, READ)
      ['running'] == {'verdict': 'unknown', 'practical': 'n/a', 'why': "no compute reading for node 'zz'"})
check('refused: a run substrate kind that does not exist',
      tp.estimate(dict(params=1e8, substrate='card', run_substrate_kind='moon', run_substrate='x'), OFFERS)['ok'] is False)

# fine-tuning, the third verdict (QLoRA on a pretrained base)
ft = tp.estimate(dict(params=1e9, substrate='card'), OFFERS)['finetune']
check('fine-tune in its own unit: 1B base x 100M tokens = 0.1 AFTU; buffered 0.12', ft['aftu_bare'] == 0.1
      and ft['aftu_buffered'] == 0.12, ft)
check('fine-tune rate: 0.036 ATU/h x 6/4 = 0.054 AFTU/h (1.296 a day), its basis a prior until measured',
      ft['aftu_per_day'] == 1.296 and 'prior' in ft['rate_basis'], ft)
check('AFTU: a measured fine-tune rate wins over the derived one', au.aftu_per_hour(0.036, 0.07) == 0.07
      and abs(au.aftu_per_hour(0.036) - 0.054) < 1e-12)
check('fine-tune: 0.12 AFTU / 0.054 an hour = 2.22 h, feasible and practical', ft['time']['buffered_text'] == '2.22 h'
      and ft['feasible']['verdict'] == 'feasible' and ft['practical']['verdict'] == 'practical', ft)
check('fine-tune: the card holds a 4-bit base up to 24 GB x 0.7 / 0.75 = 22.4B', ft['finetunes_up_to'] == '22.4B', ft)
both = tp.estimate(dict(params=1e10, substrate='card'), OFFERS)
check('train and fine-tune differ: 10B is infeasible to train on the card but feasible to fine-tune',
      both['feasible']['verdict'] == 'infeasible' and both['finetune']['feasible']['verdict'] == 'feasible',
      (both['feasible'], both['finetune']['feasible']))
ft = tp.estimate(dict(params=3e10, substrate='card'), OFFERS, READ)['finetune']
check('fine-tune: infeasible when the 4-bit base does not fit (30B x 0.75 = 22.5 GB), naming what could hold it',
      ft['feasible']['verdict'] == 'infeasible' and 'rent' in ft['feasible']['could_hold_it']
      and ft['practical']['verdict'] == 'n/a', ft['feasible'])
ft = tp.estimate(dict(params=1e9, substrate='card', finetune_tokens=1e11), OFFERS)['finetune']
check('fine-tune: feasible but impractical with a lot of data (1B x 100B tokens: 7.7 weeks)',
      ft['feasible']['verdict'] == 'feasible' and ft['practical']['verdict'] == 'impractical', ft)
check('fine-tune: says its basis (QLoRA, 4/6 a prior)', 'prior' in ft['basis'])
check('fine-tune: unknown rate is unknown', tp.estimate(dict(params=1e8, substrate='mystery'), OFFERS)['finetune']
      ['feasible']['verdict'] == 'unknown')

# the memory ladder
lad = tp.memory_rungs(offers=OFFERS)
rung = {g['memory_gb']: g for g in lad['rungs']}
cell = lambda gb, params: next(c for c in rung[gb]['models'] if c['params'] == params)
check('ladder: the default rungs are 6, 8, 12, 16, 24, 32, 48, 64, 96 GB', lad['ok'] and sorted(rung) == [6, 8, 12, 16, 24, 32, 48, 64, 96], sorted(rung))
check('ladder: 6 GB trains up to 262M, fine-tunes up to 5.6B, runs up to 7.47B; 8 GB: 350M, 7.47B, 9.96B',
      (rung[6]['trains_up_to'], rung[6]['finetunes_up_to'], rung[6]['runs_up_to_int4']) == ('262M', '5.6B', '7.47B')
      and (rung[8]['trains_up_to'], rung[8]['finetunes_up_to'], rung[8]['runs_up_to_int4']) == ('350M', '7.47B', '9.96B'))
check('ladder: at 6 GB, 100M trains, 1B fine-tunes, 7B only runs', cell(6, '100M')['train']['feasible'] == 'feasible'
      and cell(6, '1B')['finetune']['feasible'] == 'feasible' and cell(6, '7B')['finetune']['feasible'] == 'infeasible'
      and cell(6, '7B')['run']['feasible'] == 'feasible')
check('ladder: 12 GB trains up to 525M, fine-tunes up to 11.2B, runs up to 14.9B at int4 (x 0.7 headroom)',
      rung[12]['trains_up_to'] == '525M' and rung[12]['finetunes_up_to'] == '11.2B' and rung[12]['runs_up_to_int4'] == '14.9B',
      rung[12])
check('ladder: 16 GB trains up to 700M, fine-tunes up to 14.9B', rung[16]['trains_up_to'] == '700M'
      and rung[16]['finetunes_up_to'] == '14.9B', rung[16])
check('ladder: at 12 GB, 500M is feasible to train, 1B is not; 7B fine-tunes; 13B runs, 30B does not',
      cell(12, '500M')['train']['feasible'] == 'feasible' and cell(12, '1B')['train']['feasible'] == 'infeasible'
      and cell(12, '7B')['finetune']['feasible'] == 'feasible' and cell(12, '13B')['run']['feasible'] == 'feasible'
      and cell(12, '30B')['run']['feasible'] == 'infeasible')
check('ladder: without a speed, practical is not guessed', cell(16, '100M')['train']['practical'] == 'needs a speed')
sp = {g['memory_gb']: g for g in tp.memory_rungs(rungs='16', tflops=100, gbps=500, offers=[])['rungs']}
c = next(x for x in sp[16]['models'] if x['params'] == '100M')
check('ladder: with a speed, practical and a time (100M at 100 TFLOP/s CUDA: 0.24 ATU / 0.024 ATU/h = 10 h)',
      c['train']['practical'] == 'practical' and c['train']['time'] == '10 h' and c['run']['practical'] == 'practical', c)
check('ladder: the cards on record sit on their rung, each with what is practical on it',
      [x['name'] for x in rung[24]['cards_on_record']] == ['card'] and rung[24]['cards_on_record'][0]['practical_up_to']['train'])
check('ladder: custom rungs and models', [g['memory_gb'] for g in tp.memory_rungs(rungs='8,12', models='1e8')['rungs']]
      == [8.0, 12.0])
check('ladder: refused input', tp.memory_rungs(rungs='x')['ok'] is False and tp.memory_rungs(rungs='0')['ok'] is False
      and tp.memory_rungs(backend='quantum')['ok'] is False)
check('seed: the 12 and 16 GB cards are on record, with sources, marked unverified where derived',
      all(any(o['name'] == n and o['source'] and not o['verified'] for o in SEED_COMPUTE_OFFERS)
          for n in ('buy-rtx-3060-12gb-used', 'buy-arc-pro-b50')))

# seeded example, rows, solutions
check('seed: the example plan is a full row', all(set(p) <= set(getattr(getattr(TrainingPlan.__init__, '__wrapped__',
      TrainingPlan.__init__), '__code__').co_varnames) for p in SEED_TRAINING_PLANS))
TIERS = {p['name']: tp.estimate(p, SEED_COMPUTE_OFFERS, READ) for p in SEED_TRAINING_PLANS if p['name'].startswith('tier-')}
v = lambda n, axis='train': (lambda e: (e['feasible']['verdict'], e['practical']['verdict']) if axis == 'train' else
                             (e[axis]['feasible']['verdict'], e[axis]['practical']['verdict']))(TIERS[n])
check('tiers: eight standard tiers, each a plan that estimates', len(TIERS) == 8 and all(e['ok'] for e in TIERS.values()))
check('tiers: 1M and 10M are practical on a few normal computers', v('tier-1m-any-computer') == v('tier-10m-any-computer')
      == ('feasible', 'practical'), (v('tier-1m-any-computer'), v('tier-10m-any-computer')))
check('tiers: 100M clustered computers = feasible but impractical; on one GPU practical',
      v('tier-100m-clustered-computers') == ('feasible', 'impractical') and v('tier-100m-one-gpu') == ('feasible', 'practical'))
check('tiers: 500M on one 24 GB card and 1B on one 32 GB card are practical at their 30 days, and 1B rented',
      v('tier-500m-one-24gb-gpu') == v('tier-1b-one-32gb-gpu') == v('tier-1b-rented') == ('feasible', 'practical'))
check('tiers: 7B cannot be trained from scratch on 24 GB, but fine-tunes there practically',
      v('tier-7b-finetune-24gb') == ('infeasible', 'n/a') and v('tier-7b-finetune-24gb', 'finetune') == ('feasible', 'practical'))
ex = tp.estimate(SEED_TRAINING_PLANS[0], SEED_COMPUTE_OFFERS)
check('seed: the example plan estimates as feasible and practical on the seeded offers',
      ex['feasible']['verdict'] == 'feasible' and ex['practical']['verdict'] == 'practical', ex)
# ---- clusters: count copies of an offer over a link (CARD: 24 GB x 0.7 holds 1.05B; 100 TF x 0.6 = 0.036 ATU/h)
c4 = tp.estimate({'params': 5e8, 'substrate': 'card', 'count': 4, 'link_gbps': 10}, OFFERS)
cl = c4['substrate'].get('cluster') or {}
# data parallel: compute 6 x 5e8 x 524288 / (4 x 60e12) = 6.55 s; network 2 x 3/4 x 4 x 5e8 B / (10e9/8 x 0.9) = 2.67 s
check('cluster: 500M on 4 cards over 10 Gb/s trains data parallel at 71% (6.55 s compute, 2.67 s network a step)',
      cl.get('strategy') == 'data parallel' and cl.get('efficiency') == 0.711 and c4['substrate']['name'] == 'card x4', cl)
check('cluster: ...so 4 x 0.036 x 0.711 ATU/h: 6 ATU buffered in 2.44 days', c4['time']['buffered_text'] == '2.44 days',
      c4['time'])
check('cluster: cost is 4 copies (card + its electricity) + the 10 Gb/s network (4 NICs + a switch, cables unpriced)',
      abs(c4['cost']['usd_buffered'] - 4 * (1000 + 0.5 * c4['time']['buffered_hours'] * 0.15)
          - tp.network_usd(4, 10)[0]) < 0.5 and 'ConnectX-3' in c4['cost']['note'], c4['cost'])
one = tp.estimate({'params': 2e9, 'substrate': 'card'}, OFFERS)
two = tp.estimate({'params': 2e9, 'substrate': 'card', 'count': 2, 'link_gbps': 10}, OFFERS)
check('cluster: 2B is infeasible on one card (1.05B) and feasible on two (memory adds: 2.1B)',
      one['feasible']['verdict'] == 'infeasible' and two['feasible']['verdict'] == 'feasible'
      and two['rate']['trains_up_to'] == '2.1B', (one['feasible'], two['rate']))
s4 = tp.estimate({'params': 2e9, 'substrate': 'card', 'count': 4, 'link_gbps': 10}, OFFERS)['substrate']['cluster']
# sharded: compute 6 x 2e9 x 4 x 16384 / (4 x 60e12) = 3.28 s; network 3 x 2 x 2e9 x 3/4 B / 1.125e9 B/s = 8 s
check('cluster: 2B on 4 cards trains sharded (ZeRO-3), the network 8 s of an 11.3 s micro-batch: 29%',
      s4['strategy'].startswith('sharded') and s4['efficiency'] == 0.291, s4)
slow = tp.estimate({'params': 5e8, 'substrate': 'card', 'count': 4, 'link_gbps': 1}, OFFERS)
check('cluster: on 1 Gb/s the same 4 cards reach 20% and the plan says the link is the bottleneck',
      slow['substrate']['cluster']['efficiency'] == 0.197 and any('bottleneck' in n for n in slow['notes']),
      (slow['substrate']['cluster'], slow['notes']))
check('cluster: running is judged per copy (a copy needs no cluster)',
      c4['running']['runs_up_to'] == tp.estimate({'params': 5e8, 'substrate': 'card'}, OFFERS)['running']['runs_up_to'])
check('cluster: count must be whole, and not on the isle (it is already a cluster)',
      not tp.estimate({'params': 1e8, 'substrate': 'card', 'count': 2.5}, OFFERS)['ok']
      and not tp.estimate({'params': 1e8, 'substrate_kind': 'isle', 'count': 2}, OFFERS, READ)['ok'])
fast = tp.memory_rungs(rungs='24', models='1e9', tflops=150, count=4, link_gbps=10, offers=[])['rungs'][0]
slow = tp.memory_rungs(rungs='24', models='1e9', tflops=150, count=4, link_gbps=1, offers=[])['rungs'][0]
check('ladder x4: four 24 GB cards train up to 4.2B, fine-tune up to 89.6B; run per card (29.9B)',
      (fast['trains_up_to'], fast['finetunes_up_to'], fast['runs_up_to_int4']) == ('4.2B', '89.6B', '29.9B'), fast)
check('ladder x4: 1B from scratch on 4 x 24 GB is practical over 10 Gb/s (235 h: 1.4 weeks), impractical over 1 Gb/s (845 h: 1.16 months continuous)',
      fast['models'][0]['train'] == {'feasible': 'feasible', 'time': '1.4 weeks', 'practical': 'practical'}
      and slow['models'][0]['train']['practical'] == 'impractical' and slow['models'][0]['train']['time'] == '1.16 months continuous',
      (fast['models'][0]['train'], slow['models'][0]['train']))

# ---- mixed clusters: different members over one link (CARD 24 GB / 60 TF achieved; RENT 80 GB / 300 TF achieved)
mx = tp.estimate({'params': 5e8, 'substrate_kind': 'cluster', 'substrate': 'offer:card, offer:rent', 'link_gbps': 10}, OFFERS)
c = mx['substrate']['cluster']
# data parallel: compute 6 x 5e8 x 524288 / (60e12 + 300e12) = 4.37 s; network 2 x 1/2 x 4 x 5e8 / 1.125e9 = 1.78 s
check('mixed: a card and a rental both hold 500M: data parallel, the batch split by speed (4.37 s compute, 1.78 s network)',
      c['strategy'] == 'data parallel' and c['compute_s_per_step'] == 4.369 and c['network_s_per_step'] == 1.778, c)
check('mixed: the rate is the SUM of the members x the efficiency ((0.036 + 0.18) x 0.711)',
      abs(mx['rate']['atu_per_day'] - (0.036 + 0.18) * 24 * c['efficiency']) < 0.01, (mx['rate'], c))
check('mixed: the cost is each member\'s own (the card bought + the rental by the hour)',
      abs(mx['cost']['usd_buffered'] - (1000 + 0.5 * mx['time']['buffered_hours'] * 0.15
                                        + 2.0 * mx['time']['buffered_hours'])) < 1
      and 'internet' in mx['cost']['note'], mx['cost'])
sh = tp.estimate({'params': 3e9, 'substrate_kind': 'cluster', 'substrate': 'offer:card*3', 'link_gbps': 10}, OFFERS)
check('mixed: equal shards, so three 24 GB cards hold 3 x 1.05B = 3.15B: 3B trains sharded',
      sh['feasible']['verdict'] == 'feasible' and sh['substrate']['cluster']['strategy'].startswith('sharded'), sh['feasible'])
check('mixed: running uses the member that decodes fastest (the rental, 3000 GB/s)',
      tp.estimate({'params': 5e8, 'substrate_kind': 'cluster', 'substrate': 'offer:card,offer:rent'}, OFFERS)['running']['on']['name'] == 'rent')
xv = tp.estimate({'params': 1e8, 'substrate_kind': 'cluster', 'substrate': 'offer:card,offer:rx', 'link_gbps': 10},
                 OFFERS + [dict(CARD, name='rx', backend='rocm', train_efficiency=0.3)])
check('mixed: CUDA-class and ROCm members say the collectives go over gloo', any('CROSS-VENDOR' in n for n in xv['notes']),
      xv.get('notes'))
check('mixed: refused - one member, a bad member, a member count, count with a cluster',
      not tp.estimate({'params': 1e8, 'substrate_kind': 'cluster', 'substrate': 'offer:card'}, OFFERS)['ok']
      and not tp.estimate({'params': 1e8, 'substrate_kind': 'cluster', 'substrate': 'disk:card,offer:rent'}, OFFERS)['ok']
      and not tp.estimate({'params': 1e8, 'substrate_kind': 'cluster', 'substrate': 'offer:card*x,offer:rent'}, OFFERS)['ok']
      and not tp.estimate({'params': 1e8, 'substrate_kind': 'cluster', 'substrate': 'offer:card,offer:rent', 'count': 2},
                          OFFERS)['ok'])
check('mixed: an unknown member is named', 'member offer:nope' in tp.estimate(
    {'params': 1e8, 'substrate_kind': 'cluster', 'substrate': 'offer:card,offer:nope'}, OFFERS)['error'])
check('mixed: a member with no rate (an ASIC with no stated efficiency) refuses',
      'no known training rate' in tp.estimate({'params': 1e8, 'substrate_kind': 'cluster',
                                                'substrate': 'offer:card,offer:mystery'}, OFFERS)['error'])

# ---- local SGD: a sync every H steps (500M on 4 cards over 1 Gb/s: 20% data parallel)
ls = tp.estimate({'params': 5e8, 'substrate': 'card', 'count': 4, 'link_gbps': 1, 'sync_every': 8}, OFFERS)
cl = ls['substrate']['cluster']
# compute 8 x 6.55 s = 52.4 s per sync; network 26.7 s: 66%
check('local SGD: syncing every 8 steps lifts 4 cards on 1 Gb/s from 20% to 66%', cl['strategy'].startswith('local SGD')
      and cl['efficiency'] == 0.663, cl)
check('local SGD: the plan says convergence is slower and not priced', any('converges somewhat slower' in n for n in ls['notes']))
check('local SGD: sharded models ignore it (ZeRO-3 must gather every micro-batch)',
      tp.estimate({'params': 2e9, 'substrate': 'card', 'count': 4, 'link_gbps': 1, 'sync_every': 8}, OFFERS)
      ['substrate']['cluster']['strategy'].startswith('sharded'))
check('local SGD: sync_every must be a whole number >= 1',
      not tp.estimate({'params': 5e8, 'substrate': 'card', 'count': 4, 'sync_every': 0.5}, OFFERS)['ok'])
lad = tp.memory_rungs(rungs='24', models='1e9', tflops=150, count=4, link_gbps=1, sync_every=8, offers=[])['rungs'][0]
check('local SGD on the ladder: 1B on 4 x 24 GB over 1 Gb/s becomes practical', lad['models'][0]['train']['practical'] == 'practical',
      lad['models'][0])

lad = {g['memory_gb']: g for g in tp.memory_rungs(offers=SEED_COMPUTE_OFFERS)['rungs']}
check('ladder: per rung the cheapest added cost - 12 GB: the $290 used 3060 + its $424.95 host',
      lad[12]['cheapest_added'] and lad[12]['cheapest_added']['name'] == 'buy-rtx-3060-12gb-used'
      and lad[12]['cheapest_added']['usd'] == 714.95, lad[12]['cheapest_added'])
check('ladder: a slot-powered card that goes in a computer you have counts alone (16 GB: the $349 Arc Pro B50)',
      lad[16]['cheapest_added']['usd'] == 349.0, lad[16]['cheapest_added'])
check('ladder: an unpriced host leaves a card out of the cheapest (96 GB: the PRO 6000 needs a 1200 W+ box nobody priced)',
      lad[96]['cheapest_added'] is None, lad[96]['cheapest_added'])
check('plans: link_efficiency is a knob, in (0, 1] (4 cards on 10 Gb/s at a measured 0.5: 74%)',
      tp.estimate({'params': 5e8, 'substrate': 'card', 'count': 4, 'link_gbps': 10, 'link_efficiency': 0.5}, OFFERS)
      ['substrate']['cluster']['efficiency'] < 0.711
      and not tp.estimate({'params': 5e8, 'substrate': 'card', 'link_efficiency': 1.5}, OFFERS)['ok'])

check('network: 1 Gb/s costs nothing (on every board); two at 10 Gb/s = two used NICs and one DAC, cabled directly',
      tp.network_usd(4, 1) == (0.0, '') and abs(tp.network_usd(2, 10)[0] - 66.18) < 0.01)
check('network: four at 10 Gb/s = a card and a cable each + the 4-port switch; five take the 8-port switch',
      abs(tp.network_usd(4, 10)[0] - (4 * 40.09 + 122.95)) < 0.01
      and abs(tp.network_usd(5, 10)[0] - (5 * 40.09 + 269)) < 0.01)
check('network: every tier 2.5-100 Gb/s priced for two (25 Gb/s: $115.98, as the research summed)',
      all(tp.network_usd(2, g)[0] for g in (2.5, 5, 10, 20, 25, 40, 50, 100))
      and abs(tp.network_usd(2, 25)[0] - 115.98) < 0.01)
check('network: four at 25 Gb/s = the CRS504 and one breakout ($1,017, as summed); 40/50 Gb/s for four are direct '
      'links only: unpriced and said so; past 100 unpriced',
      abs(tp.network_usd(4, 25)[0] - 1016.96) < 0.01 and tp.network_usd(4, 40)[0] is None
      and 'direct links only' in tp.network_usd(4, 50)[1] and tp.network_usd(2, 200)[0] is None)
check('network: a rate between tiers is priced at the next up and says so; bonded 20 Gb/s says one flow tops at 10',
      'priced at the 20 Gb/s tier' in tp.network_usd(2, 15)[1]
      and 'one connection tops out at 10' in tp.network_usd(2, 20)[1], tp.network_usd(2, 15)[1])
_c1 = tp.estimate({'params': 5e8, 'substrate': 'buy-rtx-3090-used', 'count': 4, 'link_gbps': 1}, SEED_COMPUTE_OFFERS)
_c10 = tp.estimate({'params': 5e8, 'substrate': 'buy-rtx-3090-used', 'count': 4, 'link_gbps': 10}, SEED_COMPUTE_OFFERS)
check('network: four bought 3090s at 10 Gb/s carry the network in the cost, and the note names it',
      'ConnectX-3' in _c10['cost']['note'] and _c10['cost']['usd_buffered'] > 4 * (650 + 424.95), _c10['cost'])

_to = tp.estimate(dict(params=1e9, substrate='buy-rtx-3090-used', count=4, link_gbps=10, sync_every=8),
                  SEED_COMPUTE_OFFERS)
check('trade-off: 1B on 4 used 3090s at 10 Gb/s (2.14 weeks) is practical-slow, and the trade-off is attached',
      _to['practical']['verdict'] == 'practical-slow' and _to['trade_off']['ok'], _to['practical'])
_own = {x['option']: x for x in _to['trade_off']['frontier_to_own']}
check('trade-off: to own, the 3090 cluster is dominated (2 R9700s: a little faster, under half the cost), and the '
      'cheapest practical bought option is named with what it saves (4 PRO 4000 SFF: cheaper AND inside 14 days)',
      _to['trade_off']['verdict'].startswith('dominated to own: buy-radeon-ai-pro-r9700 x2')
      and _to['trade_off']['cheapest_practical']['option'] == 'buy-rtx-pro-4000-sff x4'
      and _to['trade_off']['cheapest_practical']['costs_more_by_usd'] < 0
      and 'buy-radeon-ai-pro-r9700 x4' in _own and 'buy-rtx-3090-used x4' not in _own, _to['trade_off'].get('verdict'))
check('trade-off: rentals are compared apart (cheaper for one job, nothing kept): the cheapest rented is named',
      _to['trade_off']['cheapest_rented']['option'].startswith('featherless-mi325x')
      and not any(x['kind'] == 'rent_hourly' for x in _to['trade_off']['frontier_to_own']))
_w = tp.estimate(dict(params=1e9, substrate='buy-rtx-3090-used', count=4, link_gbps=10, sync_every=8,
                      usd_per_day=100), SEED_COMPUTE_OFFERS)['trade_off']
check('trade-off: usd_per_day weighs them (cost + days x it) and names the best; unset, nothing is weighed',
      _w['best_weighed'] and all('weighed_usd' in x for x in _w['frontier']) and 'best_weighed' not in _to['trade_off'])
check('trade-off: a plainly practical plan carries none',
      'trade_off' not in tp.estimate(dict(params=1e8, substrate='buy-rtx-3090-used'), SEED_COMPUTE_OFFERS))

mgr = types.SimpleNamespace(objectTables={
    'ComputeOffer': {o['name']: dict(o) for o in SEED_COMPUTE_OFFERS},
    'TrainingPlan': {p['name']: dict(p) for p in SEED_TRAINING_PLANS},
    'NodeComputeReading': {r['node_name']: dict(r) for r in READ},
    'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_RESOURCES_PLAN_ANALYSES},
    'SolutionDefinition': {x['name']: types.SimpleNamespace(**x) for x in SEED_RESOURCES_PLAN_SOLUTIONS}}, idList=[])
import importlib
check('seed: five analyses pointing at functions that exist (evaluate lives in plan_evaluation)',
      len(SEED_RESOURCES_PLAN_ANALYSES) == 5
      and all(callable(getattr(importlib.import_module(a['callable_ref'].split(':')[0]), a['callable_ref'].split(':')[1]))
              for a in SEED_RESOURCES_PLAN_ANALYSES))


def run(solution, params):
    sol = next(x for x in SEED_RESOURCES_PLAN_SOLUTIONS if x['name'] == solution)
    return getattr(gb.execute(json.loads(sol['definition']), manager=mgr, params=params), 'final_return_value', None)


ret = run('resources-run-training-plan', {'plan': 'example-100m-from-scratch'})
check('solution: a saved plan by name', isinstance(ret, dict) and ret.get('ok') and ret['plan'] == 'example-100m-from-scratch', str(ret)[:300])
ret = run('resources-run-training-plan', {'plan': 'example-100m-from-scratch', 'buffer': '1.5'})
check('solution: a field given with the name overrides the saved one', isinstance(ret, dict) and ret['job']['buffer'] == 1.5, str(ret)[:300])
ret = run('resources-run-training-plan', {'params': '3e7', 'substrate_kind': 'node', 'substrate': 'a'})
check('solution: a plan given inline', isinstance(ret, dict) and ret.get('ok') and ret['substrate']['name'] == 'a', str(ret)[:300])
ret = run('resources-run-training-plan-record', {'name': 'mine', 'params': '2e8', 'substrate': 'buy-rtx-pro-4000-sff'})
check('solution: record saves a row and estimates it', isinstance(ret, dict) and ret.get('saved') == 'mine'
      and 'mine' in mgr.objectTables['TrainingPlan'], str(ret)[:300])
ret = run('resources-run-memory-rungs', {'rungs': '12,16'})
check('solution: the memory ladder', isinstance(ret, dict) and ret.get('ok') and len(ret['rungs']) == 2
      and ret['rungs'][0]['cards_on_record'][0]['name'] == 'buy-rtx-3060-12gb-used', str(ret)[:300])
ret = run('resources-run-training-plans', {})
check('solution: every saved plan estimated (the 2 examples, the 8 standard tiers, the one recorded)', isinstance(ret, dict) and ret.get('count') == 11, str(ret)[:300])

print('%d/%d checks passed' % (sum(_results), len(_results)))
raise SystemExit(0 if all(_results) else 1)
