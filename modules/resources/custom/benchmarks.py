"""
@module resources.custom.benchmarks

Measured AI rates per device (aic-8): the torch-engines worker's POST /benchmark result, kept as an
AcceleratorBenchmark row, and read back as the same units a training plan uses (ai_units.rate's shape), with
basis 'measured'.

  record_benchmark(manager, node, result, observed_at)   one run -> its row (refuses a malformed result, writes nothing)
  benchmarks_recorded(manager, node='')                  the rows as they stand
  measured_rate(row, headroom, ram_bytes=0)              a row -> {atu_per_hour, aftu_per_hour, aiu_per_hour,
                                                         trainable_params, ...} (memory: the GPU's, or ram_bytes for
                                                         a CPU run, x headroom)
"""
import json
from datetime import datetime, timezone
from types import SimpleNamespace

from resources.custom import ai_units as au

ROW = 'AcceleratorBenchmark'
_g = lambda row, key, default=None: row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _table(manager, cls_name):
    tables = getattr(manager, 'objectTables', None)
    if tables is None:
        tables = {}
        manager.objectTables = tables
    return tables.setdefault(cls_name, {})


def _node_known(manager, node):
    rows = (getattr(manager, 'objectTables', None) or {}).get('PolariNodeMachine') or {}
    return any(_g(r, 'name') == node for r in rows.values())


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x >= 0 and x == x else None


def _save(manager, fields):
    table = _table(manager, ROW)
    row = next((r for r in table.values() if _g(r, 'name') == fields['name']), None)
    if row is None:
        if isinstance(manager, SimpleNamespace):
            table[fields['name']] = row = dict(fields)
        else:
            from resources.objects.inventory.AcceleratorBenchmark import AcceleratorBenchmark
            row = AcceleratorBenchmark(manager=manager, **fields)
    else:
        for k, v in fields.items():
            if isinstance(row, dict):
                row[k] = v
            else:
                setattr(row, k, v)
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason='resources-benchmark-record')
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass
    return row


def record_benchmark(manager, node='', result=None, observed_at=''):
    """Keep one benchmark run (the worker's /benchmark answer) as the device's AcceleratorBenchmark row for its
    target, replacing the last. Refuses an unknown device, a failed run, or a result missing a measured rate."""
    node = str(node or '').strip()
    if not node:
        return {'ok': False, 'error': 'node is required (the PolariNodeMachine the benchmark ran on)'}
    if not _node_known(manager, node):
        return {'ok': False, 'error': 'no PolariNodeMachine named "%s"' % node}
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except ValueError:
            return {'ok': False, 'error': 'result is not JSON'}
    if not isinstance(result, dict) or not result.get('ok'):
        return {'ok': False, 'error': 'not a successful benchmark result: %s' % (
            (result or {}).get('error') if isinstance(result, dict) else type(result).__name__)}
    try:
        mm, cp, dc = result['matmul'], result['copy'], result['decode']
        tr, ft = result['train'], result['finetune']
    except (KeyError, TypeError):
        return {'ok': False, 'error': 'the result lacks matmul / copy / decode / train / finetune'}
    vals = {'matmul_tflops': mm.get('tflops'), 'copy_gbps': cp.get('gbps'), 'decode_gbps': dc.get('gbps'),
            'train_tflops': tr.get('achieved_tflops'), 'atu_per_hour': tr.get('atu_per_hour'),
            'aftu_per_hour': ft.get('aftu_per_hour'), 'aiu_per_hour': dc.get('aiu_per_hour'),
            'train_params': tr.get('params'), 'aftu_per_atu': ft.get('aftu_per_atu') or 0,
            'train_efficiency_vs_matmul': tr.get('efficiency_vs_matmul') or 0, 'memory_gb': result.get('memory_gb') or 0}
    bad = sorted(k for k, v in vals.items() if _num(v) is None)
    if bad:
        return {'ok': False, 'error': 'not a number >= 0: %s' % ', '.join(bad)}
    if not (_num(vals['atu_per_hour']) > 0 and _num(vals['aiu_per_hour']) > 0):
        return {'ok': False, 'error': 'a benchmark with no measured training or decoding rate is not a measurement'}
    acc = result.get('accelerator') or {}
    target = 'accelerator' if acc else 'cpu'
    tv = result.get('torch') or {}
    fields = dict({k: float(v) for k, v in vals.items()}, train_params=int(vals['train_params']),
                  name='%s:%s' % (node, target), node_name=node, target=target,
                  device_name=str(acc.get('name') or ('cpu' if not acc else acc.get('type') or ''))[:120],
                  backend=str(tv.get('backend') or '')[:20], torch_version=str(tv.get('version') or '')[:40],
                  dtype=str(result.get('dtype') or '')[:20], size=str(result.get('size') or '')[:20],
                  observed_at=str(observed_at or '') or datetime.now(timezone.utc).isoformat(), is_prior=False,
                  notes='; '.join(str(n) for n in result.get('notes') or [])[:400])
    _save(manager, fields)
    return {'ok': True, 'node': node, 'target': target, 'row': fields}


def benchmarks_recorded(manager, node=''):
    node = str(node or '').strip()
    rows = [r for r in _table(manager, ROW).values() if not node or _g(r, 'node_name') == node]
    keys = ('name', 'node_name', 'target', 'device_name', 'backend', 'torch_version', 'dtype', 'memory_gb',
            'matmul_tflops', 'copy_gbps', 'decode_gbps', 'train_tflops', 'atu_per_hour', 'aftu_per_hour',
            'aftu_per_atu', 'aiu_per_hour', 'observed_at', 'notes')
    out = sorted(({k: _g(r, k) for k in keys} for r in rows), key=lambda o: o['name'] or '')
    return {'ok': True, 'node': node, 'rows': out, 'count': len(out)}


def measured_rate(row, headroom=0.7, ram_bytes=0.0):
    """A benchmark row as units, the shape of ai_units.rate, basis 'measured'. Memory: the GPU's total, or (a CPU
    run) ram_bytes; both x headroom."""
    mem = float(_g(row, 'memory_gb') or 0) * 1e9 or float(ram_bytes or 0)
    usable = mem * headroom
    atu_h = float(_g(row, 'atu_per_hour') or 0) or None
    aftu_h = float(_g(row, 'aftu_per_hour') or 0) or None
    aiu_h = float(_g(row, 'aiu_per_hour') or 0) or None
    eff = float(_g(row, 'train_efficiency_vs_matmul') or 0) or None
    return {'stack': 'measured', 'atu_per_hour': atu_h, 'atu_per_day': atu_h * 24 if atu_h else None,
            'aftu_per_hour': aftu_h, 'aftu_per_day': aftu_h * 24 if aftu_h else None,
            'finetunable_params': au.finetunable_params(usable), 'aiu_per_hour': aiu_h,
            'trainable_params': au.trainable_params(usable), 'runnable_params': au.runnable_params(usable),
            'efficiency': eff, 'bw_fraction': 1.0, 'basis': 'measured',
            'decode_bytes_s': float(_g(row, 'decode_gbps') or 0) * 1e9, 'usable_bytes': usable,
            'source': 'measured on %s (%s, torch %s, %s, %s): MLP-only training step; LoRA-shaped fine-tune' % (
                _g(row, 'node_name'), _g(row, 'device_name') or _g(row, 'target'), _g(row, 'torch_version') or '?',
                _g(row, 'backend') or '?', _g(row, 'observed_at') or '?')}
