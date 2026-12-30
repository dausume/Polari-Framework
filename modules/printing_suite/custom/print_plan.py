"""
@module printing_suite.custom.print_plan

What it takes to print a set of parts, and how many to put on a plate (Dustin, 2026-12-30: time and energy per scenario, a choice of packing, learning from
the failures seen per model, exact machine and part, speed against loss).

  failure_rates   what the counted plates say, per part on one machine; few prints lean on the machine, the machine on its model, the model on everything
  print_plan      hours, energy, plates and expected loss for each packing strategy, and the best number per plate for each part

A plate of n takes wait + n x each (PrintPartTime, from the slicer). A failure either spoils its own part or stops the whole plate: `spread` is the share of
the second kind. Lost things are printed again, alone, a stopped plate as a whole. No print seen = rate unknown, never 0: then the planner needs a rate
to assume, and says at which rate its advice turns.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

KNOBS = dict(lean=20.0, sure=0.9, gap_mm=10.0, edge_mm=2.0, noticed_at=0.5, spread_unknown=1.0, tries=[1, 2, 3, 4, 6, 8, 12, 16, 20, 25, 30, 40])
STRATEGIES = ('one part a plate', 'same parts together', 'best number for each part')
GOALS = ('speed', 'least loss', 'balance')


def _get(r, k, d=None):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager else []


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def knobs(manager):
    for r in _rows(manager, 'PrintPlanKnobs'):
        if _get(r, 'name') == 'print-plan':
            return dict(KNOBS, **json.loads(_get(r, 'knobs_json') or '{}'))
    return dict(KNOBS)


def _seen(manager, machine):
    """The countable outcomes: [model, machine, part, tried by itself, failed, stopped]; lost-with-the-plate things say nothing about their own part."""
    since = {_get(r, 'name'): _get(r, 'serviced_at') or '' for r in _rows(manager, 'FabMachine')}
    model_of = {_get(r, 'name'): _get(r, 'model') or '' for r in _rows(manager, 'FabMachine')}
    out = []
    for r in _rows(manager, 'PrintPartOutcome'):
        tried, failed, lost = (int(_num(_get(r, k)) or 0) for k in ('tried', 'failed', 'lost_with_plate'))
        n = tried - lost
        if n <= 0 or failed < 0 or failed > n:
            continue
        m = _get(r, 'machine') or ''
        mine = m if (_get(r, 'printed_at') or '') >= since.get(m, '') else ''      # before its last service: counts for the model only
        out.append((_get(r, 'model') or model_of.get(m, ''), mine, _get(r, 'part') or '', n, failed, _get(r, 'stopped_plate') or ''))
    return out


def rate(seen, k, model, machine, part, assumed=None):
    """-> dict(rate, low, high, own prints, steps) or None when nothing was printed and nothing assumed."""
    def count(f):
        return sum(s[3] for s in seen if f(s)), sum(s[4] for s in seen if f(s))
    lean = k['lean']
    n0, f0 = count(lambda s: True)
    if assumed is None and not n0:
        return None
    r0 = max(1e-9, (f0 + 0.5) / (n0 + 1.0) if assumed is None else (f0 + lean * assumed) / (n0 + lean))
    nm, fm = count(lambda s: s[0] == model)
    rm = (fm + lean * r0) / (nm + lean)
    nx, fx = count(lambda s: machine and s[1] == machine)
    rx = (fx + lean * rm) / (nx + lean)
    np_, fp = count(lambda s: s[2] == part)
    factor = ((fp + lean * r0) / (np_ + lean)) / r0
    top = min(0.95, rx * factor)
    n, f = count(lambda s: s[2] == part and (s[1] == machine if machine else s[0] == model))
    a, b = f + lean * top, n - f + lean * (1.0 - top)
    from scipy.stats import beta
    side = (1.0 - k['sure']) / 2.0
    return dict(rate=a / (a + b), low=float(beta.ppf(side, a, b)), high=float(beta.ppf(1.0 - side, a, b)), own_prints=n, own_failed=f,
                steps=dict(all=[n0, f0, r0], model=[nm, fm, rm], machine=[nx, fx, rx], part_anywhere=[np_, fp, factor]))


def _spread(seen, k):
    said = [s for s in seen if s[4] and s[5] in ('yes', 'no')]
    n, y = len(said), sum(s[5] == 'yes' for s in said)
    return ((y + 1.0) / (n + 2.0), n) if n else (k['spread_unknown'], 0)


def _best_power(manager, model, machine):
    rows = _rows(manager, 'PrinterPower')
    for f in (lambda r: machine and _get(r, 'machine') == machine, lambda r: _get(r, 'model') == model and not _get(r, 'machine')):
        hit = [r for r in rows if f(r) and (_num(_get(r, 'print_power')) or -1) > 0]
        if hit:
            hit.sort(key=lambda r: bool(_get(r, 'is_prior')))
            return hit[0]
    return None


def capacity(size, bed, gap, edge=0.0):
    """How many of a box stand on the bed in rows, the better of its two turns."""
    x, y, z = size
    bed = (bed[0] - 2 * edge, bed[1] - 2 * edge, bed[2])
    if z > bed[2]:
        return 0
    return max(int((bed[0] + gap) // (a + gap)) * int((bed[1] + gap) // (b + gap)) for a, b in ((x, y), (y, x)))


def plate_cost(things, change_s, spread, noticed):
    """One plate until all its things are good. things: [dict(n, wait_s, each_s, grams, p)] -> run_s, print_s (heaters on), busy_s (with changes), lost_g, starts."""
    run = max(t['wait_s'] for t in things) + sum(t['n'] * t['each_s'] for t in things)
    grams = sum(t['n'] * t['grams'] for t in things)
    ok = 1.0
    for t in things:
        ok *= (1.0 - spread * t['p']) ** t['n']
    stops = (1.0 - ok) / ok
    printing, starts, lost = run * (1.0 + stops * noticed), 1.0 + stops, stops * noticed * grams
    for t in things:
        # spoiled by itself, seen when the plate comes off: printed again alone until it is good
        first = t['n'] * (1.0 - spread) * t['p'] / (1.0 - spread * t['p'])
        again = first / (1.0 - t['p'])
        printing += again * (t['wait_s'] + t['each_s'])
        starts += again
        lost += again * t['grams']
    return dict(run_s=run, print_s=printing, busy_s=printing + starts * change_s, lost_g=lost, starts=starts)


def _score(goal, hours, lost_g, g_per_hour):
    return {'speed': (hours, lost_g), 'least loss': (lost_g, hours)}.get(goal) or (hours + lost_g / g_per_hour, hours)


@read_only
def failure_rates(manager=None, model='', machine='', part='', assume_fail_pct=''):
    """analysis prt-failure-rates"""
    k = knobs(manager)
    if machine and not model:
        model = next((_get(r, 'model') for r in _rows(manager, 'FabMachine') if _get(r, 'name') == machine), '')
    if not model:
        return dict(ok=False, error='state model, or a machine that has a FabMachine row')
    a = _num(assume_fail_pct)
    seen = _seen(manager, machine)
    parts = [part] if part else sorted({s[2] for s in seen} | {_get(r, 'part') for r in _rows(manager, 'PrintPartTime') if _get(r, 'model') == model})
    out = {p: rate(seen, k, model, machine, p, None if a is None else a / 100.0) for p in parts}
    s, n = _spread(seen, k)
    return dict(ok=True, model=model, machine=machine, rates=out, unknown=[p for p, v in out.items() if v is None], share_that_stops_the_plate=s, stops_noted=n,
                note='a rate leans on the level above it as if that were %g prints; nothing printed and nothing assumed = unknown, not 0' % k['lean'])


@read_only
def print_plan(manager=None, parts_json='', model='', machine='', change_min='', goal='balance', grams_per_hour='', assume_fail_pct='', bed_mm_json='', most='', price_per_kwh='', price_per_kg='', plates_json=''):
    """analysis prt-print-plan"""
    k = knobs(manager)
    if machine and not model:
        model = next((_get(r, 'model') for r in _rows(manager, 'FabMachine') if _get(r, 'name') == machine), '')
    try:
        want = {str(p): int(n) for p, n in (json.loads(parts_json) if isinstance(parts_json, str) else parts_json).items()}
        bed = json.loads(bed_mm_json) if isinstance(bed_mm_json, str) and bed_mm_json else (bed_mm_json or None)
        given = json.loads(plates_json) if isinstance(plates_json, str) and plates_json else (plates_json or None)
    except (ValueError, TypeError, AttributeError):
        return dict(ok=False, error='parts_json is {"part": count}, bed_mm_json [x, y, z], plates_json [{"part": count}, ...]')
    ch, goal = _num(change_min), goal or 'balance'
    if not want or min(want.values()) < 1 or not model or ch is None or ch < 0:
        return dict(ok=False, error='state parts_json, model (or machine) and change_min: minutes from the end of a plate to the start of the next, cooling included; nobody holds that figure yet')
    if goal not in GOALS:
        return dict(ok=False, error='goal is one of: ' + ', '.join(GOALS))
    gph = _num(grams_per_hour)
    if goal == 'balance' and not gph:
        return dict(ok=False, error='the goal balance needs grams_per_hour: how much lost plastic an hour saved is worth')
    if not bed:
        bed = next(([_get(r, 'bed_%s_mm' % a) for a in 'xyz'] for r in _rows(manager, 'SlicerProfile') if _get(r, 'printer') == model), None)
    if not bed or len(bed) != 3:
        return dict(ok=False, error='no SlicerProfile row for %r: state bed_mm_json' % model)
    T = {_get(r, 'part'): r for r in _rows(manager, 'PrintPartTime') if _get(r, 'model') == model}
    missing = [p for p in want if p not in T]
    if missing:
        return dict(ok=False, error='not sliced for %s yet: %s' % (model, ', '.join(missing)))
    a = _num(assume_fail_pct)
    seen = _seen(manager, machine)
    rates = {p: rate(seen, k, model, machine, p, None if a is None else a / 100.0) for p in want}
    if any(v is None for v in rates.values()):
        return dict(ok=False, error='no print has been counted yet, so the failure rate is unknown: state assume_fail_pct, or count plates in PrintPartOutcome')
    spread, noted = _spread(seen, k)
    S, cap_all = ch * 60.0, int(_num(most) or 0)
    caps = {p: capacity(json.loads(_get(T[p], 'size_mm_json')), bed, k['gap_mm'], k['edge_mm']) for p in want}
    if any(c < 1 for c in caps.values()):
        return dict(ok=False, error='does not fit the bed: ' + ', '.join(p for p, c in caps.items() if c < 1))
    if cap_all > 0:
        caps = {p: min(c, cap_all) for p, c in caps.items()}

    def thing(p, n, q=None):
        r = T[p]
        return dict(n=n, wait_s=_get(r, 'wait_s'), each_s=_get(r, 'each_s'), grams=_get(r, 'grams'), p=rates[p]['rate'] if q is None else q)

    def lay(p, per, q=None):
        """all wanted of one part, `per` a plate"""
        full, rest = divmod(want[p], per)
        cs = [(full, plate_cost([thing(p, per, q)], S, spread, k['noticed_at']))] if full else []
        if rest:
            cs.append((1, plate_cost([thing(p, rest, q)], S, spread, k['noticed_at'])))
        return dict({f: sum(m * c[f] for m, c in cs) for f in ('run_s', 'print_s', 'busy_s', 'lost_g', 'starts')}, plates=full + bool(rest), most_on_a_plate_g=min(per, want[p]) * _get(T[p], 'grams'), longest_s=max(c['run_s'] for _, c in cs))

    def pick(p, q=None):
        cap = min(caps[p], want[p])
        return min(sorted({n for n in k['tries'] if n < cap} | {cap}), key=lambda n: (lambda c: _score(goal, c['busy_s'] / 3600.0, c['lost_g'], gph))(lay(p, n, q)))

    pw = _best_power(manager, model, machine)
    price, per_kg = _num(price_per_kwh), _num(price_per_kg)
    made_g = sum(n * _get(T[p], 'grams') for p, n in want.items())

    def total(ls):
        z = {f: sum(l[f] for l in ls) for f in ('run_s', 'print_s', 'busy_s', 'lost_g', 'starts', 'plates')}
        kwh = None if pw is None else (z['print_s'] / 3600.0 * _get(pw, 'print_power') + z['starts'] * max(0.0, _get(pw, 'warm_wh'))) / 1000.0
        return dict(plates=z['plates'], hours_if_all_goes_well=(z['run_s'] + z['plates'] * S) / 3600.0, hours_expected=z['busy_s'] / 3600.0, printing_h=z['print_s'] / 3600.0, lost_g_expected=z['lost_g'], energy_k_unit_h=kwh,
                    energy_cost=None if kwh is None or price is None else kwh * price, filament_g=made_g + z['lost_g'], filament_cost=None if per_kg is None else (made_g + z['lost_g']) / 1000.0 * per_kg, most_lost_at_once_g=max(l['most_on_a_plate_g'] for l in ls), longest_plate_h=max(l['longest_s'] for l in ls) / 3600.0)

    best = {p: pick(p) for p in want}
    out = {STRATEGIES[0]: total([lay(p, 1) for p in want]), STRATEGIES[1]: total([lay(p, min(caps[p], want[p])) for p in want]), STRATEGIES[2]: total([lay(p, best[p]) for p in want])}
    if given:
        tally, ls = {}, []
        for pl in given:
            for p, n in pl.items():
                tally[p] = tally.get(p, 0) + int(n)
        if tally != want:
            return dict(ok=False, error='plates_json does not hold exactly the parts wanted')
        for pl in given:
            ts = [thing(p, int(n)) for p, n in pl.items()]
            c = plate_cost(ts, S, spread, k['noticed_at'])
            ls.append(dict(c, plates=1, most_on_a_plate_g=sum(t['n'] * t['grams'] for t in ts), longest_s=c['run_s']))
        out['the plates given'] = total(ls)
    advice = {}
    for p in want:
        turns, last = [], None
        for pct in (0.1, 0.2, 0.5, 1, 2, 3, 5, 7.5, 10, 15, 20, 30):
            n = pick(p, pct / 100.0)
            if n != last:
                turns.append([pct, n])
                last = n
        lo, hi = pick(p, rates[p]['low']), pick(p, rates[p]['high'])
        advice[p] = dict(a_plate=best[p], fits=caps[p], fail_rate=rates[p]['rate'], low=rates[p]['low'], high=rates[p]['high'], own_prints=rates[p]['own_prints'], settled=lo == hi, if_low=lo, if_high=hi, from_fail_pct=turns)
    return dict(ok=True, model=model, machine=machine, goal=goal, strategies=out, advice=advice, share_that_stops_the_plate=spread, stops_noted=noted, rate_basis='assumed %g %%, corrected by %d prints counted' % (a, sum(s[3] for s in seen)) if a is not None else '%d prints counted' % sum(s[3] for s in seen),
                power=None if pw is None else dict(print_power=_get(pw, 'print_power'), unit=_get(pw, 'unit'), warm_wh=_get(pw, 'warm_wh'), measured_on=_get(pw, 'measured_on')), change_min=ch,
                not_modelled=['the kept strategies put one kind of part on a plate; mixed plates come from the plate planner as plates_json', 'a plate that ends at night waits for a person', 'a failure is noticed half way through on average (knob)',
                              'the time is the slicer\'s; the real one replaces it when plates are timed'])
