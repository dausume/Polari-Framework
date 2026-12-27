"""
@module resources.compute_seed

AI capacity (aic-1): the three analyses as AnalysisDefinition rows, each with a one-call SolutionDefinition
(DirectInvocation -> AnalysisCall -> ReturnValue), so the CLI runs them through the generic /executeSolutionStepped
door and no route is written by hand. The same shape as tools_seed.

  resources-compute-record -> solution resources-run-compute-record  (custom/ai_capacity.record_compute)
  resources-compute-list   -> solution resources-run-compute-list    (custom/ai_capacity.compute_recorded)
  resources-ai-capacity    -> solution resources-run-ai-capacity     (custom/ai_capacity.ai_capacity)

No NodeComputeReading row is seeded: a row is a reading from a device, never an assumption.
"""
import json

from resources.tools_seed import _solution

_ANALYSES = (
    ('resources-compute-record', 'record_compute',
     {'node': 'PolariNodeMachine name of the device the reading is from',
      'reading': 'The reading `pol resources compute` took there (cpu_gflops, ram_available_mb, accelerators ...)',
      'observed_at': 'ISO time of the reading; empty = now'},
     'Keep a device\'s compute reading as its NodeComputeReading row (one per device; a new one replaces the old). '
     'Refuses an unknown device or a malformed reading and then writes nothing.'),
    ('resources-compute-list', 'compute_recorded', {'node': 'One PolariNodeMachine name; empty = every device'},
     'The NodeComputeReading rows as they stand. Reads only.'),
    ('resources-ai-capacity', 'ai_capacity',
     {'days': 'Training budget in days (default 7)',
      'mfu': 'Fraction of the measured throughput a training run achieves (default 0.5)',
      'headroom': 'Fraction of available memory a run may use (default 0.7)',
      'sync_every': 'Replicated cluster: steps between syncs, 1 = data parallel, >1 = local SGD (default 1)',
      'step_tokens': 'Tokens per optimiser step across all members (default 32768)',
      'link_efficiency': 'Fraction of the link speed a collective achieves (default 0.9)',
      'quant': 'Running a model: bf16 | int8 | int4 (default int4)',
      'min_tokens_per_s': 'Running a model: the slowest decoding that counts as runnable (default 5)',
      'prompt_tokens': 'Running a model: prompt length for the time to the first token (default 1000)',
      'hop_latency_ms': 'Running a model: network latency per hop between devices (default 0.5)'},
     'For TRAINING and for RUNNING a model, separately: what ONE computer can do alone (the core AI maximum) and what '
     'the devices can do clustered (the cluster equivalent: replicated / sharded for training; replicas / pipeline / '
     'tensor parallel for running), from the NodeComputeReading rows. Reads only; estimates by cited rules.'),
)


def _analysis(name, fn, params, description):
    return dict(name=name, domain='resources', callable_ref='resources.custom.ai_capacity:' + fn,
                description=description, params_json=json.dumps(params), enabled=True, is_prior=False,
                provenance_id='resources-ai-capacity-v1',
                notes='Reads and writes NodeComputeReading rows only; never measures (the measurement is the CLI\'s, '
                      'on the device).')


SEED_RESOURCES_COMPUTE_ANALYSES = [_analysis(n, fn, p, d) for n, fn, p, d in _ANALYSES]
SEED_RESOURCES_COMPUTE_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _ANALYSES]
