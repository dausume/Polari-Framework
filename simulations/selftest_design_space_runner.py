"""Selftest: mpe-18 design-space runs as rows (simulations.design_space_runner), on an analytic problem.

  PYTHONPATH=.:modules python3 -m simulations.selftest_design_space_runner

The manager is LIVE-LIKE: row classes self-register in objectTables under their own id (as treeObject does), so the
by-name upsert and the delete path are exercised the way a running Polari uses them.
"""
import copy
import json

PASSED = FAILED = 0
CALLS = {'n': 0}


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def analytic(pt, scale=1.0):
    """heat = 0.8 - x - 0.3 y (fails first), force = y - 0.2; size = x * y. A 'pot' switch adds 0.15 to heat."""
    CALLS['n'] += 1
    heat = scale * (0.8 - pt['x'] - 0.3 * pt['y'] + (0.15 if pt.get('pot') == 'yes' else 0.0))
    force = pt['y'] - 0.2
    modes = {'heat': {'margin': heat, 'ok': heat > 0, 'detail': 'h', 'unit': 'K'},
             'force': {'margin': force, 'ok': force > 0, 'detail': 'f', 'unit': 'N'}}
    return {'ok': heat > 0 and force > 0, 'modes': modes, 'size': {'area': pt['x'] * pt['y']}}


class LiveMgr:
    """Rows register themselves by id; deleteTreeNode removes by id (the live manager's surface we use)."""

    def __init__(self):
        self.objectTables = {}
        self.saved = 0
        self.db = self

    def getObjectTyping(self, *a):
        return None

    def saveInstanceInDB(self, row):
        self.saved += 1

    def deleteTreeNode(self, className, nodePolariId):
        del self.objectTables[className][nodePolariId]


def _patch_classes(m):
    """treeObject classes need a real manager; give the stub the same self-registration by id."""
    import itertools
    from simulations import design_space_definition as d, design_space_run as r, design_space_point as p
    from simulations import limit_state_surface as ls
    ctr = itertools.count()
    made = {}
    for mod, cn in ((d, 'DesignSpaceDefinition'), (r, 'DesignSpaceRun'), (p, 'DesignSpacePoint'),
                    (ls, 'LimitStateSurface')):
        base = getattr(mod, cn)
        import inspect
        defaults = {k: v.default for k, v in inspect.signature(base.__init__).parameters.items()
                    if k not in ('self', 'manager') and v.default is not inspect.Parameter.empty}

        def init(self, manager=None, _cn=cn, _d=defaults, **kw):
            self.id = 'id%d' % next(ctr)
            self.__dict__.update(_d)
            self.__dict__.update(kw)
            manager.objectTables.setdefault(_cn, {})[self.id] = self
        made[cn] = type(cn, (), {'__init__': init})
        setattr(mod, cn, made[cn])
    return made


def define(m, policy):
    from simulations.design_space_rows import _upsert
    from simulations.design_space_definition import DesignSpaceDefinition
    _upsert(m, DesignSpaceDefinition, {
        'name': 'analytic', 'family': 'test', 'evaluator_ref': 'simulations.selftest_design_space_runner:analytic',
        'evaluator_kwargs_json': json.dumps({'scale': 1.0, 'ignored': 1}),
        'axes_json': json.dumps([{'name': 'x', 'kind': 'continuous', 'range': [0.0, 1.0]},
                                 {'name': 'y', 'kind': 'continuous', 'range': [0.0, 1.0]},
                                 {'name': 'pot', 'kind': 'discrete', 'values': ['no', 'yes']}]),
        'fixed_json': '{}', 'hints_json': json.dumps({'heat': {'x': -1}}),
        'plan_json': json.dumps([{'op': 'seed', 'n': 30}, {'op': 'explore', 'n': 10},
                                 {'op': 'expand', 'axis': 'x', 'direction': 1},
                                 {'op': 'limit_states', 'n_pairs': 4}]),
        'size_key_json': json.dumps({'product': [['area', 1]]}), 'tol': 0.01,
        'persist_policy_json': json.dumps(policy)})


