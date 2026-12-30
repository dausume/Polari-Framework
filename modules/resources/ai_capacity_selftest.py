"""
Selftest for resources.custom.ai_capacity (aic-1): the core AI maximum and the cluster equivalent.

Run from polari-framework/:
  PYTHONPATH=.:modules python3 -m resources.ai_capacity_selftest

Stdlib only: a SimpleNamespace manager with plain-dict rows and the seeded solutions through the real solution
engine. No DB, no falcon, nothing measured.
"""
import json
import math
import types

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import call_analysis

from resources.custom import ai_capacity as ac
from resources.compute_basis import NodeComputeReading
from resources.compute_seed import SEED_RESOURCES_COMPUTE_ANALYSES, SEED_RESOURCES_COMPUTE_SOLUTIONS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


def dev(name, gflops, ram_mb, nic=1000, cores=4, load=0.5, accs=None, gbps=20.0):
    return {'node_name': name, 'cpu_gflops': gflops, 'mem_gbps': gbps, 'ram_available_mb': ram_mb, 'nic_mbps': nic, 'cpu_cores': cores,
            'load_avg': load, 'busy': load > cores / 2.0, 'accelerators': accs or []}


# ---------------------------------------------------------------- the rules, one device
one = ac.capacity([dev('a', 200.0, 8192)], days=7)
core = one['training']['core_ai_maximum']
f_eff = 200e9 * 0.5
check('single device: effective throughput = measured x mfu', core['effective_gflops'] == 100.0, core)
check('single device: budget-bound P = sqrt(F*T/120) (6 FLOPs/param/token x 20 tokens/param)',
      abs(core['train_params_budget'] - math.sqrt(f_eff * 7 * 86400 / 120)) < 2, core)
check('single device: memory-bound P = available x headroom / 16 bytes (Adam, mixed precision)',
      core['train_params_memory'] == int(8192 * 1024 * 1024 * 0.7 / 16), core)
check('single device: the smaller bound wins and is named', core['bound_by'] == 'compute budget'
      and core['train_params'] == core['train_params_budget'], core)
check('single device: the QLoRA fine-tune ceiling is memory only (0.75 bytes/param)',
      core['finetune_qlora_params'] == int(8192 * 1024 * 1024 * 0.7 / 0.75), core)
check('single device: no cluster strategy is possible with one member',
      one['training']['cluster_equivalent']['sharded']['possible'] is False, one['training']['cluster_equivalent']['sharded'])
tiny = ac.capacity([dev('a', 200.0, 64)], days=365)['training']['core_ai_maximum']
check('a small memory makes memory the bound, and says so', tiny['bound_by'] == 'memory', tiny)
check('a longer budget trains a larger model (P grows as the square root of time)',
      abs(ac.capacity([dev('a', 200.0, 8192)], days=28)['training']['core_ai_maximum']['train_params_budget']
          / core['train_params_budget'] - 2.0) < 0.01)

# ---------------------------------------------------------------- the cluster is a different capability
three = [dev('p', 154.8, 6600), dev('i', 281.6, 5500, cores=6), dev('e', 100.0, 3000)]
r = ac.capacity(three, days=7)
rep, sh = r['training']['cluster_equivalent']['replicated'], r['training']['cluster_equivalent']['sharded']
check('the core AI maximum is the best single device, not a sum', r['training']['core_ai_maximum']['node'] == 'i', r['training']['core_ai_maximum'])
check('replicated: every member that can hold the model takes part', sorted(rep['members']) == ['e', 'i', 'p'], rep)
check('replicated: equivalent of the best single device is the summed throughput x efficiency / the best',
      abs(rep['equivalent_of_best_single'] - (154.8 + 281.6 + 100) * rep['efficiency'] / 281.6) < 0.02, rep)
check('the cluster trains a larger model than one device, by less than its compute gain (square root)',
      r['training']['core_ai_maximum']['train_params'] < rep['train_params']
      and rep['train_params'] / r['training']['core_ai_maximum']['train_params'] < rep['equivalent_of_best_single'], r)
check('sharded: the largest that fits is bounded by the SUM of memory, replicated by the largest member',
      sh['largest_that_fits_params'] > rep['largest_that_fits_params']
      and sh['largest_that_fits_params'] <= (6600 + 5500 + 3000) * 1024 * 1024 * 0.7 / 16, (sh, rep))
