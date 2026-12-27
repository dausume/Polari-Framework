"""
@module resources.custom.ai_capacity

AI capacity of the isle's devices (aic-1, aic-2): for TRAINING and for RUNNING a model, separately, what ONE
computer can do alone (its core AI maximum) and what the devices can do as a cluster (the cluster equivalent).

Four different capabilities, never summed into one number:
  training, one computer     bound by FLOP/s (6 per param per token, over 20 tokens per param) and 16 bytes/param
  training, clustered        replicated (adds compute, not memory) or sharded (adds memory, pays the network each step)
  running, one computer      bound by MEMORY BANDWIDTH (every generated token reads every weight once) and by
                             0.5-2 bytes/param; reading the prompt is the compute-bound part (2 FLOPs/param/token)
  running, clustered         replicas (more streams, no network per token, same size), pipeline (a bigger model:
                             layers split, each token crosses each device once), tensor parallel (each layer split:
                             two all-reduces per layer per token, which Ethernet latency makes slow)

  record_compute(manager, node, reading, observed_at='')   a reading taken on a device -> its NodeComputeReading row
  compute_recorded(manager, node='')                        the rows as they stand
  ai_capacity(manager, days=7, ...)                         both, for training and for running a model
  capacity(devices, ...)                                    the same over plain dicts (pure; the selftest's door)

The model (every constant a knob, every rule cited):
  training compute     6 * P FLOPs per token for a P-parameter dense model       (Kaplan et al. 2020, sec. 2.1)
  compute-optimal      20 tokens per parameter                                   (Hoffmann et al. 2022, 'Chinchilla')
                       so a model is trainable in a budget of F*T FLOPs when 6*P*20*P <= F*T: P <= sqrt(F*T/120)
  training memory      16 bytes/param: Adam, mixed precision (2 weights + 2 grads + 12 fp32 master/moments)
                                                                                 (Rajbhandari et al. 2020, ZeRO, sec. 3.1)
  fine-tune memory     QLoRA 4-bit frozen base: ~0.75 bytes/param with adapters and their optimiser (Dettmers et al. 2023)
  run memory           bytes/param by `quant`: bf16 2, int8 1, int4 0.5625 (4 bits + group scales, ~4.5 bits/weight
                       as GPTQ/AWQ group-128 and llama.cpp Q4_0 store it); weights only, the headroom covers the KV cache
  run speed            decoding one stream reads every weight once per token: tokens/s = bandwidth / (P * bytes/param)
                       (memory-bound decoding: Pope et al. 2022, 'Efficiently Scaling Transformer Inference', sec. 2);
                       a model counts as runnable at >= `min_tokens_per_s` (5, about reading speed)
  prompt               reading a prompt is compute-bound: 2 * P FLOPs per prompt token (Kaplan et al. 2020), so the
                       time to the first token of a `prompt_tokens` (1000) prompt = 2 * P * prompt_tokens / (F * mfu)
  run replicas         each device runs its own copy: a model no larger than one device runs, streams add up
  run pipeline         layers split over devices, the fastest memory filled first; one token's time = the sum over
                       stages of its weights / that device's bandwidth + per hop (`hop_latency_ms` 0.5 + one
                       activation of d_model * 2 bytes over the link); d_model from P = 12 * L * d^2 with d/L = 128
                       (the aspect ratio of Kaplan et al.'s models), so d = (128 P / 12)^(1/3)
  run tensor parallel  each layer split over all devices: 2 all-reduces of d_model per layer per token, each a ring of
                       2(n-1) hops (Shoeybi et al. 2019, Megatron-LM, sec. 3)
  usable memory        `headroom` (0.7) of what is available: the rest is activations, the framework, the OS
  achieved throughput  `mfu` (0.5) of the MEASURED matrix throughput: training runs other kernels too
  replicated cluster   (data parallel, or local SGD syncing every `sync_every` steps): every member holds the whole
                       model, so P is bounded by the members that can hold it; a sync is a ring all-reduce of the
                       fp32 gradients, 2*(n-1)/n * 4P bytes per member over the slowest link (Patarasuk & Yuan 2009)
  sharded cluster      (FSDP / ZeRO-3): the model's states are split, so P is bounded by the SUM of usable memory;
                       every step all-gathers the bf16 weights twice and reduce-scatters the grads, 3 * 2P * (n-1)/n
                       bytes per member (ZeRO paper, sec. 7.2.2: 1.5x the data-parallel volume) - not amortisable
  batch                `step_tokens` (32768) tokens per optimiser step across all members, split by speed, so the
                       members finish a step together
Every number in the answer says whether it came from a measurement or from these rules (`basis`).
"""
import json
import math

