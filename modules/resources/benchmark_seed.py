"""
@module resources.benchmark_seed

Measured AI rates (aic-8): the two analyses as AnalysisDefinition rows, each with a one-call SolutionDefinition, run
by the CLI through the generic /executeSolutionStepped door (no route by hand). The same shape as compute_seed.

  resources-benchmark-record -> solution resources-run-benchmark-record  (custom/benchmarks.record_benchmark)
  resources-benchmark-list   -> solution resources-run-benchmark-list    (custom/benchmarks.benchmarks_recorded)

No AcceleratorBenchmark row is seeded: a row is a measurement on a device, never an assumption.
"""
import json

from resources.tools_seed import _solution

_ANALYSES = (
    ('resources-benchmark-record', 'record_benchmark',
     {'node': 'PolariNodeMachine name of the device the benchmark ran on',
      'result': 'The torch-engines worker\'s POST /benchmark answer, as it came',
      'observed_at': 'ISO time of the run; empty = now'},
     'Keep a device\'s measured PyTorch rates (matmul, copy, decode; ATU, AFTU and AIU an hour) as its '
     'AcceleratorBenchmark row (one per device and target; a new run replaces the old). Refuses an unknown device '
     'or a failed or malformed run and then writes nothing.'),
    ('resources-benchmark-list', 'benchmarks_recorded', {'node': 'One PolariNodeMachine name; empty = every device'},
     'The AcceleratorBenchmark rows as they stand. Reads only.'),
)


def _analysis(name, fn, params, description):
    return dict(name=name, domain='resources', callable_ref='resources.custom.benchmarks:' + fn,
                description=description, params_json=json.dumps(params), enabled=True, is_prior=False,
                provenance_id='resources-benchmarks-v1',
                notes='Reads and writes AcceleratorBenchmark rows only; never runs a benchmark (the run is the '
                      'torch-engines worker\'s, on the device).')


SEED_RESOURCES_BENCHMARK_ANALYSES = [_analysis(n, fn, p, d) for n, fn, p, d in _ANALYSES]
SEED_RESOURCES_BENCHMARK_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _ANALYSES]
