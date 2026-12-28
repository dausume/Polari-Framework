"""
Selftest for resources.custom.benchmarks (aic-8): a torch-engines /benchmark result kept as an AcceleratorBenchmark
row, read back as MEASURED units, and a training plan on it.

Run from polari-framework/:
  PYTHONPATH=.:modules python3 -m resources.benchmarks_selftest

Stdlib only: a hand-made result with round numbers (the worker's own shape), the two seeded solutions through the
real solution engine.
"""
import copy
import json
import types

from polariNoCode import graph_builder as gb

from resources.custom import benchmarks as bm
from resources.custom import training_plan as tp
from resources.compute_basis import AcceleratorBenchmark  # noqa: F401  (the row class imports)
from resources.benchmark_seed import SEED_RESOURCES_BENCHMARK_ANALYSES, SEED_RESOURCES_BENCHMARK_SOLUTIONS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


# a 24 GB GPU that trained at 0.01 ATU an hour, fine-tuned at 0.015 AFTU an hour, decoded at 900 GB/s
GPU = {'ok': True, 'device': 'cuda', 'accelerator': {'type': 'cuda', 'torchDevice': 'cuda', 'count': 1,
                                                       'name': 'Some GPU 24GB'},
       'dtype': 'bfloat16', 'size': 'medium', 'memory_gb': 24.0,
       'matmul': {'n': 4096, 'runs': 50, 'tflops': 30.0}, 'copy': {'mb': 512, 'runs': 40, 'gbps': 800.0},
       'decode': {'k': 8192, 'runs': 100, 'gbps': 900.0, 'aiu_per_hour': 5.76},
       'train': {'params': 33574912, 'tokens_per_s': 82727.0, 'achieved_tflops': 16.667, 'atu_per_hour': 0.01,
                 'efficiency_vs_matmul': 0.556},
       'finetune': {'params': 33574912, 'tokens_per_s': 124091.0, 'aftu_per_hour': 0.015, 'aftu_per_atu': 1.5},
       'notes': ['MLP-only (no attention): the matrix path at width 1024', 'fine-tune is LoRA-shaped'],
       'torch': {'version': '2.14.0+cu130', 'backend': 'cu130', 'threads': 4}}
CPU = copy.deepcopy(GPU)
CPU.update(device='cpu', accelerator=None, dtype='float32', memory_gb=None)
CPU['train']['atu_per_hour'], CPU['finetune']['aftu_per_hour'], CPU['decode']['aiu_per_hour'] = 0.0002, 0.0003, 0.1

mgr = types.SimpleNamespace(objectTables={
    'PolariNodeMachine': {'box': {'name': 'box'}},
    'NodeComputeReading': {'box': {'node_name': 'box', 'ram_available_mb': 10000, 'cpu_gflops': 100, 'mem_gbps': 20}},
    'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_RESOURCES_BENCHMARK_ANALYSES},
    'SolutionDefinition': {x['name']: types.SimpleNamespace(**x) for x in SEED_RESOURCES_BENCHMARK_SOLUTIONS}},
    idList=[])
check('seed: two analyses pointing at functions that exist',
      all(callable(getattr(bm, a['callable_ref'].split(':')[1])) for a in SEED_RESOURCES_BENCHMARK_ANALYSES))

# ---- record
r = bm.record_benchmark(mgr, 'box', GPU, observed_at='2026-12-28T00:00:00Z')
row = mgr.objectTables['AcceleratorBenchmark'].get('box:accelerator')
check('record: a GPU run becomes the row box:accelerator', r['ok'] and row and row['target'] == 'accelerator'
      and row['device_name'] == 'Some GPU 24GB' and row['backend'] == 'cu130', r)
check('record: the measured units are kept as measured', row['atu_per_hour'] == 0.01 and row['aftu_per_hour'] == 0.015
      and row['aiu_per_hour'] == 5.76 and row['memory_gb'] == 24.0 and row['torch_version'] == '2.14.0+cu130', row)
r2 = bm.record_benchmark(mgr, 'box', json.dumps(CPU))
check('record: a CPU run (given as JSON text) is its own row, box:cpu', r2['ok'] and 'box:cpu' in mgr.objectTables['AcceleratorBenchmark'], r2)
again = dict(GPU, train=dict(GPU['train'], atu_per_hour=0.02))
bm.record_benchmark(mgr, 'box', again)
check('record: a new run replaces the old (one row per device and target)',
      len(mgr.objectTables['AcceleratorBenchmark']) == 2 and mgr.objectTables['AcceleratorBenchmark']['box:accelerator']['atu_per_hour'] == 0.02)