from resources.custom import ai_units as au
from datetime import datetime, timezone
from types import SimpleNamespace

ROW = 'NodeComputeReading'
DEFAULTS = {'days': 7.0, 'mfu': 0.5, 'headroom': 0.7, 'sync_every': 1, 'step_tokens': 32768, 'link_efficiency': 0.9,
            'quant': 'int4', 'min_tokens_per_s': 5.0, 'prompt_tokens': 1000, 'hop_latency_ms': 0.5}
QUANT = {'bf16': 2.0, 'int8': 1.0, 'int4': 0.5625}
FLOPS_PER_PARAM_PROMPT_TOKEN, ASPECT = 2.0, 128.0
BYTES_TRAIN, BYTES_QLORA = 16.0, 0.75
TOKENS_PER_PARAM, FLOPS_PER_PARAM_TOKEN = 20.0, 6.0
READING_KEYS = ('cpu_model', 'cpu_cores', 'cpu_flags', 'cpu_gflops', 'cpu_gflops_how', 'mem_gbps', 'load_avg', 'ram_total_mb',
                'ram_available_mb', 'nic_mbps', 'accelerators', 'torch_backend', 'notes')
_MIB = 1024.0 * 1024.0


# ---------------------------------------------------------------- rows
def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _table(manager, cls_name):
    tables = getattr(manager, 'objectTables', None)
    if tables is None:
        tables = {}
        manager.objectTables = tables
    return tables.setdefault(cls_name, {})


def _node_known(manager, node):
    rows = (getattr(manager, 'objectTables', None) or {}).get('PolariNodeMachine') or {}
    return any(_g(r, 'name') == node for r in rows.values())


def _save(manager, fields):
    table = _table(manager, ROW)
    row = next((r for r in table.values() if _g(r, 'name') == fields['name']), None)
    if row is None:
        if isinstance(manager, SimpleNamespace):
            table[fields['name']] = row = dict(fields)
        else:
            from resources.objects.inventory.NodeComputeReading import NodeComputeReading
            row = NodeComputeReading(manager=manager, **fields)
    else:
        for k, v in fields.items():
            if isinstance(row, dict):
                row[k] = v
            else:
                setattr(row, k, v)
    return row


def _persist(manager, reason):
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass


def _num(v, kind, lo=0):
    try:
        x = kind(v)
    except (TypeError, ValueError):
        return None
    return x if x >= lo and not (isinstance(x, float) and math.isnan(x)) else None


