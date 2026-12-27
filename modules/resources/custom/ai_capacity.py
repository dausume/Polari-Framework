"""
@module resources.custom.ai_capacity

AI capacity of the isle's devices (aic-1): what ONE computer can train alone (its core AI maximum) and what the
devices can do as a cluster (the cluster equivalent). They are different capabilities: a cluster adds compute but
not memory per member unless the model is sharded, and sharding pays for the network on every step. So the answer is
never one summed number; it is the single-device ceiling, and two cluster strategies each with its own bound.

  record_compute(manager, node, reading, observed_at='')   a reading taken on a device -> its NodeComputeReading row
  compute_recorded(manager, node='')                        the rows as they stand
  ai_capacity(manager, days=7, ...)                         the core AI maximum and the cluster equivalent
  capacity(devices, ...)                                    the same over plain dicts (pure; the selftest's door)

The model (every constant a knob, every rule cited):
  training compute     6 * P FLOPs per token for a P-parameter dense model       (Kaplan et al. 2020, sec. 2.1)
  compute-optimal      20 tokens per parameter                                   (Hoffmann et al. 2022, 'Chinchilla')
                       so a model is trainable in a budget of F*T FLOPs when 6*P*20*P <= F*T: P <= sqrt(F*T/120)
  training memory      16 bytes/param: Adam, mixed precision (2 weights + 2 grads + 12 fp32 master/moments)
                                                                                 (Rajbhandari et al. 2020, ZeRO, sec. 3.1)
  fine-tune memory     QLoRA 4-bit frozen base: ~0.75 bytes/param with adapters and their optimiser (Dettmers et al. 2023)
  inference memory     2 bytes/param bf16, 0.5 bytes/param 4-bit (weights only; the headroom covers the KV cache)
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
from datetime import datetime, timezone
from types import SimpleNamespace

ROW = 'NodeComputeReading'
DEFAULTS = {'days': 7.0, 'mfu': 0.5, 'headroom': 0.7, 'sync_every': 1, 'step_tokens': 32768, 'link_efficiency': 0.9}
BYTES_TRAIN, BYTES_QLORA, BYTES_BF16, BYTES_INT4 = 16.0, 0.75, 2.0, 0.5
TOKENS_PER_PARAM, FLOPS_PER_PARAM_TOKEN = 20.0, 6.0
READING_KEYS = ('cpu_model', 'cpu_cores', 'cpu_flags', 'cpu_gflops', 'cpu_gflops_how', 'load_avg', 'ram_total_mb',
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
    load = _num(reading.get('load_avg', 0), float)
    ram_t, ram_a = _num(reading.get('ram_total_mb'), int, 1), _num(reading.get('ram_available_mb'), int)
    nic = _num(reading.get('nic_mbps', 0), int)
    accs = reading.get('accelerators') or []
    bad = [k for k, v in (('cpu_cores', cores), ('cpu_gflops', gflops), ('load_avg', load), ('ram_total_mb', ram_t),
                          ('ram_available_mb', ram_a), ('nic_mbps', nic)) if v is None]
    if bad or not isinstance(accs, list):
        return {'ok': False, 'error': 'not a number >= 0: %s' % ', '.join(bad or ['accelerators (must be a list)'])}
    fields = {'name': node, 'node_name': node, 'cpu_model': str(reading.get('cpu_model') or '')[:160],
              'cpu_cores': cores, 'cpu_flags': str(reading.get('cpu_flags') or '')[:200], 'cpu_gflops': gflops,
              'cpu_gflops_how': str(reading.get('cpu_gflops_how') or '')[:160], 'load_avg': load,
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
    out = [{k: _g(r, k) for k in ('node_name', 'cpu_model', 'cpu_cores', 'cpu_gflops', 'cpu_gflops_how', 'load_avg',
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
    gpu = next((a for a in accs if a.get('verdict') == 'ready' and a.get('tflops') and a.get('memoryMb')), None)
    unmeasured = [a for a in accs if a.get('verdict') == 'ready' and not (a.get('tflops') and a.get('memoryMb'))]
    if gpu:
        target, peak, mem = 'gpu %s (%s)' % (gpu.get('name') or gpu.get('deviceId', ''), gpu.get('backend', '')), \
            float(gpu['tflops']) * 1e12, float(gpu['memoryMb']) * _MIB
    else:
        target, peak, mem = 'cpu', float(row.get('cpu_gflops') or 0) * 1e9, float(row.get('ram_available_mb') or 0) * _MIB
    notes = []
    if row.get('busy') and target == 'cpu':
        notes.append('measured while busy (load %.1f on %d cores): this is what was free, not what the device has'
                     % (row.get('load_avg') or 0, row.get('cpu_cores') or 0))
    if unmeasured:
        notes.append('%d ready GPU(s) not counted: no measured throughput yet (torch-engines /benchmark on the device)'
                     % len(unmeasured))
    return {'node': row['node_name'], 'target': target, 'flops': peak * k['mfu'], 'usable_bytes': mem * k['headroom'],
            'nic_mbps': int(row.get('nic_mbps') or 0), 'notes': notes}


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
            'finetune_qlora_params': int(d['usable_bytes'] / BYTES_QLORA),
            'inference_bf16_params': int(d['usable_bytes'] / BYTES_BF16),
            'inference_int4_params': int(d['usable_bytes'] / BYTES_INT4), 'notes': d['notes']}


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
    if fit:
        p, feff, extra = fit
        out.update({'train_params': int(p), 'train_params_text': _fmt_params(p), 'members': extra['members'],
                    'efficiency': round(extra['efficiency'], 3), 'effective_gflops': round(feff / 1e9, 1),
                    'step_compute_s': round(extra['compute_s'], 3), 'step_comm_s': round(extra['comm_s'], 3),
                    'equivalent_of_best_single': round(feff / best_single_flops, 2) if best_single_flops else None})
    else:
        out.update({'train_params': 0, 'train_params_text': '0', 'why': 'nothing on the grid trains in the budget'})
    return out


def capacity(devices, days=None, **knobs):
    """The core AI maximum and the cluster equivalent over plain device dicts (compute_recorded's rows)."""
    k = dict(DEFAULTS)
    k.update({key: v for key, v in knobs.items() if key in DEFAULTS and v not in (None, '')})
    if days not in (None, ''):
        k['days'] = days
    for key in ('days', 'mfu', 'headroom', 'link_efficiency'):
        k[key] = float(k[key])
    k['sync_every'], k['step_tokens'] = max(1, int(k['sync_every'])), max(1, int(k['step_tokens']))
    if not (0 < k['mfu'] <= 1 and 0 < k['headroom'] <= 1 and 0 < k['link_efficiency'] <= 1 and k['days'] > 0):
        return {'ok': False, 'error': 'mfu, headroom and link_efficiency must be in (0, 1]; days > 0'}
    seconds = k['days'] * 86400.0
    devs = [_device(r, k) for r in devices]
    if not devs:
        return {'ok': False, 'error': 'no compute readings yet: run `pol resources compute --record <node>` on each device'}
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
    return {'ok': True, 'knobs': k, 'devices': len(devs),
            'core_ai_maximum': core, 'per_device': singles,
            'cluster_equivalent': {'replicated': replicated, 'sharded': sharded,
                                   'best': cluster_best['strategy'] if cluster_best else None,
                                   'train_params': cluster_best['train_params'] if cluster_best else 0,
                                   'train_params_text': cluster_best['train_params_text'] if cluster_best else '0',
                                   'gain_over_core': round(cluster_best['train_params'] / core['train_params'], 2)
                                   if cluster_best and core['train_params'] else None},
            'basis': 'compute: measured matrix throughput x mfu; memory: measured available x headroom; the rest '
                     'are the cited rules in resources/custom/ai_capacity.py (estimates, not a training run)'}


def ai_capacity(manager, days='', mfu='', headroom='', sync_every='', step_tokens='', link_efficiency=''):
    rows = compute_recorded(manager)['rows']
    return capacity(rows, days=days or None, mfu=mfu, headroom=headroom, sync_every=sync_every,
                    step_tokens=step_tokens, link_efficiency=link_efficiency)
