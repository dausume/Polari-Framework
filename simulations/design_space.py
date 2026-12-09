"""
@module simulations.design_space

Generic design-space exploration (mpe-17; Dustin 2026-12-06: "process of elimination of what is unlikely ... explore
places we think are likely ... creep parameters to expand where we know the space of reasonable success is while also
defining spaces of known failures ... derive where failure is likely and for what reason and where success is likely").
Not solenoid-specific: any evaluator that returns per-failure-mode margins plugs in (the solenoid one is
materialsScience.solenoid_viability.evaluate).

Vocabulary
  axis       {name, kind 'continuous' | 'discrete', range [lo, hi] | values [...], unit, log?}
  evaluator  fn(point) -> {'ok', 'modes': {mode: {'margin', 'ok', 'detail', 'unit'}}, 'size'?: {...}, ...}
             margin > 0 passes; a mode the evaluator did not reach (an earlier tier failed) is simply absent
  hint       a DECLARED monotone direction: {mode: {axis: +1 | -1}}: +1 = raising the axis only lowers that mode's
             margin (worse), -1 = lowering it does. Hints are assumptions until the data agree: every pair of
             evaluated points is checked against them; a contradicted hint is DROPPED and reported, never kept.

Steps (each writes points with an origin, so every conclusion traces back to evaluations)
  seed       Latin hypercube over the whole space                                     origin 'seed'
  eliminate  a point failing mode m implies failure of m over the orthant that is worse along every hinted axis
             (the other axes fixed at the point's values): regions basis 'monotone-implied'. A candidate inside an
             eliminated region is not evaluated (it is predicted to fail, with the reason).
  predict    per mode, the margin at a candidate from its k nearest evaluated points (normalised axes, inverse
             distance); P(success) = fraction of neighbours that pass every mode, weighted; uncertainty = the
             spread of the neighbours' margins and the distance to them
  explore    evaluate candidates with the most uncertain prediction near margin 0 that are not eliminated
                                                                                      origin 'explore'
  creep      from successes, step one axis at a time outward (the growth direction first); on the first failure
             bisect between the last pass and the failure to `tol` of the axis range: a BOUNDARY point with the
             failing mode as its reason                                              origin 'creep' / 'bisect'
  report     success boxes, failure points per reason, boundaries per axis with their reason, the measured
             sensitivity of each mode's margin to each axis (what to change to expand success), the largest
             viable point by a size key

Limit-state surfaces (Dustin 2026-12-06 "breaking boundaries"; reliability-engineering term: the limit-state
surface g(x) = 0 of each failure mode, g = that mode's margin; the success region = every g > 0, the design
envelope): map_limit_states locates points ON each mode's surface (regula falsi between a pass and a fail of that
mode), their normals (direction cosines: which axes push the design across, FORM importance), masked stretches
(another mode fails first there), and a per-mode quadratic margin surrogate with its residual -> P(fail) anywhere,
with likely-fail / uncertain / likely-safe fractions of the space.

Elimination needs a hint on EVERY axis for the failing mode: with an unhinted continuous axis the implied region
is a measure-zero slice (the unhinted values must match exactly), so nothing is skipped (honest, not clever).

Persistence: each mode's surface -> a LimitStateSurface row (simulations.limit_state_surface, written by
simulations.design_space_rows). Evaluated points go to `sink(record)` (JSON-safe); no point row class yet.
Related, different job: simulations.multi_scale_search finds ONE candidate passing a gate; this maps boundaries.
"""
import math
import random

TOL_DEFAULT = 0.02             # boundary located to 2 % of an axis range


# ---------------------------------------------------------------------------------------------------- axes
def _norm(axes, pt):
    out = []
    for a in axes:
        v = pt[a['name']]
        if a['kind'] == 'discrete':
            vals = a['values']
            out.append(vals.index(v) / max(1, len(vals) - 1))
        else:
            lo, hi = a['range']
            if a.get('log'):
                out.append((math.log(v) - math.log(lo)) / (math.log(hi) - math.log(lo)))
            else:
                out.append((v - lo) / (hi - lo))
    return out


def _from_unit(a, u):
    if a['kind'] == 'discrete':
        vals = a['values']
        return vals[min(len(vals) - 1, max(0, int(round(u * (len(vals) - 1)))))]
    lo, hi = a['range']
    u = min(1.0, max(0.0, u))
    return math.exp(math.log(lo) + u * (math.log(hi) - math.log(lo))) if a.get('log') else lo + u * (hi - lo)