def record_compute(manager, node='', reading=None, observed_at=''):
    """Keep one device's compute reading (from `pol resources compute --record <node>`) as its NodeComputeReading
    row, replacing the last one. Refuses an unknown device or a malformed reading and then writes nothing."""
    node = str(node or '').strip()
    if not node:
        return {'ok': False, 'error': 'node is required (the PolariNodeMachine the reading was taken on)'}
    if not _node_known(manager, node):
        return {'ok': False, 'error': 'no PolariNodeMachine named "%s"' % node}
    if isinstance(reading, str):
        try:
            reading = json.loads(reading)
        except ValueError:
            return {'ok': False, 'error': 'reading is not JSON'}
    if not isinstance(reading, dict):
        return {'ok': False, 'error': 'reading must be an object'}
    extra = sorted(set(reading) - set(READING_KEYS))
    if extra:
        return {'ok': False, 'error': 'unknown key(s) in the reading: %s' % ', '.join(extra)}
    cores = _num(reading.get('cpu_cores'), int, 1)
    gflops = _num(reading.get('cpu_gflops', 0), float)
    gbps = _num(reading.get('mem_gbps', 0), float)
    load = _num(reading.get('load_avg', 0), float)
    ram_t, ram_a = _num(reading.get('ram_total_mb'), int, 1), _num(reading.get('ram_available_mb'), int)
    nic = _num(reading.get('nic_mbps', 0), int)
    accs = reading.get('accelerators') or []
    bad = [k for k, v in (('cpu_cores', cores), ('cpu_gflops', gflops), ('mem_gbps', gbps), ('load_avg', load), ('ram_total_mb', ram_t),
                          ('ram_available_mb', ram_a), ('nic_mbps', nic)) if v is None]
    if bad or not isinstance(accs, list):
        return {'ok': False, 'error': 'not a number >= 0: %s' % ', '.join(bad or ['accelerators (must be a list)'])}
    fields = {'name': node, 'node_name': node, 'cpu_model': str(reading.get('cpu_model') or '')[:160],
              'cpu_cores': cores, 'cpu_flags': str(reading.get('cpu_flags') or '')[:200], 'cpu_gflops': gflops,
              'cpu_gflops_how': str(reading.get('cpu_gflops_how') or '')[:160], 'mem_gbps': gbps, 'load_avg': load,
              'busy': load > cores / 2.0, 'ram_total_mb': ram_t, 'ram_available_mb': ram_a, 'nic_mbps': nic,
              'accelerators_json': json.dumps(accs), 'torch_backend': str(reading.get('torch_backend') or 'cpu'),
              'observed_at': str(observed_at or '') or datetime.now(timezone.utc).isoformat(), 'is_prior': False,
              'notes': str(reading.get('notes') or '')[:300]}
    _save(manager, fields)
    _persist(manager, 'resources-compute-record')
    return {'ok': True, 'node': node, 'row': dict(fields), 'busy': fields['busy']}


def compute_recorded(manager, node=''):
    node = str(node or '').strip()
    rows = [r for r in _table(manager, ROW).values() if not node or _g(r, 'node_name') == node]
    out = [{k: _g(r, k) for k in ('node_name', 'cpu_model', 'cpu_cores', 'cpu_gflops', 'cpu_gflops_how', 'mem_gbps', 'load_avg',
                                  'busy', 'ram_total_mb', 'ram_available_mb', 'nic_mbps', 'torch_backend',
                                  'observed_at')} for r in rows]
    for o, r in zip(out, rows):
        o['accelerators'] = json.loads(_g(r, 'accelerators_json') or '[]')
    return {'ok': True, 'node': node, 'rows': sorted(out, key=lambda o: o['node_name'] or ''), 'count': len(out)}


# ---------------------------------------------------------------- the model
def _device(row, k):
    """One device's figures for the model: the compute target it would train on (a ready GPU with a measured
    throughput, else the CPU), its effective FLOP/s and usable bytes."""
    accs = row.get('accelerators') or []
    measured = lambda a: a.get('tflops') and a.get('memoryMb') and a.get('gbps')
    gpu = next((a for a in accs if a.get('verdict') == 'ready' and measured(a)), None)
    unmeasured = [a for a in accs if a.get('verdict') == 'ready' and not measured(a)]
    if gpu:
        target, peak, mem = 'gpu %s (%s)' % (gpu.get('name') or gpu.get('deviceId', ''), gpu.get('backend', '')), \
            float(gpu['tflops']) * 1e12, float(gpu['memoryMb']) * _MIB
        bw = float(gpu['gbps']) * 1e9
    else:
        target, peak, mem = 'cpu', float(row.get('cpu_gflops') or 0) * 1e9, float(row.get('ram_available_mb') or 0) * _MIB
        bw = float(row.get('mem_gbps') or 0) * 1e9
    notes = []
    if not bw:
        notes.append('memory bandwidth not measured: no running-a-model figures (pol resources compute measures it)')
    if row.get('busy') and target == 'cpu':
        notes.append('measured while busy (load %.1f on %d cores): this is what was free, not what the device has'
                     % (row.get('load_avg') or 0, row.get('cpu_cores') or 0))
    if unmeasured:
        notes.append('%d ready GPU(s) not counted: no measured FLOP/s and bandwidth yet (torch-engines /benchmark)'
                     % len(unmeasured))
    return {'node': row['node_name'], 'target': target, 'flops': peak * k['mfu'], 'usable_bytes': mem * k['headroom'],
            'bandwidth': bw, 'nic_mbps': int(row.get('nic_mbps') or 0), 'notes': notes}


