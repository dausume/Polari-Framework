"""
@module experiment_optimization.custom.design_space

Generated design campaigns on the exo-1 campaign rows (task 2026-12-15): find BUILDABLE designs that meet a workload,
not rank ideal simulations. One campaign system: the same ExperimentCampaign / Parameter / Target / Measurement rows,
plus ExperimentCandidate rows for what the generator made, and an ADAPTER per domain (campaign.adapter =
'module.path:NAME') that knows the domain's gates and solvers. The binderless-press campaign (no adapter) is unchanged.

Three kinds of input, kept apart by ExperimentParameter.role:
  design     choices an optimiser may make (topology, dimensions, winding process, material recipe, cooling,
             intended control mode). Only these define a candidate and only these reach BayBE.
  condition  workload and as-built corners (load, speed / stroke, supply sag, duty, ambient, tolerance case tight /
             nominal / loose, friction). Every candidate is evaluated at every corner and ranked by its WORST corner.
             A tight / nominal / loose gap is a tolerance case of ONE build, never an optimiser choice.
  numeric    solver settings (mesh, padding, timestep): convergence axes, never choices.

Pipeline (deterministic first; no unconstrained Cartesian product reaches an optimiser):
  generate      the bounded product of the design levels (categorical / discrete values, continuous levels_json or
                low / mid / high), REFUSED over the cap (split it into blocks) - never silently truncated; plus the
                adapter's CONTROLS (the seeded designs, each a control in its own campaign)
  space_fill    optional: Latin-hypercube points inside a FEASIBLE continuous block (bounds of passing candidates,
                categorical choices held), each gated like any other candidate
  gate          adapter.gates(design, fixed) -> geometry, mount / clearance, verified topology, winding fit,
                sourcing (an unavailable material is not a local candidate), controller requirement - every gate with
                its reason; one failure = rejected before any solve, the reasons kept
  screen        adapter.screen at every condition corner (low fidelity); score = target at the worst corner
  promote       leaders by worst-corner score AND near-limit cases (smallest positive margin) go to adapter.refine
  finalists     the refined leaders; the controller / firmware comparison runs on these only

Statuses (CANDIDATE_STATUSES): rejected (gate), feasible (gated, not solved), screened, promoted, finalist,
failed-solve (a solver refusal, kept with its reason, never a zero score).

A design that fails is a COMPLETED run (Dustin 2026-12-17, arc join D-join-2). `status` says where a candidate got to in
the pipeline; `run_status` says whether the run answered, `design_verdict` what it says of the design, and `margins_json`
by how much. So failures can be mapped into the design space (characterization_points). Two optional adapter parts:
  a gate may carry 'margin'            signed, 0 on the limit: how far the gate was passed or missed
  adapter.solvable(design, derived, failed)  True = the physics still holds for this rejected design, so screen it too,
                                       for its numbers only: it stays 'rejected' and is never promoted or recommended
Everything here is SIMULATED or DERIVED: a candidate is not a measurement; built candidates are measured as
ExperimentMeasurement rows naming them (evidence 'measured').
"""
import hashlib
import importlib
import itertools
import json

from experiment_optimization.objects.experiment._shared import MAX_BLOCK, PARAMETER_ROLES, loads


# ---- run control (Dustin 2026-12-21: a 12 h solenoid run returned nothing until the end: "constrained to run smaller
# sets and return them when they get solved and constrain how long they should try and run while returning when they
# quit what checkpoints if any they had"). A RunControl is optional; without one evaluate behaves as before.
class RunStopped(Exception):
    """raised inside a design's solve when its time cap or a stop request (SIGTERM) arrives"""


