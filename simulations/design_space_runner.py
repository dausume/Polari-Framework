"""
@module simulations.design_space_runner

mpe-18: run a DesignSpaceDefinition as Polari rows, in bounded batches (the run_step / belt_search /
run_stage_search pattern: no background thread exists in Polari, so every call does a bounded amount of work and
saves it; the caller, a page or a no-code loop, keeps calling until the run is complete).

How a batch works (replay with memo):
  1. rebuild an Explorer (simulations.design_space) with the run's RNG seed;
  2. answer every point this run already evaluated from its DesignSpacePoint rows (no evaluator call);
  3. replay the definition's plan from the top; the first NEW point evaluates, is saved at once
     (DesignSpacePoint + the run's counters, explicit saveInstanceInDB as simulation_runner.run_step does);
  4. when the batch budget (points and wall seconds) is spent the replay stops (BatchExhausted) and the call returns.
  The Explorer is deterministic given its seed and the same evaluation results, so the next call replays to the
  same place and continues. A killed process loses at most the batch in flight.
On completion: LimitStateSurface rows (design_space_ref = the run), the report, then points pruned per the policy.
While a run is in progress every point is kept (they are its replay memo); pruning happens only at completion.

Gate: each batch runs inside simulationLocks.gate.simulation_gate(kind 'search'); called from a solution, it passes
straight through on the solution's lease. Batches stay under the lease TTL by the wall budget (default 90 s < 120 s).
"""
import importlib
import inspect
import json
import math
import time
from datetime import datetime, timezone

from materialsScience.solenoid_study_rows import _is_live, _upsert

DEFAULT_POLICY = {'points': 'deciding', 'fields': 'summary'}
BATCH_POINTS = 25
BATCH_SECONDS = 90.0
SEARCH_ORIGINS = ('seed', 'explore')          # sampling origins; everything else is boundary search (deciding)


class BatchExhausted(Exception):
    """The batch budget is spent: stop the replay here; the next call continues."""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _find(manager, cls_name, name):
    return next((r for r in (manager.objectTables.get(cls_name) or {}).values()
                 if getattr(r, 'name', None) == name), None)


def _save(manager, row):
    db = getattr(manager, 'db', None)
    if db is not None and hasattr(db, 'saveInstanceInDB'):
        db.saveInstanceInDB(row)


def _backstop(manager, reason):
    if _is_live(manager):
        try:
            from polariApiServer.persist_debounce import schedule_persist
            schedule_persist(manager, reason=reason)
        except Exception:
            pass


def resolve_evaluator(ref, kwargs):
    """'module:function' + JSON kwargs -> fn(point). Only the kwargs the function accepts are passed."""
    mod, fn = ref.split(':')
    f = getattr(importlib.import_module(mod), fn)
    sig = inspect.signature(f).parameters
    kw = {k: v for k, v in (kwargs or {}).items() if k in sig}
    return lambda pt: f(pt, **kw)


def size_key_from(spec):
    """{product: [[size field, power], ...]} -> fn(point record) -> float (None when unset)."""
    terms = (spec or {}).get('product')
    if not terms:
        return None

    def key(rec):
        s = rec.get('size') or {}
        v = 1.0
        for f, pw in terms:
            v *= float(s.get(f, 0.0)) ** pw
        return v
    return key


def _points(manager, run_name):
    rows = [r for r in (manager.objectTables.get('DesignSpacePoint') or {}).values()
            if getattr(r, 'run_ref', None) == run_name]
    return sorted(rows, key=lambda r: r.idx)


def _policy(defn, run_override=None):
    pol = dict(DEFAULT_POLICY)
    pol.update(json.loads(defn.persist_policy_json or '{}'))
    pol.update(run_override or {})
    if pol['points'] not in ('all', 'deciding', 'none'):
        raise ValueError("persist policy points must be all | deciding | none")
    return pol