def _budget_params(flops, seconds):
    """Largest compute-optimal P a budget of flops*seconds trains: 6*P*20*P <= F*T."""
    return math.sqrt(max(flops, 0) * seconds / (FLOPS_PER_PARAM_TOKEN * TOKENS_PER_PARAM)) if flops > 0 else 0.0


def _fmt_params(p):
    for unit, div in (('B', 1e9), ('M', 1e6), ('K', 1e3)):
        if p >= div:
            return '%.3g%s' % (p / div, unit)
    return '%d' % p


def _single(d, seconds):
    mem_p = d['usable_bytes'] / BYTES_TRAIN
    bud_p = _budget_params(d['flops'], seconds)
    p = min(mem_p, bud_p)
    return {'node': d['node'], 'target': d['target'], 'effective_gflops': round(d['flops'] / 1e9, 1),
            'usable_gb': round(d['usable_bytes'] / 1e9, 2),
            'train_params': int(p), 'train_params_text': _fmt_params(p),
            'bound_by': 'memory' if mem_p < bud_p else 'compute budget',
            'train_params_memory': int(mem_p), 'train_params_budget': int(bud_p),
            'tokens_per_s_at_that_size': round(d['flops'] / (FLOPS_PER_PARAM_TOKEN * p), 1) if p else 0.0,
            'finetune_qlora_params': int(d['usable_bytes'] / BYTES_QLORA), 'notes': d['notes']}


def _step_efficiency(p, flops_sum, comm_bytes, link_bps, k, every):
    """compute / (compute + communication) of one optimiser step (or one sync round of `every` steps)."""
    comp = FLOPS_PER_PARAM_TOKEN * p * k['step_tokens'] * every / flops_sum
    comm = comm_bytes / link_bps if link_bps > 0 else float('inf')
    return comp / (comp + comm) if comp + comm > 0 else 0.0, comp, comm


def _largest_feasible(candidates, seconds):
    """The largest P on the grid whose effective cluster throughput trains it compute-optimally in the budget."""
    best = None
    for p, feff, extra in candidates:
        if feff > 0 and FLOPS_PER_PARAM_TOKEN * TOKENS_PER_PARAM * p * p <= feff * seconds:
            best = (p, feff, extra)
    return best


def _grid(top):
    p, out = 1e5, []
    while p <= top:
        out.append(p)
        p *= 1.05
    return out


def _replicated(devs, seconds, k):
    """Every member holds the whole model; sync = ring all-reduce of fp32 grads every `sync_every` steps."""
    cands = []
    top = max((d['usable_bytes'] / BYTES_TRAIN for d in devs), default=0)
    for p in _grid(top):
        members = [d for d in devs if d['usable_bytes'] / BYTES_TRAIN >= p and d['flops'] > 0]
        if not members:
            continue
        n = len(members)
        fsum = sum(d['flops'] for d in members)
        link = min(d['nic_mbps'] for d in members) * 1e6 / 8 * k['link_efficiency'] if n > 1 else float('inf')
        comm_bytes = 2.0 * (n - 1) / n * 4.0 * p if n > 1 else 0.0
        eff, comp, comm = _step_efficiency(p, fsum, comm_bytes, link, k, k['sync_every']) if n > 1 else (1.0, 0, 0)
        cands.append((p, fsum * eff, {'members': [d['node'] for d in members], 'efficiency': eff,
                                      'compute_s': comp, 'comm_s': comm if n > 1 else 0.0}))
    return cands