def latin_hypercube(axes, n, rng):
    cols = {}
    for a in axes:
        u = [(i + rng.random()) / n for i in range(n)]
        rng.shuffle(u)
        cols[a['name']] = [_from_unit(a, x) for x in u]
    return [{a['name']: cols[a['name']][i] for a in axes} for i in range(n)]


SURROGATE_RECIPE = ('[1] + continuous coordinates x_i (basis: linear = normalised axis, log = normalised log of a '
                    'positive axis) + products x_i x_j (i <= j, axis order) + one-hot of each discrete axis value '
                    'except its first')


def _coords(axes, pt, basis):
    """Continuous coordinates for the surrogate: 'linear' = the normalised axis; 'log' = the normalised LOG of the
    axis (positive ranges only; power-law margins such as P = V^2 duty / R become additive there)."""
    out = []
    for a in axes:
        if a['kind'] != 'continuous':
            continue
        lo, hi = a['range']
        v = pt[a['name']]
        if basis == 'log' and lo > 0:
            out.append((math.log(v) - math.log(lo)) / (math.log(hi) - math.log(lo)))
        else:
            out.append((v - lo) / (hi - lo))
    return out


def surrogate_features(axes, pt, basis='linear'):
    x = _coords(axes, pt, basis)
    f = [1.0] + list(x)
    f += [x[i] * x[j] for i in range(len(x)) for j in range(i, len(x))]
    f += [1.0 if pt[a['name']] == v else 0.0 for a in axes if a['kind'] == 'discrete' for v in a['values'][1:]]
    return f