class RunControl:
    """Bounds and checkpoints for one evaluate pass.

    checkpoint   {input_version: candidate} already solved (read from a .jsonl file); those designs are reused,
                 not re-solved, so a stopped run resumes where it stopped
    on_done      callback(candidate) after each newly solved design (the CLI appends it to the checkpoint file)
    deadline     time.time() after which no new design starts (the run returns what it has)
    design_s     wall cap per design in seconds (main thread only: SIGALRM); a design over it is recorded as
                 'timed-out' with the corners it finished, never silently dropped
    batch        at most this many NEW designs solved in this pass; the rest are reported as not run
    """

    def __init__(self, checkpoint=None, on_done=None, deadline=None, design_s=None, batch=None):
        self.checkpoint = dict(checkpoint or {})
        self.on_done = on_done
        self.deadline = deadline
        self.design_s = float(design_s) if design_s else None
        self.batch = int(batch) if batch else None
        self.solved_new = 0
        self.stop_reason = ''
        self.stop_requested = False
        self.not_run = []
        self.reused = 0
        self.busy = False            # a design is being solved (a stop request interrupts only then)

    def may_start(self):
        import time
        if self.stop_requested:
            self.stop_reason = self.stop_reason or 'stop requested (SIGTERM)'
        elif self.deadline is not None and time.time() >= self.deadline:
            self.stop_reason = 'run time limit reached'
        elif self.batch is not None and self.solved_new >= self.batch:
            self.stop_reason = 'batch of %d new designs done' % self.batch
        else:
            return True
        return False

    def arm(self):
        """start this design's time cap -> disarm callable"""
        import signal
        import threading
        self.busy = True

        def _idle():
            self.busy = False
        if not self.design_s or threading.current_thread() is not threading.main_thread():
            return _idle

        def _alarm(_sig, _frm):
            raise RunStopped('design time cap %.0f s reached' % self.design_s)
        old = signal.signal(signal.SIGALRM, _alarm)
        signal.setitimer(signal.ITIMER_REAL, self.design_s)

        def disarm():
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old)
            self.busy = False
        return disarm

    def report(self):
        return dict(stopped=bool(self.stop_reason), reason=self.stop_reason, solved_new=self.solved_new,
                    reused_from_checkpoint=self.reused, not_run=len(self.not_run))


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), default=str)


def input_version(*parts):
    """a short stable hash of everything a result depends on (design, fixed inputs, corner, numeric settings,
    adapter version): two results with the same version came from the same inputs"""
    return hashlib.sha256(canonical(list(parts)).encode()).hexdigest()[:16]


#: adapters registered in-process (tests, notebooks); rows name importable 'module.path:NAME' adapters
ADAPTERS = {}


def register_adapter(ref, adapter):
    ADAPTERS[ref] = adapter
    return ref


def load_adapter(ref):
    if ref in ADAPTERS:
        return ADAPTERS[ref]
    if not ref or ':' not in ref:
        raise ValueError('adapter ref must be "module.path:NAME", got %r' % ref)
    mod, name = ref.split(':', 1)
    return getattr(importlib.import_module(mod), name)


def _levels(p):
    k = _g(p, 'kind')
    if k == 'numerical-continuous':
        lv = loads(_g(p, 'levels_json'), [])
        if lv:
            return [float(v) for v in lv]
        lo, hi = float(_g(p, 'low')), float(_g(p, 'high'))
        return [lo, (lo + hi) / 2, hi]
    vals = loads(_g(p, 'values_json'), [])
    return [float(v) for v in vals] if k == 'numerical-discrete' else list(vals)


def split_roles(params):
    out = {r: [] for r in PARAMETER_ROLES}
    bad = []
    for p in sorted(params, key=lambda r: _g(r, 'order', 0)):
        role = _g(p, 'role', 'design') or 'design'
        if role not in PARAMETER_ROLES:
            bad.append('%s: role %r not in %s' % (_g(p, 'param'), role, PARAMETER_ROLES))
            continue
        out[role].append(p)
    return out, bad