def _sharded(devs, seconds, k):
    """FSDP / ZeRO-3: states split over all members; 3 bf16 collectives of the model every step."""
    members = [d for d in devs if d['flops'] > 0 and d['usable_bytes'] > 0]
    if len(members) < 2:
        return []
    n = len(members)
    fsum = sum(d['flops'] for d in members)
    link = min(d['nic_mbps'] for d in members) * 1e6 / 8 * k['link_efficiency']
    top = sum(d['usable_bytes'] for d in members) / BYTES_TRAIN
    cands = []
    for p in _grid(top):
        comm_bytes = 3.0 * 2.0 * p * (n - 1) / n
        eff, comp, comm = _step_efficiency(p, fsum, comm_bytes, link, k, 1)
        cands.append((p, fsum * eff, {'members': [d['node'] for d in members], 'efficiency': eff,
                                      'compute_s': comp, 'comm_s': comm}))
    return cands


def _strategy(name, cands, seconds, best_single_flops, note):
    if not cands:
        return {'strategy': name, 'possible': False, 'why': note}
    fit = _largest_feasible(cands, seconds)
    biggest = cands[-1]
    out = {'strategy': name, 'possible': True, 'note': note,
           'largest_that_fits_params': int(biggest[0]), 'largest_that_fits_text': _fmt_params(biggest[0]),
           'largest_that_fits_efficiency': round(biggest[2]['efficiency'], 3),
           'largest_that_fits_members': biggest[2]['members'],
           'largest_that_fits_days': round(FLOPS_PER_PARAM_TOKEN * TOKENS_PER_PARAM * biggest[0] ** 2
                                           / biggest[1] / 86400.0, 1) if biggest[1] else None}
    out['largest_that_fits_time_text'] = (au.fmt_duration(out['largest_that_fits_days'] * 24.0, training=True)
                                          if out['largest_that_fits_days'] is not None else None)
    if fit:
        p, feff, extra = fit
        out.update({'train_params': int(p), 'train_params_text': _fmt_params(p), 'members': extra['members'],
                    'efficiency': round(extra['efficiency'], 3), 'effective_gflops': round(feff / 1e9, 1),
                    'step_compute_s': round(extra['compute_s'], 3), 'step_comm_s': round(extra['comm_s'], 3),
                    'equivalent_of_best_single': round(feff / best_single_flops, 2) if best_single_flops else None})
    else:
        out.update({'train_params': 0, 'train_params_text': '0', 'why': 'nothing on the grid trains in the budget'})
    return out


# ---------------------------------------------------------------- running a model
def _d_model(p):
    """Width of a dense transformer of P params at the aspect ratio d/L = ASPECT: P = 12 L d^2 -> d = (ASPECT P/12)^(1/3)."""
    return (ASPECT * p / 12.0) ** (1.0 / 3.0)


def _run_single(d, k):
    """What one device runs alone: the largest model that fits AND decodes at >= min_tokens_per_s, per quantisation."""
    per_quant = {}
    for q, bpp in QUANT.items():
        p_mem = d['usable_bytes'] / bpp
        p_speed = d['bandwidth'] / (bpp * k['min_tokens_per_s']) if d['bandwidth'] else 0.0
        p = min(p_mem, p_speed)
        per_quant[q] = {'params': int(p), 'params_text': _fmt_params(p),
                        'bound_by': 'memory' if p_mem <= p_speed else 'memory bandwidth',
                        'fits_params': int(p_mem), 'fits_text': _fmt_params(p_mem),
                        'tokens_per_s_at_fit': round(d['bandwidth'] / (p_mem * bpp), 2) if d['bandwidth'] and p_mem else 0.0}
    h = per_quant[k['quant']]
    p = h['params']
    return {'node': d['node'], 'target': d['target'], 'quant': k['quant'], 'bandwidth_gbps': round(d['bandwidth'] / 1e9, 1),
            'run_params': p, 'run_params_text': h['params_text'], 'bound_by': h['bound_by'],
            'tokens_per_s_at_that_size': round(d['bandwidth'] / (p * QUANT[k['quant']]), 2) if p else 0.0,
            'first_token_s': round(FLOPS_PER_PARAM_PROMPT_TOKEN * p * k['prompt_tokens'] / d['flops'], 2)
            if p and d['flops'] else None,
            'per_quant': per_quant, 'notes': d['notes']}