def planned_evaluations(plan):
    """A rough count for the storage estimate (boundary searches counted at their typical cost)."""
    n = 0
    for op in plan:
        o = op.get('op')
        n += op.get('n', 0) if o in ('seed', 'explore') else 40 if o == 'expand' else \
            12 * op.get('n_pairs', 8) if o == 'limit_states' else 20
    return n


def start_run(manager, definition, run_name='', rng_seed=0, persist_policy=None):
    """A DesignSpaceRun for a definition (pending), with its storage estimate. Re-starting an existing pending /
    running run returns it unchanged (resume); a complete one is refused (start a new name)."""
    defn = _find(manager, 'DesignSpaceDefinition', definition)
    if defn is None:
        return {'ok': False, 'error': 'no DesignSpaceDefinition %r' % definition}
    from simulations.design_space_run import DesignSpaceRun
    name = run_name or '%s--run-%d' % (definition, int(rng_seed))
    old = _find(manager, 'DesignSpaceRun', name)
    if old is not None:
        if old.state == 'complete':
            return {'ok': False, 'error': 'run %s is complete; start a new run name' % name}
        return {'ok': True, 'run': name, 'resumed': True, 'state': old.state}
    pol = _policy(defn, persist_policy)
    plan = json.loads(defn.plan_json or '[]')
    n = planned_evaluations(plan)
    axes = json.loads(defn.axes_json or '[]')
    bpp = 900 + 60 * len(axes) + 450 * 8          # point + key + ~8 modes x (margin, detail): measured order, refined
    est = {'bytesPerPoint': bpp, 'plannedEvaluations': n, 'estimatedBytesInProgress': bpp * n,
           'estimatedBytesKept': bpp * n if pol['points'] == 'all' else int(bpp * n * 0.35)
           if pol['points'] == 'deciding' else 0,
           'basis': 'bytes per point from the row layout (refined from real rows after the first batch); planned '
                    'evaluations from the plan (boundary searches at typical cost); deciding keeps ~35 % (rough)'}
    row = _upsert(manager, DesignSpaceRun, {
        'name': name, 'definition_ref': definition, 'state': 'pending', 'rng_seed': int(rng_seed),
        'persist_policy_json': json.dumps(pol), 'storage_estimate_json': json.dumps(est),
        'started_at': _now(), 'updated_at': _now(), 'provenance': 'mpe-18 design_space_runner'})
    _backstop(manager, 'design-space start')
    return {'ok': True, 'run': row.name, 'state': row.state, 'storageEstimate': est, 'policy': pol}


def _explorer(manager, defn, run, budget_points, budget_s, new_rows):
    from simulations.design_space import Explorer
    from simulations.design_space_point import DesignSpacePoint
    axes = json.loads(defn.axes_json or '[]')
    memo = {tuple(json.loads(p.key_json)): p for p in _points(manager, run.name)}
    evaluate = resolve_evaluator(defn.evaluator_ref, json.loads(defn.evaluator_kwargs_json or '{}'))
    t0 = time.time()
    state = {'new': 0, 'last_s': 0.0, 'memo_hit': False}
    holder = {}

    def wrapped(merged):
        k = holder['E']._key(merged)
        hit = memo.get(k)
        if hit is not None:
            state['memo_hit'] = True
            return {'ok': hit.ok, 'modes': json.loads(hit.modes_json), 'size': json.loads(hit.size_json) or None,
                    **json.loads(hit.extra_json or '{}')}
        # stop before a point whose expected cost (the last new point's) would overrun the wall budget
        if state['new'] >= budget_points or (state['new'] and time.time() - t0 + state['last_s'] > budget_s):
            raise BatchExhausted()
        state['memo_hit'] = False
        t = time.time()
        res = evaluate(merged)
        state['last_s'] = time.time() - t
        state['new'] += 1
        return res

    def sink(rec):
        if state['memo_hit']:
            return
        row = _upsert(manager, DesignSpacePoint, {
            'name': '%s--p%d' % (run.name, rec['id']), 'run_ref': run.name, 'idx': rec['id'],
            'key_json': json.dumps(list(rec['key'])), 'point_json': json.dumps(rec['point']),
            'origin': rec['origin'], 'parent': -1 if rec['parent'] is None else int(rec['parent']),
            'note': rec.get('note', ''), 'ok': rec['ok'], 'first_failure': rec['firstFailure'] or '',
            'modes_json': json.dumps(rec['modes']), 'size_json': json.dumps(rec['size'] or {}),
            'extra_json': json.dumps(rec.get('extra') or {}), 'eval_s': state['last_s'], 'deciding': False})
        new_rows.append(row)
        run.evaluated = rec['id'] + 1
        run.viable += 1 if rec['ok'] else 0
        run.stored_points += 1
        run.updated_at = _now()
        _save(manager, run)                    # the counters move with every saved point (as _bump_run_counters)

    E = Explorer(axes, wrapped, hints=json.loads(defn.hints_json or '{}'), fixed=json.loads(defn.fixed_json or '{}'),
                 size_key=size_key_from(json.loads(defn.size_key_json or '{}')), seed=run.rng_seed, tol=defn.tol,
                 sink=sink)
    holder['E'] = E
    return E, state