def main():
    m = LiveMgr()
    _patch_classes(m)
    from simulations import design_space_runner as R
    from simulations.design_space_rows import p_fail
    import importlib
    C = importlib.import_module('simulations.selftest_design_space_runner').CALLS   # the evaluator's own counter

    # A: one big batch (reference)
    define(m, {'points': 'all'})
    a = R.start_run(m, 'analytic', 'ref', rng_seed=3)
    C['n'] = 0
    ra = R.step_run(m, 'ref', max_points=10 ** 6, budget_s=10 ** 6)
    calls_ref = C['n']
    check('reference run completes in one batch, every evaluation saved as a row (%d points)' % ra['evaluated'],
          ra['state'] == 'complete' and a['ok'] and ra['storedPoints'] == ra['evaluated'] == calls_ref, (a, ra))

    # B: tiny batches of 7, with a SIMULATED RESTART (fresh process: only the stored rows survive) every 3 batches
    mb = LiveMgr()
    mb.objectTables = {'DesignSpaceDefinition': m.objectTables['DesignSpaceDefinition']}
    R.start_run(mb, 'analytic', 'small', rng_seed=3)
    C['n'] = 0
    out, batches = None, 0
    while True:
        out = R.step_run(mb, 'small', max_points=7, budget_s=10 ** 6)
        batches += 1
        if out['state'] != 'running':
            break
        if batches % 3 == 0:                   # "kill": the in-memory Explorer is gone; only rows remain
            mb.objectTables = copy.deepcopy(mb.objectTables)
    run_b = R._find(mb, 'DesignSpaceRun', 'small')
    check('batched + restarted run completes (%d batches of <= 7 new points)' % batches,
          out['state'] == 'complete' and batches >= ra['evaluated'] // 7)
    check('NO point evaluated twice across batches and restarts (evaluator calls %d = points %d)'
          % (C['n'], out['evaluated']), C['n'] == out['evaluated'] == ra['evaluated'])
    pa = {p.idx: json.loads(p.point_json) for p in R._points(m, 'ref')}
    pb = {p.idx: json.loads(p.point_json) for p in R._points(mb, 'small')}
    check('deterministic replay: the batched run evaluated the SAME points in the same order', pa == pb)
    sa = {r.failure_mode: json.loads(r.boundary_points_json) for r in m.objectTables['LimitStateSurface'].values()}
    sb = {r.failure_mode: json.loads(r.boundary_points_json) for r in mb.objectTables['LimitStateSurface'].values()}
    check('same LimitStateSurface boundary points as the one-batch run', sa == sb and sa.get('heat'))
    hb = next(r for r in mb.objectTables['LimitStateSurface'].values() if r.failure_mode == 'heat')
    check('surfaces belong to the run (design_space_ref) and p_fail works from the row alone',
          hb.design_space_ref == 'small' and p_fail(hb, {'x': 0.1, 'y': 0.3, 'pot': 'no'}) < 0.05 and
          p_fail(hb, {'x': 0.95, 'y': 0.9, 'pot': 'no'}) > 0.95)
    check('counters: evaluated / viable / batches on the run row match the points',
          run_b.evaluated == out['evaluated'] and run_b.viable == out['viable'] and run_b.batches == batches)
    f = R.resolve_evaluator('simulations.selftest_design_space_runner:analytic', {'scale': 2.0, 'ignored': 1})
    h = f({'x': 0.1, 'y': 0.5, 'pot': 'no'})['modes']['heat']['margin']
    check('evaluator kwargs filtered to its signature: scale applied (%.3f = 2 x 0.55), unknown key dropped' % h,
          abs(h - 1.1) < 1e-12)

    # C: policy 'deciding' prunes at completion only; keeps every boundary-search point + the largest viable
    mc = LiveMgr()
    mc.objectTables = {'DesignSpaceDefinition': {}}
    define(mc, {'points': 'deciding'})
    R.start_run(mc, 'analytic', 'dec', rng_seed=3)
    first = R.step_run(mc, 'dec', max_points=10, budget_s=10 ** 6)
    check('in progress, a deciding run keeps every point (they are its replay memo)',
          first['state'] == 'running' and len(R._points(mc, 'dec')) == first['evaluated'] == 10)
    rc = R.run_to_completion(mc, 'dec', max_points=10 ** 6, budget_s=10 ** 6)
    kept = R._points(mc, 'dec')
    origins = {p.origin for p in kept}
    check('deciding policy: pruned %d of %d at completion; every kept point is marked deciding'
          % (rc['prunedPoints'], rc['evaluated']),
          0 < rc['prunedPoints'] < rc['evaluated'] and len(kept) == rc['storedPoints'] and all(p.deciding for p in kept))
    all_search = [p for p in R._points(m, 'ref') if p.origin not in R.SEARCH_ORIGINS]
    check('every boundary-search point is kept (origins kept: %s)' % sorted(origins),
          len([p for p in kept if p.origin not in R.SEARCH_ORIGINS]) == len(all_search))
    lv = json.loads(R._find(mc, 'DesignSpaceRun', 'dec').report_json)['largestViable']
    check('the largest viable point survives pruning', lv is not None and any(p.idx == lv['id'] for p in kept))
    check('surfaces are written regardless of the point policy',
          any(r.design_space_ref == 'dec' for r in mc.objectTables['LimitStateSurface'].values()))

    # D: policy none keeps no points; a complete run refuses restart; an unknown definition is refused
    define(mc, {'points': 'none'})
    R.start_run(mc, 'analytic', 'none', rng_seed=3)
    rn = R.run_to_completion(mc, 'none', max_points=10 ** 6, budget_s=10 ** 6)
    check("policy 'none': no point rows after completion, counts + surfaces kept",
          rn['storedPoints'] == 0 and rn['evaluated'] == ra['evaluated'] and rn['surfaces'])
    check('a complete run refuses to restart; an unknown definition is refused',
          not R.start_run(mc, 'analytic', 'none')['ok'] and not R.start_run(mc, 'nope')['ok'])
    est = json.loads(R._find(mc, 'DesignSpaceRun', 'dec').storage_estimate_json)
    check('storage estimate present, refined from real rows (%s B/point measured)' % est.get('bytesPerPointMeasured'),
          est.get('plannedEvaluations', 0) > 0 and est.get('bytesPerPointMeasured', 0) > 0)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