check('replicated: a member too small to hold the largest model sits out of it',
      'e' not in rep['largest_that_fits_members'], rep)
check('the answer names the better cluster strategy and its gain over the core',
      r['training']['cluster_equivalent']['best'] in (rep['strategy'], sh['strategy'])
      and r['training']['cluster_equivalent']['gain_over_core'] > 1, r['training']['cluster_equivalent'])

# communication: fast GPUs on a slow link lose to the network; local SGD wins it back
gpu = lambda n: dev(n, 100.0, 16000, accs=[{'verdict': 'ready', 'tflops': 80.0, 'memoryMb': 24576, 'gbps': 900.0,
                                             'backend': 'cu130', 'name': 'RTX'}])
g2 = ac.capacity([gpu('g1'), gpu('g2')], days=7)
g2l = ac.capacity([gpu('g1'), gpu('g2')], days=7, sync_every=100)
check('a ready GPU with a measured throughput is the device\'s target', g2['training']['core_ai_maximum']['target'].startswith('gpu'),
      g2['training']['core_ai_maximum'])
check('fast GPUs over 1 GbE: syncing every step costs most of the time (efficiency < 0.5)',
      g2['training']['cluster_equivalent']['replicated']['largest_that_fits_efficiency'] < 0.5, g2['training']['cluster_equivalent']['replicated'])
check('local SGD (sync every 100 steps) wins most of the link back: above 0.8, at least twice every-step syncing',
      g2l['training']['cluster_equivalent']['replicated']['largest_that_fits_efficiency'] > 0.8
      and g2l['training']['cluster_equivalent']['replicated']['largest_that_fits_efficiency']
      >= 2 * g2['training']['cluster_equivalent']['replicated']['largest_that_fits_efficiency'], g2l['training']['cluster_equivalent']['replicated'])
check('a 10x faster link raises the every-step efficiency',
      ac.capacity([dict(gpu('g1'), nic_mbps=10000), dict(gpu('g2'), nic_mbps=10000)], days=7)['training']['cluster_equivalent']
      ['replicated']['largest_that_fits_efficiency'] > g2['training']['cluster_equivalent']['replicated']['largest_that_fits_efficiency'])
unm = ac.capacity([dev('u', 100.0, 8000, accs=[{'verdict': 'ready', 'memoryMb': 8192, 'tflops': 20.0, 'backend': 'xpu'}])])
check('a ready GPU without a measured bandwidth is not counted, and the answer says why',
      unm['training']['core_ai_maximum']['target'] == 'cpu' and any('not counted' in n for n in unm['training']['core_ai_maximum']['notes']))
busy = ac.capacity([dev('b', 3.8, 3000, load=7.3)])
check('a reading taken while busy is named as what was free, not what the device has',
      any('busy' in n for n in busy['training']['core_ai_maximum']['notes']), busy['training']['core_ai_maximum'])
check('knobs out of range are refused', ac.capacity(three, mfu=1.5)['ok'] is False)
check('no readings: a refusal that says how to get one', 'pol resources compute' in ac.capacity([])['error'])

# ---------------------------------------------------------------- running a model is a different capability
U = 8192 * 1024 * 1024 * 0.7
run = ac.capacity([dev('a', 200.0, 8192, gbps=20.0)])['inference']['core_ai_maximum']
check('run: the answer is its own section, apart from training', 'run_params' in run and 'train_params' not in run, run)
check('run: memory ceiling per quantisation (bf16 2, int8 1, int4 0.5625 bytes/param)',
      run['per_quant']['bf16']['fits_params'] == int(U / 2) and run['per_quant']['int8']['fits_params'] == int(U / 1)
      and run['per_quant']['int4']['fits_params'] == int(U / 0.5625), run['per_quant'])
check('run: the speed ceiling is bandwidth / (bytes/param x the floor): 20 GB/s, int4, 5 tok/s -> 7.11B',
      abs(run['run_params'] - 20e9 / (0.5625 * 5.0)) < 2 and run['bound_by'] == 'memory bandwidth', run)
check('run: decoding at that size runs at the floor', abs(run['tokens_per_s_at_that_size'] - 5.0) < 0.01, run)
check('run: the first token of a 1000-token prompt is compute-bound, 2 P x 1000 / (F x mfu)',
      abs(run['first_token_s'] - 2 * run['run_params'] * 1000 / (200e9 * 0.5)) < 0.05, run)