def _replay(E, plan, run):
    """Run the plan ops in order; returns (expansions, limit-state map or None). Raises BatchExhausted."""
    grown, ls = [], None
    for i, op in enumerate(plan):
        o = op['op']
        run.phase = '%d:%s' % (i, o)
        if o == 'seed':
            E.seed(int(op['n']))
        elif o == 'explore':
            E.explore(int(op['n']))
        elif o == 'creep_all':
            E.creep_all()
        elif o == 'expand':
            g = E.expand(op['axis'], int(op.get('direction', 1)))
            grown.append(g)
        elif o == 'limit_states':
            ls = E.map_limit_states(modes=op.get('modes'), n_pairs=int(op.get('n_pairs', 8)),
                                    normals=op.get('normals', True))
        else:
            raise ValueError('unknown plan op %r' % o)
    return grown, ls


def deciding_ids(E):
    """Points a 'deciding' policy keeps: boundary-search points (any origin but seed / explore), points whose
    nearest neighbour (normalised coordinates) fails first in a different mode, and the largest viable point."""
    from simulations.design_space import _norm
    keep = {p['id'] for p in E.points if p['origin'] not in SEARCH_ORIGINS}
    xs = [(p, _norm(E.axes, p['point'])) for p in E.points]
    for p, x in xs:
        best, bd = None, math.inf
        for q, y in xs:
            if q is p:
                continue
            d = sum((a - b) ** 2 for a, b in zip(x, y))
            if d < bd:
                best, bd = q, d
        if best is not None and best['firstFailure'] != p['firstFailure']:
            keep.add(p['id'])
    ok = [p for p in E.points if p['ok']]
    if ok and E.size_key:
        keep.add(max(ok, key=E.size_key)['id'])
    return keep


def _delete(manager, row):
    if _is_live(manager) and hasattr(manager, 'deleteTreeNode'):
        manager.deleteTreeNode(className=type(row).__name__, nodePolariId=row.id)
    else:
        tbl = manager.objectTables.get(type(row).__name__) or {}
        for k in [k for k, v in tbl.items() if v is row]:
            del tbl[k]