def _run_replicas(devs, runs, k):
    """Each device its own copy: streams add up, no network per token. The size is the largest that at least two
    devices run at the speed floor (the second-largest single-device run size); smaller devices sit out."""
    bpp = QUANT[k['quant']]
    sizes = sorted((r['run_params'] for r in runs if r['run_params']), reverse=True)
    if len(sizes) < 2:
        return {'strategy': 'replicas', 'possible': False,
                'why': 'fewer than two devices run any model at %g tokens/s' % k['min_tokens_per_s']}
    p = sizes[1]
    rate = lambda d: d['bandwidth'] / (p * bpp) if d['bandwidth'] else 0.0
    members = [d for d in devs if d['usable_bytes'] >= p * bpp and rate(d) >= k['min_tokens_per_s'] * 0.999]
    total = sum(rate(d) for d in members)
    best = max(rate(d) for d in members)
    return {'strategy': 'replicas', 'possible': True,
            'note': 'each device runs its own copy: more streams and more total tokens/s, never a larger model',
            'run_params': p, 'run_params_text': _fmt_params(p), 'members': [d['node'] for d in members],
            'total_tokens_per_s': round(total, 2),
            'streams_at_min_speed': int(sum(rate(d) // k['min_tokens_per_s'] for d in members)),
            'equivalent_of_best_single': round(total / best, 2) if best else None}


def _pipeline_time(p, devs, k):
    """One token through a pipeline holding P: fill the fastest memory first; the sum of each stage's weights over its
    bandwidth, plus a hop per extra stage. Returns (seconds per token, stages) or (None, why)."""
    bpp, left, stages = QUANT[k['quant']], p * QUANT[k['quant']], []
    for d in sorted((d for d in devs if d['bandwidth'] and d['usable_bytes']), key=lambda d: -d['bandwidth']):
        if left <= 0:
            break
        take = min(left, d['usable_bytes'])
        stages.append((d, take))
        left -= take
    if left > 0:
        return None, 'does not fit in the devices together'
    t = sum(b / d['bandwidth'] for d, b in stages)
    if len(stages) > 1:
        link = min(d['nic_mbps'] for d, _ in stages) * 1e6 / 8 * k['link_efficiency']
        hop = k['hop_latency_ms'] / 1000.0 + (_d_model(p) * 2.0 / link if link else float('inf'))
        t += (len(stages) - 1) * hop
    return t, [d['node'] for d, _ in stages]


def _run_pipeline(devs, core, k):
    usable = [d for d in devs if d['bandwidth'] and d['usable_bytes']]
    if len(usable) < 2:
        return {'strategy': 'pipeline', 'possible': False, 'why': 'fewer than two devices with a measured bandwidth'}
    top = sum(d['usable_bytes'] for d in usable) / QUANT[k['quant']]
    best, biggest = None, None
    for p in _grid(top):
        t, stages = _pipeline_time(p, usable, k)
        if t is None:
            continue
        if len(stages) < 2:
            continue                      # one stage is one device: the single-device answer, not a pipeline
        biggest = (p, t, stages)
        if 1.0 / t >= k['min_tokens_per_s']:
            best = (p, t, stages)
    out = {'strategy': 'pipeline', 'possible': True,
           'note': 'layers split over devices: a larger model than any one holds; one stream is no faster (it crosses '
                   'every stage in turn); several streams can overlap in the stages'}
    if biggest:
        out.update({'largest_that_fits_params': int(biggest[0]), 'largest_that_fits_text': _fmt_params(biggest[0]),
                    'largest_that_fits_tokens_per_s': round(1.0 / biggest[1], 2), 'largest_that_fits_stages': biggest[2]})
    if best:
        out.update({'run_params': int(best[0]), 'run_params_text': _fmt_params(best[0]), 'stages': best[2],
                    'tokens_per_s': round(1.0 / best[1], 2),
                    'gain_over_core': round(best[0] / core['run_params'], 2) if core['run_params'] else None})
    else:
        out.update({'run_params': 0, 'run_params_text': '0',
                    'why': 'no split over two or more devices reaches %g tokens/s: one stream reads every stage in '
                           'turn, so splitting adds memory, not speed, and the bandwidth bound already limits one '
                           'device (%s)' % (k['min_tokens_per_s'], core['run_params_text'])})
    return out


def _tensor_time(p, usable, k):
    n, bpp, d_model = len(usable), QUANT[k['quant']], _d_model(p)
    layers = d_model / ASPECT
    link = min(d['nic_mbps'] for d in usable) * 1e6 / 8 * k['link_efficiency']
    t_mem = p * bpp / sum(d['bandwidth'] for d in usable)
    t_net = 2 * layers * 2 * (n - 1) * (k['hop_latency_ms'] / 1000.0 + ((d_model * 2.0 / n) / link if link else float('inf')))
    return t_mem, t_net


def _run_tensor(devs, core, k):
    """Each layer split over every device (memory split evenly by bandwidth, an ideal): per token the weights are read
    in parallel, then 2 ring all-reduces of d_model per layer, each 2(n-1) hops."""
    usable = [d for d in devs if d['bandwidth'] and d['usable_bytes']]
    if len(usable) < 2:
        return {'strategy': 'tensor parallel', 'possible': False, 'why': 'fewer than two devices with a measured bandwidth'}
    bpp = QUANT[k['quant']]
    cap = min(d['usable_bytes'] / (d['bandwidth'] / sum(x['bandwidth'] for x in usable)) for d in usable) / bpp
    best = None
    for p in _grid(cap):
        t_mem, t_net = _tensor_time(p, usable, k)
        if 1.0 / (t_mem + t_net) >= k['min_tokens_per_s']:
            best = (p, t_mem, t_net)
    at = core['run_params'] or 0
    c_mem, c_net = _tensor_time(at, usable, k) if at else (0.0, 0.0)
    out = {'strategy': 'tensor parallel', 'possible': True, 'members': [d['node'] for d in usable],
           'at_core_size_tokens_per_s': round(1.0 / (c_mem + c_net), 2) if at else None,
           'at_core_size_weights_s': round(c_mem, 4), 'at_core_size_network_s': round(c_net, 4),
           'recommended': bool(at) and c_net < c_mem,
           'note': 'each layer split over every device: the memory reads run in parallel, but every layer waits on '
                   'two all-reduces over the network; worth it only when the link is fast next to the memory'}
    if best:
        out.update({'run_params': int(best[0]), 'run_params_text': _fmt_params(best[0]),
                    'tokens_per_s': round(1.0 / (best[1] + best[2]), 2),
                    'gain_over_core': round(best[0] / core['run_params'], 2) if core['run_params'] else None})
    else:
        out.update({'run_params': 0, 'run_params_text': '0', 'why': 'the network time alone is above the speed floor'})
    return out


# ---------------------------------------------------------------- the answer
def _knobs(days, knobs):
    k = dict(DEFAULTS)
    k.update({key: v for key, v in knobs.items() if key in DEFAULTS and v not in (None, '')})
    if days not in (None, ''):
        k['days'] = days
    try:
        for key in ('days', 'mfu', 'headroom', 'link_efficiency', 'min_tokens_per_s', 'hop_latency_ms'):
            k[key] = float(k[key])
        k['sync_every'], k['step_tokens'] = max(1, int(k['sync_every'])), max(1, int(k['step_tokens']))
        k['prompt_tokens'] = max(1, int(k['prompt_tokens']))
    except (TypeError, ValueError) as exc:
        return None, 'a knob is not a number: %s' % exc
    if not (0 < k['mfu'] <= 1 and 0 < k['headroom'] <= 1 and 0 < k['link_efficiency'] <= 1 and k['days'] > 0
            and k['min_tokens_per_s'] > 0 and k['hop_latency_ms'] >= 0):
        return None, 'mfu, headroom and link_efficiency must be in (0, 1]; days and min_tokens_per_s > 0'
    if k['quant'] not in QUANT:
        return None, 'quant must be one of %s' % ', '.join(QUANT)
    return k, ''


def capacity(devices, days=None, **knobs):
    """Training and running a model, each: the core AI maximum (one computer alone) and the cluster equivalent."""
    k, why = _knobs(days, knobs)
    if k is None:
        return {'ok': False, 'error': why}
    seconds = k['days'] * 86400.0
    devs = [_device(r, k) for r in devices]
    if not devs:
        return {'ok': False, 'error': 'no compute readings yet: run `pol resources compute --record <node>` on each device'}
    # training
    singles = sorted((_single(d, seconds) for d in devs), key=lambda s: -s['train_params'])
    core = singles[0]
    best_flops = max(d['flops'] for d in devs)
    replicated = _strategy(
        'replicated' if k['sync_every'] == 1 else 'replicated, local SGD every %d steps' % k['sync_every'],
        _replicated(devs, seconds, k), seconds, best_flops,
        'every member holds the whole model: adds compute, not memory; a member too small to hold it sits out')
    sharded = _strategy('sharded (FSDP / ZeRO-3)', _sharded(devs, seconds, k), seconds, best_flops,
                        'the model is split over the members: adds memory, but pays the network on every step')
    cluster_best = max((s for s in (replicated, sharded) if s.get('train_params')), key=lambda s: s['train_params'],
                       default=None)
    # running a model
    runs = sorted((_run_single(d, k) for d in devs), key=lambda s: -s['run_params'])
    run_core = runs[0]
    pipeline = _run_pipeline(devs, run_core, k)
    replicas = _run_replicas(devs, runs, k)
    tensor = _run_tensor(devs, run_core, k)
    return {'ok': True, 'knobs': k, 'devices': len(devs),
            'training': {
                'core_ai_maximum': core, 'per_device': singles,
                'cluster_equivalent': {'replicated': replicated, 'sharded': sharded,
                                       'best': cluster_best['strategy'] if cluster_best else None,
                                       'train_params': cluster_best['train_params'] if cluster_best else 0,
                                       'train_params_text': cluster_best['train_params_text'] if cluster_best else '0',
                                       'gain_over_core': round(cluster_best['train_params'] / core['train_params'], 2)
                                       if cluster_best and core['train_params'] else None}},
            'inference': {
                'core_ai_maximum': run_core, 'per_device': runs,
                'cluster_equivalent': {
                    'replicas': replicas, 'pipeline': pipeline, 'tensor_parallel': tensor,
                    'largest_model': max((('one device', run_core['run_params'], run_core['run_params_text']),
                                          ('pipeline', pipeline.get('run_params', 0), pipeline.get('run_params_text')),
                                          ('tensor parallel', tensor.get('run_params', 0), tensor.get('run_params_text'))),
                                         key=lambda x: x[1])[0],
                    'largest_model_params_text': max((run_core['run_params_text'], run_core['run_params']),
                                                     (pipeline.get('run_params_text'), pipeline.get('run_params', 0)),
                                                     (tensor.get('run_params_text'), tensor.get('run_params', 0)),
                                                     key=lambda x: x[1])[0],
                    'most_throughput': 'replicas' if replicas.get('possible') else 'one device'}},
            'basis': 'compute: measured matrix throughput x mfu; memory: measured available x headroom; bandwidth: '
                     'measured copy (a floor); the rest are the cited rules in resources/custom/ai_capacity.py '
                     '(estimates, not a training or serving run)'}


def ai_capacity(manager, days='', mfu='', headroom='', sync_every='', step_tokens='', link_efficiency='', quant='',
                min_tokens_per_s='', prompt_tokens='', hop_latency_ms=''):
    rows = compute_recorded(manager)['rows']
    return capacity(rows, days=days or None, mfu=mfu, headroom=headroom, sync_every=sync_every,
                    step_tokens=step_tokens, link_efficiency=link_efficiency, quant=quant,
                    min_tokens_per_s=min_tokens_per_s, prompt_tokens=prompt_tokens, hop_latency_ms=hop_latency_ms)