check('run: a faster floor means a smaller model',
      ac.capacity([dev('a', 200.0, 8192)], min_tokens_per_s=20)['inference']['core_ai_maximum']['run_params'] < run['run_params'])
check('run: bf16 runs under a third of int4\'s size (2 vs 0.5625 bytes/param)',
      ac.capacity([dev('a', 200.0, 8192)], quant='bf16')['inference']['core_ai_maximum']['run_params']
      < run['run_params'] / 3)
check('run: an unknown quantisation is refused', ac.capacity([dev('a', 200.0, 8192)], quant='fp4')['ok'] is False)
nobw = ac.capacity([dev('n', 200.0, 8192, gbps=0.0)])['inference']['core_ai_maximum']
check('run: no measured bandwidth gives no run figure and says why',
      nobw['run_params'] == 0 and any('bandwidth not measured' in n for n in nobw['notes']), nobw)
# today's devices: CPUs on 1 GbE
today = ac.capacity([dev('pol', 310, 6700, gbps=18.8), dev('isle', 281.6, 5500, cores=6, gbps=15.3),
                     dev('econ', 3.8, 3000, load=7.3, gbps=11.7)])['inference']
ce = today['cluster_equivalent']
check('run cluster: replicas add streams at the largest size two devices run, never a larger model',
      ce['replicas']['possible'] and ce['replicas']['run_params'] <= today['core_ai_maximum']['run_params']
      and ce['replicas']['streams_at_min_speed'] >= 2 and ce['replicas']['equivalent_of_best_single'] > 1.5, ce['replicas'])
check('run cluster: a pipeline FITS a larger model than any one device (the sum of memory)',
      ce['pipeline']['largest_that_fits_params'] > 2 * today['core_ai_maximum']['per_quant']['int4']['fits_params'], ce['pipeline'])
check('run cluster: ...but on bandwidth-bound CPUs no split reaches the floor, and it says why',
      ce['pipeline']['run_params'] == 0 and 'adds memory, not speed' in ce['pipeline']['why'], ce['pipeline'])
check('run cluster: tensor parallel over 1 GbE spends more on the network than on the weights: not recommended',
      ce['tensor_parallel']['recommended'] is False
      and ce['tensor_parallel']['at_core_size_network_s'] > ce['tensor_parallel']['at_core_size_weights_s'], ce['tensor_parallel'])
check('run cluster: the largest model is one device\'s, the most throughput is replicas',
      ce['largest_model'] == 'one device' and ce['most_throughput'] == 'replicas', ce)
# two GPUs: the pipeline doubles the size at half the speed; replicas double the streams
g = ac.capacity([dict(gpu('g1'), nic_mbps=10000), dict(gpu('g2'), nic_mbps=10000)])['inference']
gc = g['cluster_equivalent']
check('run, 2 GPUs: a pipeline runs about twice the single size at the floor', 1.8 < gc['pipeline']['gain_over_core'] <= 2.0
      and gc['largest_model'] in ('pipeline', 'tensor parallel'), gc['pipeline'])
check('run, 2 GPUs: one stream through the pipeline is no faster than one device at the same size (about half at 2x)',
      gc['pipeline']['tokens_per_s'] < g['core_ai_maximum']['per_quant']['int4']['tokens_per_s_at_fit'], gc['pipeline'])
check('run, 2 GPUs: replicas give twice the total tokens/s', abs(gc['replicas']['equivalent_of_best_single'] - 2.0) < 0.01, gc['replicas'])
check('run and train differ: the same devices train a far smaller model than they run',
      ac.capacity([dev('a', 200.0, 8192)])['training']['core_ai_maximum']['train_params'] * 50 < run['run_params'])

# ---------------------------------------------------------------- rows, analyses, solutions
mgr = types.SimpleNamespace(objectTables={
    'PolariNodeMachine': {n: types.SimpleNamespace(name=n) for n in ('pol-core', 'isle-core')},
    'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_RESOURCES_COMPUTE_ANALYSES},
    'SolutionDefinition': {s['name']: types.SimpleNamespace(**s) for s in SEED_RESOURCES_COMPUTE_SOLUTIONS}}, idList=[])