def step_run(manager, run_name, max_points=BATCH_POINTS, budget_s=BATCH_SECONDS):
    """One bounded batch of a DesignSpaceRun. -> {ok, run, state, newPoints, evaluated, viable, phase, ...}"""
    from simulationLocks.gate import simulation_gate
    run = _find(manager, 'DesignSpaceRun', run_name)
    if run is None:
        return {'ok': False, 'error': 'no DesignSpaceRun %r' % run_name}
    if run.state in ('complete', 'canceled'):
        return {'ok': True, 'run': run.name, 'state': run.state, 'newPoints': 0, 'evaluated': run.evaluated}
    defn = _find(manager, 'DesignSpaceDefinition', run.definition_ref)
    if defn is None:
        return {'ok': False, 'error': 'definition %r missing' % run.definition_ref}
    with simulation_gate(manager, 'search', run.name) as slot:
        if not slot.get('ok'):
            return dict(slot, run=run.name)
        new_rows = []
        E, st = _explorer(manager, defn, run, int(max_points), float(budget_s), new_rows)
        # replay restores counters from the memo; recount from stored rows before the batch
        stored = _points(manager, run.name)
        run.evaluated = len(stored)
        run.viable = sum(1 for p in stored if p.ok)
        run.stored_points = len(stored)
        run.state = 'running'
        run.batches += 1
        plan = json.loads(defn.plan_json or '[]')
        try:
            grown, ls = _replay(E, plan, run)
        except BatchExhausted:
            run.last_batch_new = st['new']
            run.updated_at = _now()
            _refine_estimate(run, new_rows)
            _save(manager, run)
            _backstop(manager, 'design-space batch')
            return {'ok': True, 'run': run.name, 'state': 'running', 'newPoints': st['new'],
                    'evaluated': run.evaluated, 'viable': run.viable, 'phase': run.phase}
        except Exception as e:                 # an evaluator / plan error: the run is failed, points kept
            run.state, run.error, run.updated_at = 'failed', '%s: %s' % (type(e).__name__, e), _now()
            _save(manager, run)
            raise
        return _complete(manager, defn, run, E, grown, ls, st)


def _refine_estimate(run, new_rows):
    if not new_rows:
        return
    est = json.loads(run.storage_estimate_json or '{}')
    b = sum(len(r.modes_json) + len(r.point_json) + len(r.key_json) + len(r.size_json) + 200 for r in new_rows)
    est['bytesPerPointMeasured'] = int(b / len(new_rows))
    est['estimatedBytesInProgress'] = est['bytesPerPointMeasured'] * est.get('plannedEvaluations', 0)
    run.storage_estimate_json = json.dumps(est)


def _complete(manager, defn, run, E, grown, ls, st):
    from simulations.design_space_rows import write_limit_state_surfaces
    names = write_limit_state_surfaces(manager, run.name, E, ls or {}, defn.evaluator_ref,
                                       fixed=json.loads(defn.fixed_json or '{}'),
                                       provenance='mpe-18 run %s of %s' % (run.name, defn.name)) if ls else []
    rep = E.report([{'axis': g['axis'], 'direction': g['direction'], 'boundary': g['reached'],
                     'reason': g['limitedBy'], 'trades': g.get('trades')} for g in grown])
    rep['expansions'] = grown
    pol = json.loads(run.persist_policy_json or '{}')
    keep = deciding_ids(E)
    pruned = 0
    for p in _points(manager, run.name):
        p.deciding = p.idx in keep
        drop = pol.get('points') == 'none' or (pol.get('points') == 'deciding' and not p.deciding)
        if drop:
            _delete(manager, p)
            pruned += 1
        else:
            _save(manager, p)
    run.report_json = json.dumps(rep, default=str)
    run.surfaces_json = json.dumps(names)
    run.pruned_points = pruned
    run.stored_points = len(_points(manager, run.name))
    run.evaluated = len(E.points)
    run.viable = sum(1 for p in E.points if p['ok'])
    run.state, run.phase, run.finished_at, run.updated_at = 'complete', 'done', _now(), _now()
    run.last_batch_new = st['new']
    _save(manager, run)
    _backstop(manager, 'design-space complete')
    return {'ok': True, 'run': run.name, 'state': 'complete', 'newPoints': st['new'], 'evaluated': run.evaluated,
            'viable': run.viable, 'surfaces': names, 'storedPoints': run.stored_points, 'prunedPoints': pruned,
            'largestViable': rep.get('largestViable')}


def run_to_completion(manager, run_name, max_points=BATCH_POINTS, budget_s=BATCH_SECONDS, max_batches=10000):
    """Convenience: step until complete (one request; the cheap tier finishes in seconds)."""
    out = None
    for _ in range(max_batches):
        out = step_run(manager, run_name, max_points, budget_s)
        if not out.get('ok') or out.get('state') != 'running':
            return out
    return out