# ---------------------------------------------------------------------------------------------------- the study
class Explorer:
    def __init__(self, axes, evaluator, hints=None, fixed=None, size_key=None, seed=0, tol=TOL_DEFAULT,
                 sink=None):
        self.axes = list(axes)
        self.ax = {a['name']: a for a in self.axes}
        self.evaluator = evaluator
        self.hints = {m: dict(h) for m, h in (hints or {}).items()}
        self.dropped_hints = []
        self.fixed = dict(fixed or {})
        self.size_key = size_key
        self.rng = random.Random(seed)
        self.tol = tol
        self.points = []
        self.sink = sink                     # callable(point_record) for persistence

    # ------------------------------------------------------------------ evaluation
    def _key(self, pt):
        return tuple(round(pt[a['name']], 12) if a['kind'] == 'continuous' else pt[a['name']] for a in self.axes)

    def evaluate(self, pt, origin, parent=None, note=''):
        k = self._key(pt)
        for p in self.points:
            if p['key'] == k:
                return p
        res = self.evaluator(dict(self.fixed, **pt))
        modes = res.get('modes') or {}
        first = next((m for m, v in modes.items() if not v.get('ok')), None)
        rec = {'id': len(self.points), 'key': k, 'point': dict(pt), 'origin': origin, 'parent': parent,
               'note': note, 'ok': bool(res.get('ok')), 'firstFailure': first,
               'modes': {m: {'margin': v.get('margin'), 'ok': bool(v.get('ok')), 'detail': v.get('detail', ''),
                             'unit': v.get('unit', '')} for m, v in modes.items()},
               'size': res.get('size'), 'extra': {k2: res[k2] for k2 in ('fieldTier',) if k2 in res}}
        self.points.append(rec)
        if self.sink:
            self.sink(rec)
        return rec

    # ------------------------------------------------------------------ hints: declared, then checked
    def check_hints(self):
        """Every pair of points that differ in ONE hinted axis only (others equal) tests the hint for each mode
        both evaluated; a contradiction (margin improves in the declared worse direction by more than 1e-9 of
        the margin scale) drops that (mode, axis) hint."""
        for m, h in list(self.hints.items()):
            for axis, sgn in list(h.items()):
                bad = 0
                for i, p in enumerate(self.points):
                    for q in self.points[i + 1:]:
                        if m not in p['modes'] or m not in q['modes']:
                            continue
                        mp, mq = p['modes'][m]['margin'], q['modes'][m]['margin']
                        if mp is None or mq is None:
                            continue
                        diff = [a['name'] for a in self.axes if p['point'][a['name']] != q['point'][a['name']]]
                        if diff != [axis]:
                            continue
                        lo, hi = (p, q) if p['point'][axis] < q['point'][axis] else (q, p)
                        dm = hi['modes'][m]['margin'] - lo['modes'][m]['margin']
                        scale = max(abs(mp), abs(mq), 1e-12)
                        if sgn * dm > 1e-9 * scale:          # declared worse direction made it better
                            bad += 1
                if bad:
                    del self.hints[m][axis]
                    self.dropped_hints.append({'mode': m, 'axis': axis, 'declared': sgn, 'contradictions': bad})

    # ------------------------------------------------------------------ elimination
    def eliminated_by(self, pt):
        """(mode, point id) of a failure that implies this candidate fails, else None."""
        for p in self.points:
            m = p['firstFailure']
            if m is None or m not in self.hints or not self.hints[m]:
                continue
            h = self.hints[m]
            ok = True
            for a in self.axes:
                n = a['name']
                v, w = pt[n], p['point'][n]
                if n in h:
                    if (v - w) * h[n] < -1e-12 if a['kind'] == 'continuous' else \
                            (a['values'].index(v) - a['values'].index(w)) * h[n] < 0:
                        ok = False
                        break
                elif v != w:
                    ok = False
                    break
            if ok:
                return m, p['id']
        return None

    # ------------------------------------------------------------------ prediction
    def predict(self, pt, k=6):
        """Inverse-distance prediction from the k nearest evaluated points: {pSuccess, modes {m: margin},
        spread, distance}."""
        if not self.points:
            return {'pSuccess': None, 'modes': {}, 'distance': None}
        x = _norm(self.axes, pt)
        near = sorted(((math.dist(x, _norm(self.axes, p['point'])), p) for p in self.points),
                      key=lambda t: t[0])[:k]
        w = [1.0 / max(d, 1e-9) for d, _ in near]
        ws = sum(w)
        ps = sum(wi * (1.0 if p['ok'] else 0.0) for wi, (_, p) in zip(w, near)) / ws
        modes = {}
        for m in {m for _, p in near for m in p['modes']}:
            vals = [(wi, p['modes'][m]['margin']) for wi, (_, p) in zip(w, near)
                    if m in p['modes'] and p['modes'][m]['margin'] is not None]
            if vals:
                s = sum(a for a, _ in vals)
                mu = sum(a * b for a, b in vals) / s
                sd = math.sqrt(sum(a * (b - mu) ** 2 for a, b in vals) / s)
                modes[m] = {'margin': mu, 'spread': sd}
        return {'pSuccess': ps, 'modes': modes, 'distance': near[0][0]}

    # ------------------------------------------------------------------ steps
    def seed(self, n):
        for pt in latin_hypercube(self.axes, n, self.rng):
            self.evaluate(pt, 'seed')
        self.check_hints()

    def explore(self, n, pool=200):
        """Evaluate the n most informative candidates: not eliminated, predicted near the boundary (pSuccess
        closest to 0.5), far from evaluated points (ties broken by distance)."""
        cands = latin_hypercube(self.axes, pool, self.rng)
        scored = []
        for c in cands:
            if self.eliminated_by(c):
                continue
            pr = self.predict(c)
            if pr['pSuccess'] is None:
                continue
            scored.append((abs(pr['pSuccess'] - 0.5) - 0.5 * (pr['distance'] or 0.0), c))
        scored.sort(key=lambda t: t[0])
        for _, c in scored[:n]:
            self.evaluate(c, 'explore')
        self.check_hints()

    def creep(self, start, axis, direction, step_frac=0.1, max_steps=20):
        """From a passing point, step `axis` by step_frac of its range in `direction` until a failure or the
        range end; bisect to tol. -> {'axis', 'direction', 'boundary': value | None, 'reason': mode | 'range end',
        'lastPass': id, 'firstFail': id}"""
        a = self.ax[axis]
        cur = dict(start['point'])
        last_pass = start
        if a['kind'] == 'discrete':
            vals = a['values']
            i = vals.index(cur[axis])
            while 0 <= i + direction < len(vals):
                i += direction
                cur[axis] = vals[i]
                r = self.evaluate(dict(cur), 'creep', parent=last_pass['id'], note='%s -> %r' % (axis, vals[i]))
                if not r['ok']:
                    return {'axis': axis, 'direction': direction, 'boundary': vals[i], 'reason': r['firstFailure'],
                            'lastPass': last_pass['id'], 'firstFail': r['id']}
                last_pass = r
            return {'axis': axis, 'direction': direction, 'boundary': None, 'reason': 'range end',
                    'lastPass': last_pass['id'], 'firstFail': None}
        lo, hi = a['range']
        u = _norm([a], {axis: cur[axis]})[0]
        for _ in range(max_steps):
            u2 = min(1.0, max(0.0, u + direction * step_frac))
            if abs(u2 - u) < 1e-12:
                break
            cur[axis] = _from_unit(a, u2)
            r = self.evaluate(dict(cur), 'creep', parent=last_pass['id'], note='%s -> %.6g' % (axis, cur[axis]))
            if not r['ok']:
                # bisect between u (pass) and u2 (fail)
                ul, uh, fail = u, u2, r
                while abs(uh - ul) > self.tol:
                    um = (ul + uh) / 2
                    cur[axis] = _from_unit(a, um)
                    rm = self.evaluate(dict(cur), 'bisect', parent=last_pass['id'], note='%s -> %.6g' % (axis, cur[axis]))
                    if rm['ok']:
                        ul, last_pass = um, rm
                    else:
                        uh, fail = um, rm
                return {'axis': axis, 'direction': direction,
                        'boundary': (_from_unit(a, ul) + _from_unit(a, uh)) / 2, 'reason': fail['firstFailure'],
                        'lastPass': last_pass['id'], 'firstFail': fail['id'],
                        'bracket': [_from_unit(a, ul), _from_unit(a, uh)]}
            last_pass, u = r, u2
        return {'axis': axis, 'direction': direction, 'boundary': None, 'reason': 'range end',
                'lastPass': last_pass['id'], 'firstFail': None}

    def creep_all(self, starts=None, growth=None):
        """Creep every axis both ways from each start (default: the largest passing point). growth: {axis: +1/-1}
        the direction tried first (e.g. size up)."""
        ok = [p for p in self.points if p['ok']]
        if not ok:
            return []
        if starts is None:
            starts = [max(ok, key=lambda p: self.size_key(p) if self.size_key else 0)]
        out = []
        for s in starts:
            for a in self.axes:
                dirs = [growth.get(a['name'], 1), -growth.get(a['name'], 1)] if growth else [1, -1]
                for dr in dirs:
                    out.append(dict(self.creep(s, a['name'], dr), start=s['id']))
        self.check_hints()
        return out

    def _step(self, pt, axis, direction, frac):
        a = self.ax[axis]
        q = dict(pt)
        if a['kind'] == 'discrete':
            i = a['values'].index(q[axis]) + direction
            if not 0 <= i < len(a['values']):
                return None
            q[axis] = a['values'][i]
        else:
            u = _norm([a], q)[0]
            u2 = min(1.0, max(0.0, u + direction * frac))
            if abs(u2 - u) < 1e-12:
                return None
            q[axis] = _from_unit(a, u2)
        return q

    def expand(self, axis, direction, rounds=8, probe_frac=0.05, step_frac=0.1):
        """Grow `axis` in `direction` past its walls by trading the other axes (Dustin: "creep parameters to try and
        expand where we know the space of reasonable success is").
          1 creep the growth axis from the best passing point to its wall (reason m)
          2 from the last pass, probe every other axis one small step each way: the measured change of m's margin
            per step (finite difference, both points evaluated and kept)
          3 creep the axis / direction with the largest gain on m to ITS wall (the mode that stops it is recorded)
          4 repeat from 1; stop when the growth creep reaches the range end, or no trade gains margin on m, or the
            growth stops advancing
        -> {'axis', 'direction', 'reached', 'limitedBy', 'trades': [{axis, direction, gainPerStep, blockedBy,
            reachedValue}], 'rounds': [...]}"""
        ok = [p for p in self.points if p['ok']]
        if not ok:
            return {'axis': axis, 'direction': direction, 'reached': None, 'limitedBy': 'no passing point'}

        def along(p):
            a = self.ax[axis]
            v = p['point'][axis]
            return direction * (a['values'].index(v) if a['kind'] == 'discrete' else v)
        start = max(ok, key=along)
        trades, log, best = [], [], along(start)
        limited = None
        for _ in range(rounds):
            g = self.creep(start, axis, direction, step_frac=step_frac)
            last = self.points[g['lastPass']]
            log.append(dict(g))
            if g['reason'] == 'range end':
                limited = 'range end'
                break
            m = g['reason']
            gains = []
            for other in self.axes:
                if other['name'] == axis:
                    continue
                for dr in (+1, -1):
                    q = self._step(last['point'], other['name'], dr, probe_frac)
                    if q is None:
                        continue
                    r = self.evaluate(q, 'probe', parent=last['id'], note='trade %s %+d for %s' % (other['name'], dr, m))
                    if m in r['modes'] and m in last['modes'] and r['modes'][m]['margin'] is not None:
                        gains.append((r['modes'][m]['margin'] - last['modes'][m]['margin'], other['name'], dr, r))
            gains = [gg for gg in gains if gg[0] > 0 and gg[3]['ok']]
            if not gains:
                limited = m
                break
            gains.sort(key=lambda gg: -gg[0])
            gain, oname, dr, r = gains[0]
            c = self.creep(r, oname, dr, step_frac=step_frac)
            trades.append({'axis': oname, 'direction': dr, 'forMode': m, 'gainPerProbe': gain,
                           'blockedBy': c['reason'], 'reachedValue': self.points[c['lastPass']]['point'][oname]})
            start = self.points[c['lastPass']]
            g2 = self.creep(start, axis, direction, step_frac=step_frac)
            log.append(dict(g2))
            nxt = self.points[g2['lastPass']]
            if along(nxt) <= best + 1e-12:
                limited = g2['reason']
                start = nxt
                break
            best, start = along(nxt), nxt
            limited = g2['reason']
            if g2['reason'] == 'range end':
                break
        self.check_hints()
        top = max((p for p in self.points if p['ok']), key=along)
        return {'axis': axis, 'direction': direction, 'reached': top['point'][axis], 'reachedPoint': top['id'],
                'limitedBy': limited, 'trades': trades, 'rounds': log}

    # ------------------------------------------------------------------ limit-state surfaces ("breaking boundaries")
    def _point_at(self, x):
        return {a['name']: _from_unit(a, u) for a, u in zip(self.axes, x)}

    def _margin(self, rec, mode):
        m = rec['modes'].get(mode)
        return None if m is None else m['margin']

    def limit_state_points(self, mode, n_pairs=12, max_iter=12, normals=True, normal_step=0.02):
        """Points ON mode's limit-state surface g_mode = 0 (the margin), found between a point passing that mode
        and one failing it by regula falsi (Illinois) on the margin along the straight segment in normalised
        coordinates, bisection-safeguarded, to self.tol of the unit cube.
        A segment interior where `mode` is not evaluated (an earlier mode failed first) is MASKED: the boundary is
        hidden behind that other failure there (recorded with the masking mode).
        normals: at each boundary point, the gradient of g by forward differences (one evaluation per axis), as
        the unit normal pointing toward SAFETY (direction cosines: which axes drive this failure, FORM importance).
        -> {'mode', 'points': [{x, point, gNormalised?, normal{axis: cos}, bracket ids}], 'masked': [...]}"""
        passing = [p for p in self.points if self._margin(p, mode) is not None and p['modes'][mode]['ok']]
        failing = [p for p in self.points if self._margin(p, mode) is not None and not p['modes'][mode]['ok']]
        out, masked = [], []
        if not passing or not failing:
            return {'mode': mode, 'points': out, 'masked': masked,
                    'note': 'need points both passing and failing this mode (pass %d, fail %d)'
                            % (len(passing), len(failing))}
        pairs = []
        for q in failing:                   # each failure to its nearest pass of this mode: short segments
            xq = _norm(self.axes, q['point'])
            p = min(passing, key=lambda r: math.dist(xq, _norm(self.axes, r['point'])))
            pairs.append((math.dist(xq, _norm(self.axes, p['point'])), p, q))
        pairs.sort(key=lambda t: t[0])
        seen = set()
        for _, p, q in pairs:
            if len(out) + len(masked) >= n_pairs:
                break
            if (p['id'], q['id']) in seen:
                continue
            seen.add((p['id'], q['id']))
            xa, xb = _norm(self.axes, p['point']), _norm(self.axes, q['point'])
            ga, gb = self._margin(p, mode), self._margin(q, mode)
            ta, tb, side, hit = 0.0, 1.0, 0, None
            ga_true, gb_true = ga, gb                      # Illinois halves ga / gb; the root uses the true ones
            length = math.dist(xa, xb)
            for _it in range(max_iter):
                if (tb - ta) * length <= self.tol:
                    break
                t = tb - gb * (tb - ta) / (gb - ga) if gb != ga else 0.5 * (ta + tb)
                if not (ta < t < tb) or (tb - ta) * length < 4 * self.tol:
                    t = 0.5 * (ta + tb)
                x = [a + t * (b - a) for a, b in zip(xa, xb)]
                r = self.evaluate(self._point_at(x), 'limit-state', parent=p['id'],
                                  note='%s boundary between %d and %d' % (mode, p['id'], q['id']))
                g = self._margin(r, mode)
                if g is None:
                    hit = ('masked', r)
                    break
                if g > 0:
                    ta, ga, ga_true = t, g, g
                    if side == 1:
                        gb *= 0.5                       # Illinois
                    side = 1
                else:
                    tb, gb, gb_true = t, g, g
                    if side == -1:
                        ga *= 0.5
                    side = -1
            if hit:
                masked.append({'by': hit[1]['firstFailure'], 'at': hit[1]['id'], 'pair': [p['id'], q['id']]})
                continue
            t0 = (ta - ga_true * (tb - ta) / (gb_true - ga_true) if gb_true != ga_true
                  else 0.5 * (ta + tb))                       # linear root in the bracket (true margins)
            t0 = min(tb, max(ta, t0))
            x0 = [a + t0 * (b - a) for a, b in zip(xa, xb)]
            rec = {'x': x0, 'point': self._point_at(x0), 'bracket': [ta, tb], 'pair': [p['id'], q['id']],
                   'bracketWidth': (tb - ta) * length}
            if normals:
                base = self.evaluate(self._point_at(x0), 'limit-state', note='%s boundary point' % mode)
                g0 = self._margin(base, mode)
                grad = {}
                if g0 is not None:
                    for i, a in enumerate(self.axes):
                        if a['kind'] == 'discrete':
                            continue
                        xs = list(x0)
                        h = normal_step if xs[i] + normal_step <= 1 else -normal_step
                        xs[i] += h
                        rr = self.evaluate(self._point_at(xs), 'limit-state', parent=base['id'],
                                           note='%s normal d/d%s' % (mode, a['name']))
                        g1 = self._margin(rr, mode)
                        if g1 is not None:
                            grad[a['name']] = (g1 - g0) / h
                    nrm = math.sqrt(sum(v * v for v in grad.values())) or 1.0
                    rec['normal'] = {k: v / nrm for k, v in grad.items()}
                    rec['gradNorm'] = nrm
                    # switch effects: every other value of every discrete axis at this boundary point (Dustin:
                    # explore options such as potting / coats / spool count): delta g, or the mode that masks it
                    sw = {}
                    for a in self.axes:
                        if a['kind'] != 'discrete':
                            continue
                        here = rec['point'][a['name']]
                        for val in a['values']:
                            if val == here:
                                continue
                            q = dict(rec['point'])
                            q[a['name']] = val
                            rr = self.evaluate(q, 'limit-state', parent=base['id'],
                                               note='%s switch %s -> %r' % (mode, a['name'], val))
                            g1 = self._margin(rr, mode)
                            sw.setdefault(a['name'], {})[repr(val)] = {
                                'from': repr(here), 'dg': None if g1 is None else g1 - g0,
                                'maskedBy': rr['firstFailure'] if g1 is None else None, 'passesAll': rr['ok']}
                    rec['switches'] = sw
            out.append(rec)
        return {'mode': mode, 'points': out, 'masked': masked}

    def margin_surrogate(self, mode, ridge=1e-6):
        """Quadratic least-squares fit of g_mode over the normalised continuous axes (+ one-hot discrete axes),
        from every point where the mode was evaluated. Residual sd -> P(fail at x) = Phi(-g_hat / sd).
        -> {'predict': fn(point) -> (g_hat, sd, pFail), 'r2', 'sd', 'n', 'terms'} or None (too few points)."""
        import numpy as np
        rows = [p for p in self.points if self._margin(p, mode) is not None]

        def fit(A, y):
            sc = max(float(np.std(y)), 1e-300)
            return np.linalg.solve(A.T @ A + ridge * np.eye(A.shape[1]), A.T @ (y / sc)) * sc
        nterms = len(surrogate_features(self.axes, rows[0]['point'])) if rows else 0
        if len(rows) < nterms + 5:
            return None
        y = np.array([self._margin(p, mode) for p in rows])
        if len(set(np.round(y, 12))) <= 2:
            # constant or pass / fail only (e.g. +1 / -1): no graded margin to fit; P(fail) not from a surrogate
            return {'predict': None, 'r2': None, 'sd': None, 'n': len(rows), 'terms': nterms,
                    'graded': False, 'recipe': {'kind': 'none', 'why': 'margin takes %d value(s): not graded'
                                                % len(set(np.round(y, 12)))}}
        # model choice by 5-fold cross-validated BRIER score of P(fail) (what the surface is for: predicting failure),
        # over basis {linear, log} x target {identity, asinh(g / s)} (asinh keeps the sign, so the boundary stays at
        # g = 0, and compresses far-from-boundary tails that would otherwise dominate least squares); s = median |g|
        idx = list(range(len(rows)))
        random.Random(0).shuffle(idx)
        folds = [idx[k::5] for k in range(5)]
        s_t = float(np.median(np.abs(y))) or 1.0
        fail = (y <= 0).astype(float)
        targets = {'identity': (lambda g: g), 'asinh': (lambda g: np.arcsinh(g / s_t))}

        def p_of(gh, sdv):
            sdv = max(sdv, 1e-300)
            return 0.5 * np.array([math.erfc(v / (sdv * math.sqrt(2.0))) for v in gh])
        scores, mats = {}, {}
        for basis in ('linear', 'log'):
            A = np.array([surrogate_features(self.axes, p['point'], basis) for p in rows])
            mats[basis] = A
            for tname, tf in targets.items():
                yt = tf(y)
                brier, miss = 0.0, 0
                for fo in folds:
                    tr = np.ones(len(rows), bool)
                    tr[fo] = False
                    c = fit(A[tr], yt[tr])
                    r_tr = yt[tr] - A[tr] @ c
                    sd_tr = math.sqrt(float(r_tr @ r_tr) / max(1, int(tr.sum()) - A.shape[1]))
                    gh = A[~tr] @ c
                    pf = p_of(gh, sd_tr)
                    brier += float(((pf - fail[~tr]) ** 2).sum())
                    miss += int(((gh <= 0) != (y[~tr] <= 0)).sum())
                scores[(basis, tname)] = {'brier': brier / len(rows), 'misclassified': miss / len(rows)}
        basis, tname = min(scores, key=lambda k: (scores[k]['brier'], scores[k]['misclassified']))
        A = mats[basis]
        yt = targets[tname](y)
        coef = fit(A, yt)
        res = yt - A @ coef
        dof = max(1, len(rows) - nterms)
        sd = math.sqrt(float(res @ res) / dof)
        ss = float(((yt - yt.mean()) ** 2).sum()) or 1e-300
        r2 = 1.0 - float(res @ res) / ss
        cvs = {'%s/%s' % k: v for k, v in scores.items()}

        def predict(pt):
            gt = float(np.array(surrogate_features(self.axes, pt, basis)) @ coef)
            g = gt if tname == 'identity' else s_t * math.sinh(gt)
            return g, sd, 0.5 * math.erfc(gt / (max(sd, 1e-300) * math.sqrt(2.0)))
        return {'predict': predict, 'r2': r2, 'sd': sd, 'n': len(rows), 'terms': nterms, 'graded': True,
                'basis': basis, 'target': tname, 'cv': cvs, 'cvChosen': scores[(basis, tname)],
                'recipe': {'kind': 'quadratic', 'basis': basis, 'target': tname, 'target_scale': s_t,
                           'features': SURROGATE_RECIPE, 'coef': [float(c) for c in coef], 'sd': sd,
                           'r2_in_target': r2, 'n': len(rows), 'cv': cvs,
                           'pfail': 'Phi(-(features . coef) / sd) in the TARGET space (asinh keeps the sign)'}}

    def map_limit_states(self, modes=None, n_pairs=12, normals=True, mc=4000, band=(0.1, 0.9)):
        """Every mode's breaking boundary: located points with normals, the surrogate, and over the whole space
        (Monte Carlo on the surrogate) the fraction where that mode is LIKELY to fail (P > band hi), uncertain
        (band) and likely safe; axis importance = mean |normal component| over the located points.
        -> {mode: {...}}"""
        found = sorted({m for p in self.points for m in p['modes']}) if modes is None else list(modes)
        out = {}
        for m in found:
            ls = self.limit_state_points(m, n_pairs=n_pairs, normals=normals)
            imp = {}
            for pt in ls['points']:
                for k, v in (pt.get('normal') or {}).items():
                    imp.setdefault(k, []).append(v)
            importance = {k: {'meanAbsCos': sum(abs(x) for x in v) / len(v),
                              'safeDirection': 'raise' if sum(v) > 0 else 'lower'} for k, v in imp.items()}
            switch = {}
            for pt in ls['points']:
                for ax, vals in (pt.get('switches') or {}).items():
                    for val, e in vals.items():
                        s = switch.setdefault(ax, {}).setdefault(val, {'dg': [], 'masked': 0, 'rescues': 0})
                        if e['dg'] is None:
                            s['masked'] += 1
                        else:
                            s['dg'].append(e['dg'])
                        s['rescues'] += 1 if e['passesAll'] else 0
            switch_effects = {ax: {val: {'meanDg': (sum(s['dg']) / len(s['dg'])) if s['dg'] else None,
                                         'minDg': min(s['dg']) if s['dg'] else None,
                                         'maxDg': max(s['dg']) if s['dg'] else None,
                                         'n': len(s['dg']), 'masked': s['masked'], 'passesAllAfter': s['rescues']}
                                   for val, s in vals.items()} for ax, vals in switch.items()}
            sur = self.margin_surrogate(m)
            frac = None
            if sur and sur.get('graded'):
                cnt = [0, 0, 0]
                for pt in latin_hypercube(self.axes, mc, self.rng):
                    pf = sur['predict'](pt)[2]
                    cnt[0 if pf > band[1] else (2 if pf < band[0] else 1)] += 1
                frac = {'likelyFail': cnt[0] / mc, 'uncertain': cnt[1] / mc, 'likelySafe': cnt[2] / mc,
                        'note': 'of the whole box, this mode alone, surrogate P(fail) bands %s' % (band,)}
            out[m] = {'boundaryPoints': ls['points'], 'masked': ls['masked'], 'note': ls.get('note'),
                      'importance': [dict(axis=k, **v) for k, v in sorted(importance.items(),
                                                                         key=lambda kv: -kv[1]['meanAbsCos'])],
                      'surrogate': None if not sur else {k: sur.get(k) for k in ('r2', 'sd', 'n', 'terms', 'graded',
                                                                                    'basis', 'target', 'cvChosen')},
                      'spaceFractions': frac, '_predict': sur['predict'] if sur else None,
                      'switchEffects': switch_effects,
                      'surrogateRecipe': sur['recipe'] if sur else None}
        self.check_hints()
        return out

    # ------------------------------------------------------------------ report
    def sensitivities(self):
        """Per mode and axis: the median of d(margin)/d(normalised axis) over point pairs differing in that axis
        only (creep / bisect pairs). Sign tells which way to move to gain margin."""
        out = {}
        for i, p in enumerate(self.points):
            for q in self.points[i + 1:]:
                diff = [a for a in self.axes if p['point'][a['name']] != q['point'][a['name']]]
                if len(diff) != 1:
                    continue
                a = diff[0]
                du = _norm([a], q['point'])[0] - _norm([a], p['point'])[0]
                if abs(du) < 1e-12:
                    continue
                for m in set(p['modes']) & set(q['modes']):
                    mp, mq = p['modes'][m]['margin'], q['modes'][m]['margin']
                    if mp is None or mq is None:
                        continue
                    out.setdefault(m, {}).setdefault(a['name'], []).append((mq - mp) / du)
        res = {}
        for m, d in out.items():
            res[m] = {}
            for axis, v in d.items():
                v = sorted(v)
                res[m][axis] = {'median_per_range': v[len(v) // 2], 'pairs': len(v),
                                'toGainMargin': ('raise' if v[len(v) // 2] > 0 else 'lower') + ' ' + axis}
        return res

    def report(self, boundaries=()):
        ok = [p for p in self.points if p['ok']]
        fails = {}
        for p in self.points:
            if not p['ok']:
                fails.setdefault(p['firstFailure'], []).append(p['id'])
        box = {}
        for a in self.axes:
            vals = [p['point'][a['name']] for p in ok]
            if vals:
                box[a['name']] = [min(vals), max(vals)] if a['kind'] == 'continuous' else sorted(set(vals), key=a['values'].index)
        largest = max(ok, key=self.size_key) if ok and self.size_key else None
        origins = {}
        for p in self.points:
            origins[p['origin']] = origins.get(p['origin'], 0) + 1
        return {'evaluated': len(self.points), 'byOrigin': origins, 'viable': len(ok),
                'successBox': box, 'failuresByReason': {k: len(v) for k, v in fails.items()},
                'failurePoints': fails, 'boundaries': list(boundaries), 'hintsKept': self.hints,
                'hintsDropped': self.dropped_hints, 'sensitivity': self.sensitivities(),
                'largestViable': largest}