READ = {'cpu_model': 'Intel i5-9400', 'cpu_cores': 6, 'cpu_flags': 'avx2', 'cpu_gflops': 281.6, 'mem_gbps': 15.3,
        'cpu_gflops_how': 'measured numpy', 'load_avg': 1.3, 'ram_total_mb': 7772, 'ram_available_mb': 5500,
        'nic_mbps': 1000, 'accelerators': [], 'torch_backend': 'cpu'}
check('the row class carries the reading\'s fields',
      all(f in getattr(getattr(NodeComputeReading.__init__, '__wrapped__', NodeComputeReading.__init__), '__code__').co_varnames
          for f in ('node_name', 'cpu_gflops', 'mem_gbps', 'busy', 'ram_available_mb', 'nic_mbps', 'accelerators_json', 'torch_backend')))
check('record: an unknown device is refused and nothing is written',
      ac.record_compute(mgr, 'nowhere', READ)['ok'] is False and not mgr.objectTables.get('NodeComputeReading'))
check('record: an unknown key is refused', ac.record_compute(mgr, 'isle-core', dict(READ, gpu=1))['ok'] is False)
check('record: a negative number is refused', ac.record_compute(mgr, 'isle-core', dict(READ, cpu_gflops=-1))['ok'] is False)
ok = ac.record_compute(mgr, 'isle-core', READ)
check('record: a good reading is one row named by the device, not busy at load 1.3 on 6 cores',
      ok['ok'] and mgr.objectTables['NodeComputeReading']['isle-core']['busy'] is False, ok)
ac.record_compute(mgr, 'isle-core', dict(READ, cpu_gflops=300.0))
check('record: a new reading replaces the old (one row per device)',
      len(mgr.objectTables['NodeComputeReading']) == 1
      and mgr.objectTables['NodeComputeReading']['isle-core']['cpu_gflops'] == 300.0)
check('seed: three analyses pointing at functions that exist, three resources-run-* solutions',
      all(callable(getattr(ac, a['callable_ref'].split(':')[1])) for a in SEED_RESOURCES_COMPUTE_ANALYSES)
      and [s['name'] for s in SEED_RESOURCES_COMPUTE_SOLUTIONS]
      == ['resources-run-compute-record', 'resources-run-compute-list', 'resources-run-ai-capacity'])


def run(solution, params):
    sol = next(s for s in SEED_RESOURCES_COMPUTE_SOLUTIONS if s['name'] == solution)
    return getattr(gb.execute(json.loads(sol['definition']), manager=mgr, params=params), 'final_return_value', None)


ret = run('resources-run-compute-record', {'node': 'pol-core', 'reading': dict(READ, cpu_gflops=154.8, cpu_cores=4)})
check('solution resources-run-compute-record writes the row', isinstance(ret, dict) and ret.get('ok'), str(ret)[:300])
ret = run('resources-run-compute-list', {})
check('solution resources-run-compute-list returns both devices', isinstance(ret, dict) and ret.get('count') == 2, str(ret)[:300])
ret = run('resources-run-ai-capacity', {'days': '14'})
check('solution resources-run-ai-capacity answers the core maximum and the cluster equivalent with the knob applied',
      isinstance(ret, dict) and ret.get('ok') and ret['training']['core_ai_maximum']['node'] == 'isle-core'
      and ret['inference']['core_ai_maximum']['node'] in ('isle-core', 'pol-core')
      and ret['knobs']['days'] == 14.0 and ret['training']['cluster_equivalent']['replicated']['possible'], str(ret)[:400])
by_name = call_analysis(mgr, 'resources-ai-capacity', {})
check('analysis by row name carries its provenance', by_name.get('_analysis', {}).get('name') == 'resources-ai-capacity')

_rep = r['training']['cluster_equivalent'].get('replicated') or {}
check('the largest-that-fits training time reads in days, weeks or months of continuous running (never raw days)',
      _rep.get('largest_that_fits_time_text') is None or _rep['largest_that_fits_time_text'].endswith(
          ('h', 'min', 'days', 'weeks', 'months continuous')), _rep.get('largest_that_fits_time_text'))
print('%d/%d checks passed' % (sum(_results), len(_results)))
raise SystemExit(0 if all(_results) else 1)