bm.record_benchmark(mgr, 'box', GPU)
n0 = len(mgr.objectTables['AcceleratorBenchmark'])
for label, args in (('an unknown device', ('nobody', GPU)), ('no node', ('', GPU)),
                    ('a failed run', ('box', {'ok': False, 'error': 'no accelerator'})), ('not JSON', ('box', '{nope')),
                    ('a missing part', ('box', {k: v for k, v in GPU.items() if k != 'decode'})),
                    ('a negative rate', ('box', dict(GPU, train=dict(GPU['train'], atu_per_hour=-1)))),
                    ('no measured rate', ('box', dict(GPU, train=dict(GPU['train'], atu_per_hour=0))))):
    out = bm.record_benchmark(mgr, *args)
    check('record refuses %s and writes nothing' % label, not out['ok'] and len(mgr.objectTables['AcceleratorBenchmark']) == n0, out)
lst = bm.benchmarks_recorded(mgr, 'box')
check('list: both rows, by name', lst['count'] == 2 and [x['name'] for x in lst['rows']] == ['box:accelerator', 'box:cpu'])

# ---- measured units
u = bm.measured_rate(mgr.objectTables['AcceleratorBenchmark']['box:accelerator'], 0.7)
check('units: ATU, AFTU and AIU an hour as measured, basis measured', u['atu_per_hour'] == 0.01
      and u['aftu_per_hour'] == 0.015 and u['aiu_per_hour'] == 5.76 and u['basis'] == 'measured', u)
check('units: memory from the GPU: 24 GB x 0.7 / 16 = 1.05B trainable', round(u['trainable_params'] / 1e9, 2) == 1.05, u)
uc = bm.measured_rate(mgr.objectTables['AcceleratorBenchmark']['box:cpu'], 0.7, 10000 * 1024 * 1024)
check('units: a CPU run takes its memory from the node reading', round(uc['trainable_params'] / 1e6) == 459, uc['trainable_params'])

# ---- a plan on the benchmark
e = tp.plan_training(mgr, params=1e8, substrate_kind='benchmark', substrate='box')
check('plan: by node name the accelerator run is chosen', e['ok'] and e['substrate']['name'] == 'box:accelerator', e)
# 100M compute-optimal = 0.2 ATU; buffered 0.24 / 0.01 an hour = 24 h
check('plan: 100M from scratch in 24 h, measured (0.24 ATU / 0.01 an hour)', e['time']['buffered_text'] == '24 h'
      and e['rate']['basis'] == 'measured', (e['time'], e['rate']))
check('plan: the fine-tune uses the MEASURED AFTU rate (0.015 an hour, not 6/4 of ATU by rule)',
      e['finetune']['aftu_per_day'] == 0.36, e['finetune'])
check('plan: running is judged on the measured decode bandwidth (900 GB/s: 100M bf16 at 4500 tokens/s)',
      (e['running'].get('on') or {}).get('kind') == 'benchmark' and e['running'].get('quant') == 'bf16'
      and e['running'].get('tokens_per_s') == 4500, e['running'])
ec = tp.plan_training(mgr, params=1e8, substrate_kind='benchmark', substrate='box:cpu')
check('plan: the CPU run by its row name: 0.24 / 0.0002 = 1200 h, impractical', ec['ok']
      and ec['substrate']['name'] == 'box:cpu' and ec['practical']['verdict'] == 'impractical', (ec.get('time'), ec.get('practical')))
check('plan: no benchmark for a node says how to make one', 'pol resources benchmark --record'
      in tp.plan_training(mgr, params=1e8, substrate_kind='benchmark', substrate='other')['error'])
e4 = tp.plan_training(mgr, params=5e8, substrate_kind='benchmark', substrate='box', count=4, link_gbps=10)
check('plan: four of the measured GPU over 10 Gb/s, a cluster', e4['ok'] and e4['substrate']['name'] == 'box:accelerator x4'
      and e4['substrate']['cluster']['strategy'] == 'data parallel', e4.get('substrate'))


# ---- through the seeded solutions
def run(solution, params):
    sol = next(x for x in SEED_RESOURCES_BENCHMARK_SOLUTIONS if x['name'] == solution)
    return getattr(gb.execute(json.loads(sol['definition']), manager=mgr, params=params), 'final_return_value', None)


ret = run('resources-run-benchmark-record', {'node': 'box', 'result': json.dumps(GPU)})
check('solution: record', isinstance(ret, dict) and ret.get('ok') and ret['target'] == 'accelerator', str(ret)[:300])
ret = run('resources-run-benchmark-list', {'node': ''})
check('solution: list', isinstance(ret, dict) and ret.get('count') == 2, str(ret)[:300])

print('%d/%d checks passed' % (sum(_results), len(_results)))
raise SystemExit(0 if all(_results) else 1)