def generate(design_params, cap=MAX_BLOCK):
    """the bounded deterministic product of the design levels, in parameter order. -> (designs, refusal)"""
    names = [_g(p, 'param') for p in design_params]
    levels = [_levels(p) for p in design_params]
    n = 1
    for lv in levels:
        n *= max(len(lv), 1)
    if n > cap:
        return [], ('the design product is %d candidates, over the cap %d: split it into blocks (fix a categorical '
                    'choice per block) rather than truncate it' % (n, cap))
    return [dict(zip(names, combo)) for combo in itertools.product(*levels)], ''


def corners(condition_params, full_max=9):
    """workload / as-built corners: the full product when it is small (<= full_max), else the nominal corner (every
    condition at its middle level) plus one-at-a-time extremes. -> (corners, how)"""
    if not condition_params:
        return [{}], 'no condition parameters: one corner'
    names = [_g(p, 'param') for p in condition_params]
    levels = [_levels(p) for p in condition_params]
    n = 1
    for lv in levels:
        n *= len(lv)
    if n <= full_max:
        return [dict(zip(names, c)) for c in itertools.product(*levels)], 'full product (%d corners)' % n
    nominal = {k: lv[len(lv) // 2] for k, lv in zip(names, levels)}
    out = [dict(nominal)]
    for k, lv in zip(names, levels):
        for v in (lv[0], lv[-1]):
            c = dict(nominal, **{k: v})
            if c not in out:
                out.append(c)
    return out, 'nominal + one-at-a-time extremes (%d corners; the full product would be %d)' % (len(out), n)


def key_of(design):
    return input_version(design)[:10]


def space_fill(design_params, feasible, n, seed=0):
    """Latin-hypercube points (scipy.stats.qmc, fixed seed) inside the FEASIBLE continuous block: for each set of
    categorical / discrete choices that has feasible candidates, the continuous bounds those candidates span. No point
    is placed where no feasible candidate shares its discrete choices. The points still go through the gates."""
    cont = [_g(p, 'param') for p in design_params if _g(p, 'kind') == 'numerical-continuous']
    disc = [_g(p, 'param') for p in design_params if _g(p, 'kind') != 'numerical-continuous']
    if not cont or not feasible or n <= 0:
        return []
    from scipy.stats import qmc
    blocks = {}
    for d in feasible:
        blocks.setdefault(canonical({k: d[k] for k in disc}), []).append(d)
    out = []
    for bi, (bk, ds) in enumerate(sorted(blocks.items())):
        lo = [min(float(d[k]) for d in ds) for k in cont]
        hi = [max(float(d[k]) for d in ds) for k in cont]
        live = [j for j in range(len(cont)) if hi[j] > lo[j]]
        if not live:
            continue
        pts = qmc.LatinHypercube(d=len(live), seed=seed + bi).random(n)
        for row in pts:
            d = dict(json.loads(bk))
            for j, k in enumerate(cont):
                d[k] = lo[j]
            for col, j in enumerate(live):
                d[cont[j]] = round(lo[j] + row[col] * (hi[j] - lo[j]), 6)
            d['_space_fill'] = True
            out.append(d)
    return out


def gate(adapter, design, fixed):
    """-> (gates, derived): every gate with its reason. A gate answering None (cannot tell) is a rejection for a
    qualified candidate: unknown is not a pass."""
    gates, derived = adapter.gates(dict(design), dict(fixed))
    return gates, derived


def _worst_margins(*dicts):
    out = {}
    for d in dicts:
        for k, v in (d or {}).items():
            v = _f(v)
            if v is not None and v == v:
                out[k] = v if k not in out else min(out[k], v)
    return out


def judge_run(c):
    """-> (run_status, design_verdict, margins) of an evaluated candidate. Refined numbers replace screened ones."""
    solved = [x for x in c['corners'] if x['result'].get('ok')]
    refined = [x for x in solved if x['fidelity'] == 'refined']
    use = refined if refined and not c.get('refine_error') else [x for x in solved if x['fidelity'] == 'screen']
    margins = _worst_margins({'gate:' + g['gate']: g.get('margin') for g in c['gates']},
                             *[x['result'].get('margins') for x in use])
    failed = any(g['ok'] is False for g in c['gates'])
    # 'ok' True with a negative margin would be the adapter contradicting itself: the number is believed
    if failed or any(v < 0 for v in margins.values()):
        return 'completed', 'fails', margins
    if any(g['ok'] is None for g in c['gates']) or c['status'] in ('failed-solve', 'timed-out'):
        return 'refused', 'unknown', margins
    return 'completed', ('meets' if any(not k.startswith('gate:') for k in margins) else 'unknown'), margins


def _screen_rejected(adapter, c, fixed, corner_list, numeric):
    """numbers for a design a gate rejected, when the adapter says they still mean something"""
    if any(g['ok'] is None for g in c['gates']) or not getattr(adapter, 'solvable', None):
        return
    if adapter.solvable(dict(c['design']), dict(c['derived']), [r['gate'] for r in c['rejection']]) is not True:
        return
    scores = []
    for cn in corner_list:
        r = adapter.screen(c['design'], c['derived'], fixed, cn, numeric)
        c['corners'].append(dict(corner=cn, fidelity='screen', result=r))
        if not r.get('ok'):
            return
        scores.append(r['score'])
    c['characterized_score'] = min(scores) if scores else None


def evaluate(adapter, designs, fixed, corner_list, numeric=None, promote_top=2, near_limit=0.15, refine=True,
             controls=(), control=None):
    """gate -> screen at every corner -> promote leaders + near-limit -> refine. -> list of candidate dicts.
    control: an optional RunControl (checkpoint reuse, per-design time cap, run deadline, batch size)."""
    numeric = dict(numeric or {})
    out = []
    for i, d in enumerate(list(controls) + list(designs)):
        is_control = i < len(controls)
        design = {k: v for k, v in d.items() if not k.startswith('_')}
        if control is not None:
            iv = input_version(design, fixed, numeric, adapter.VERSION)
            prev = control.checkpoint.get(iv)
            if prev is not None:
                prev = dict(prev, space_fill=bool(d.get('_space_fill')))
                if prev.get('status') == 'promoted':          # promotion is re-decided over this pass
                    prev['status'] = 'screened'
                out.append(prev)
                control.reused += 1
                continue
            if control.stop_reason or not control.may_start():
                control.not_run.append(design)
                continue
            disarm = control.arm()
            try:
                c = _evaluate_one(adapter, design, d, is_control, fixed, corner_list, numeric)
            except RunStopped as e:
                c = _partial if _partial.get('design') is design else dict(
                    key=('control-' if is_control else '') + key_of(design), design=design, control=is_control,
                    space_fill=bool(d.get('_space_fill')), gates=[], derived={}, fidelity='gate', corners=[],
                    score=None, limits=[], min_margin=None, input_version=iv)
                c.update(status='timed-out', rejection=[dict(gate='time', why='%s after %d of %d corners'
                                                                       % (e, len(c['corners']), len(corner_list)))])
                if control.stop_requested:              # SIGTERM: this design is not finished, not a result
                    control.stop_reason = 'stop requested (SIGTERM)'
                    control.not_run.append(design)
                    continue
            finally:
                disarm()
            out.append(c)
            control.solved_new += 1
            if control.on_done:
                control.on_done(c)
            continue
        out.append(_evaluate_one(adapter, design, d, is_control, fixed, corner_list, numeric))
    return _promote_refine(adapter, out, fixed, corner_list, numeric, promote_top, near_limit, refine, control)


_partial = {}


def _evaluate_one(adapter, design, d, is_control, fixed, corner_list, numeric):
    """gate and screen one design at every corner. The candidate under construction is kept in _partial so a time
    cap that interrupts it still reports the corners already solved."""
    global _partial
    gs, derived = gate(adapter, design, fixed)
    failed = [dict(gate=g['gate'], why=g['why']) for g in gs if g['ok'] is not True]
    c = dict(key=('control-' if is_control else '') + key_of(design), design=design, control=is_control,
             space_fill=bool(d.get('_space_fill')), gates=gs, derived=derived,
             rejection=failed, status='rejected' if failed else 'feasible', fidelity='gate', corners=[],
             score=None, limits=[], min_margin=None,
             input_version=input_version(design, fixed, numeric, adapter.VERSION))
    _partial = c
    if not failed:
        worst, margins, limits, refused = None, [], [], None
        for cn in corner_list:
            r = adapter.screen(design, derived, fixed, cn, numeric)
            c['corners'].append(dict(corner=cn, fidelity='screen', result=r))
            if not r.get('ok'):
                refused = r.get('error', 'solve refused')
                break
            worst = r['score'] if worst is None else min(worst, r['score'])
            margins += list((r.get('margins') or {}).values())
            limits += [x for x in r.get('limits') or () if x not in limits]
        if refused:
            c.update(status='failed-solve', rejection=[dict(gate='solve', why=refused)])
        else:
            c.update(status='screened', fidelity='screen', score=worst, limits=limits,
                     min_margin=min(margins) if margins else None)
    else:
        _screen_rejected(adapter, c, fixed, corner_list, numeric)
    return c


def _promote_refine(adapter, out, fixed, corner_list, numeric, promote_top, near_limit, refine, control=None):
    screened = [c for c in out if c['status'] == 'screened']
    leaders = sorted([c for c in screened if c['score'] > 0], key=lambda c: -c['score'])[:promote_top]
    near = [c for c in screened if c['min_margin'] is not None and 0 <= c['min_margin'] <= near_limit]
    promote = []
    for c in leaders + near:
        if c not in promote:
            promote.append(c)
    for c in promote:
        c['status'] = 'promoted'
        c['promoted_because'] = (['leader'] if c in leaders else []) + (['near-limit'] if c in near else [])
        if not refine or not hasattr(adapter, 'refine'):
            c['refine_note'] = 'promoted: this adapter has no higher-fidelity stage yet (screening only)'
            continue
        if control is not None and not control.may_start():
            c['refine_note'] = 'promoted: refine not run (%s)' % control.stop_reason
            continue
        worst, margins = None, []
        disarm = control.arm() if control is not None else (lambda: None)
        try:
            for cn in corner_list:
                r = adapter.refine(c['design'], c['derived'], fixed, cn, numeric)
                c['corners'].append(dict(corner=cn, fidelity='refined', result=r))
                if not r.get('ok'):
                    c['refine_error'] = r.get('error')
                    worst = None
                    break
                worst = r['score'] if worst is None else min(worst, r['score'])
                margins += list((r.get('margins') or {}).values())
        except RunStopped as e:
            c['refine_error'] = 'refine stopped: %s' % e
            worst = None
        finally:
            disarm()
        if worst is not None:
            c.update(fidelity='refined', refined_score=worst, refined_min_margin=min(margins) if margins else None)
    fin = sorted([c for c in promote if c.get('refined_score') is not None and 'leader' in c['promoted_because']],
                 key=lambda c: -c['refined_score'])[:promote_top]
    for c in fin:
        c['status'] = 'finalist'
        c['fidelity'] = 'finalist'
    for c in out:
        c['run_status'], c['design_verdict'], c['margins'] = judge_run(c)
    return out


def summary(cands):
    by = {}
    for c in cands:
        by[c['status']] = by.get(c['status'], 0) + 1
    reasons = {}
    for c in cands:
        for r in c['rejection']:
            reasons[r['gate']] = reasons.get(r['gate'], 0) + 1
    return dict(counts=by, rejection_gates=reasons,
                finalists=[c['key'] for c in cands if c['status'] == 'finalist'],
                limits={c['key']: c['limits'] for c in cands if c['limits']})


def _upsert(manager, rec):
    from experiment_optimization.objects.experiment.ExperimentCandidate import ExperimentCandidate
    row = next((r for r in _rows(manager, 'ExperimentCandidate') if _g(r, 'name') == rec['name']), None)
    if row is None:
        ExperimentCandidate(manager=manager, **rec)          # the manager registers it (as MotorVariantRun rows)
        return
    for k, v in rec.items():
        if k != 'name':
            setattr(row, k, v)


def candidate_rows(campaign, adapter, cands, fixed):
    rows = []
    for i, c in enumerate(cands):
        rows.append(dict(
            name='exp-cand:%s:%s' % (campaign.split(':', 1)[-1], c['key']), campaign_ref=campaign,
            adapter='%s@%s' % (adapter.NAME, adapter.VERSION), key=c['key'], design_json=canonical(c['design']),
            fixed_json=canonical(fixed), status=c['status'], gates_json=canonical(c['gates']),
            rejection_json=canonical(c['rejection']), derived_json=canonical(c['derived']),
            corners_json=canonical(c['corners']),
            results_json=canonical(dict(score=c['score'], min_margin=c['min_margin'],
                                        refined_score=c.get('refined_score'),
                                        refined_min_margin=c.get('refined_min_margin'),
                                        promoted_because=c.get('promoted_because'), control=c['control'],
                                        refine_note=c.get('refine_note'),
                                        space_fill=c['space_fill'], refine_error=c.get('refine_error'),
                                        characterized_score=c.get('characterized_score'))),
            run_status=c['run_status'], design_verdict=c['design_verdict'], margins_json=canonical(c['margins']),
            fidelity=c['fidelity'], score=float(c.get('refined_score') or c['score'] or 0.0),
            limits_json=canonical(c['limits']), input_version=c['input_version'], adapter_version=adapter.VERSION,
            evidence='simulated', order=i, provenance_id='task-2026-12-15-mdc',
            notes=('control (seeded design) ' if c['control'] else '') + 'simulated / derived, not measured'))
    return rows


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def run_campaign(manager, campaign, write=True, space_fill_n=0, seed=0, promote_top=2, refine=True, limit=None,
                 control=None):
    """the whole pipeline for one campaign's rows. -> summary + candidates (and rows written when write).
    control: an optional RunControl; the result then carries run_control (stopped?, why, solved, reused, not run)."""
    C = next((r for r in _rows(manager, 'ExperimentCampaign') if _g(r, 'name') == campaign), None)
    if C is None:
        return dict(ok=False, error='no ExperimentCampaign %r' % campaign)
    if not _g(C, 'adapter'):
        return dict(ok=False, error='campaign %r has no adapter: it is a measurements-only campaign' % campaign)
    adapter = load_adapter(_g(C, 'adapter'))
    params = [r for r in _rows(manager, 'ExperimentParameter') if _g(r, 'campaign_ref') == campaign]
    roles, bad = split_roles(params)
    if bad:
        return dict(ok=False, error='; '.join(bad))
    fixed = loads(_g(C, 'fixed_json'), {})
    # an adapter may expand its fixed values from live rows (sol-2: the task row), so they are versioned with results
    if hasattr(adapter, 'resolve_fixed'):
        try:
            fixed = adapter.resolve_fixed(manager, fixed)
        except ValueError as e:
            return dict(ok=False, error=str(e))
    cap = int(_g(C, 'max_candidates', 0) or 0) or MAX_BLOCK
    designs, why = generate(roles['design'], cap)
    if why:
        return dict(ok=False, error=why)
    if limit:
        designs = designs[:int(limit)]
    numeric = {_g(p, 'param'): _levels(p)[0] for p in roles['numeric']}
    cl, how = corners(roles['condition'])
    controls = list(getattr(adapter, 'CONTROLS', ()) or ())
    cands = evaluate(adapter, designs, fixed, cl, numeric, promote_top=promote_top, refine=refine, controls=controls,
                     control=control)
    if space_fill_n:
        feas = [c['design'] for c in cands if c['status'] not in ('rejected', 'failed-solve', 'timed-out')
                and not c['control']]
        extra = space_fill(roles['design'], feas, int(space_fill_n), seed)
        if extra:
            more = evaluate(adapter, extra, fixed, cl, numeric, promote_top=0, refine=False, control=control)
            for c in more:
                c['space_fill'] = True
            cands += more
    rows = candidate_rows(campaign, adapter, cands, fixed)
    if write:
        for r in rows:
            _upsert(manager, r)
    return dict(ok=True, campaign=campaign, adapter='%s@%s' % (adapter.NAME, adapter.VERSION), fixed=fixed,
                corners=cl, corner_rule=how, numeric=numeric, summary=summary(cands), candidates=cands,
                rows_written=len(rows) if write else 0, evidence='simulated / derived - nothing here is measured',
                run_control=control.report() if control is not None else None,
                not_run=list(control.not_run) if control is not None else [])


def feasible_designs(manager, campaign):
    """the design dicts of a campaign's candidates that passed every gate (the only space BayBE may search when the
    campaign has an adapter)"""
    out = []
    for r in _rows(manager, 'ExperimentCandidate'):
        if _g(r, 'campaign_ref') == campaign and _g(r, 'status') not in ('rejected', 'failed-solve'):
            out.append(loads(_g(r, 'design_json'), {}))
    return out


def characterization_points(manager=None, campaign='', **_):
    """analysis exo-characterization: every COMPLETED run of a campaign, designs that fail included, as points to fit an
    equation to. A run that could not answer is counted, never given as a point; a missing score is None, never 0."""
    if not any(_g(r, 'name') == campaign for r in _rows(manager, 'ExperimentCampaign')):
        return dict(ok=False, error='no ExperimentCampaign %r' % campaign)
    points, refused, old = [], [], []
    for r in _rows(manager, 'ExperimentCandidate'):
        if _g(r, 'campaign_ref') != campaign:
            continue
        rs = _g(r, 'run_status')
        if rs != 'completed':
            (refused if rs else old).append(_g(r, 'key'))
            continue
        res = loads(_g(r, 'results_json'), {})
        score = next((res[k] for k in ('refined_score', 'score', 'characterized_score') if res.get(k) is not None), None)
        points.append(dict(key=_g(r, 'key'), design=loads(_g(r, 'design_json'), {}), verdict=_g(r, 'design_verdict'),
                           margins=loads(_g(r, 'margins_json'), {}), score=score, status=_g(r, 'status'),
                           failed_gates=[x['gate'] for x in loads(_g(r, 'rejection_json'), [])],
                           refined=res.get('refined_score') is not None, input_version=_g(r, 'input_version')))
    names = sorted({m for p in points for m in p['margins']})
    return dict(ok=True, campaign=campaign, points=points,
                counts={v: sum(p['verdict'] == v for p in points) for v in ('meets', 'fails', 'unknown')},
                margin_coverage={m: sum(m in p['margins'] for p in points) for m in names},
                no_numbers=[p['key'] for p in points if not p['margins'] and p['score'] is None],
                refused=refused, written_before_run_status=old,
                evidence='simulated / derived - nothing here is measured',
                note='margins are signed, 0 = on the limit. no_numbers: failed a gate that gives no margin, so only the '
                     'side of the boundary is known. Screened and refined points differ in fidelity: do not mix them '
                     'in one fit without saying so')


def design_campaign(manager=None, campaign='', write='yes', space_fill_n='', seed='', promote_top='', limit='', **_):
    """analysis exo-design-campaign"""
    return run_campaign(manager, campaign, write=str(write or 'yes').lower() in ('yes', 'true', '1'),
                        space_fill_n=int(_f(space_fill_n) or 0), seed=int(_f(seed) or 0),
                        promote_top=int(_f(promote_top) or 2), limit=int(_f(limit)) if _f(limit) else None)
