"""
@module supplychain.custom.loop_analysis

w-1 (Dustin 2026-12-31): does an economy of machines, parts and materials keep itself going? dependency_check looks
one step back; a loop needs the whole set at once. Works on SupplyNode rows as supplychain.loop_seed writes them: one
row per WAY to make a thing.

  closure          take everything as given, strike out what has no way left whose needs are all there, repeat until
                   nothing changes: the largest self-sustaining set. Circles are allowed (a mill makes mills).
  start order      build up from nature instead; when stuck, get the one thing that lets most others follow.
  lasting imports  the bought things left after dropping every one the loop does as well without.
  top-up           closure with recycled streams not counted as a source; what falls out lives on scrap alone.

Scenario = held (simply there) and excluded (not allowed): inputs of the call, never stored on a row. Nature and
knowledge are always there. No quantities, losses, grades or readiness: a closed loop here is closed ON PAPER.
"""
import json

from polariNoCode.analysis_calls import read_only

DEFAULT_CHAIN = 'economic-loop-first-wheel'
ALWAYS = ('natural', 'knowledge')                 # origins that need no maker
RANK = {'machine': 3, 'part': 2, 'material': 1}   # on a tie rather get a machine than scrap
NOTE = 'on paper only: no quantities, losses, grades or readiness'


def _table(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _load(manager, chain, suppose=False):
    """-> ({resource: {label, kind, origin, ways: [[{resources that would do}, ...], ...]}}, None) or (None, why)"""
    chain = chain or DEFAULT_CHAIN
    row = next((r for r in _table(manager, 'SupplyChainDefinition') if r.name == chain), None)
    if row is None:
        return None, "no SupplyChainDefinition named '%s'" % chain
    nodes, things = {r.name: r for r in _table(manager, 'SupplyNode')}, {}
    named = set()
    names = json.loads(row.node_names_json or '[]')
    missing = [n for n in names if n not in nodes]
    if missing or not names:
        return None, "chain '%s': %s" % (chain, 'SupplyNode rows missing: ' + ', '.join(missing[:5]) if missing
                                         else 'it has no rows')
    for name in names:
        ins = json.loads(nodes[name].inputs_json or '[]')
        needs = [frozenset(i.get('anyOf') or [i['resource']]) for i in ins]
        named.update(a for n in needs for a in n)
        for o in json.loads(nodes[name].outputs_json or '[]'):
            origin = o.get('origin')
            if not origin:
                return None, "row '%s' does not say where '%s' comes from (origin)" % (name, o.get('resource'))
            t = things.setdefault(o['resource'], dict(label=o.get('label') or o['resource'], kind=o.get('kind', ''),
                                                      origin=origin, ways=[]))
            if nodes[name].module != 'external-feedstock' and (suppose or not o.get('research_until')):
                t['ways'].append(needs)
    unknown = sorted(named - set(things))
    return (None, 'needs that no row names: ' + ', '.join(unknown)) if unknown else (things, None)


def _pick(things, text):
    """'a, b, @bought' -> (set of resources, None) or (None, why)"""
    out = set()
    for w in (text if isinstance(text, (list, tuple, set, frozenset)) else str(text or '').split(',')):
        w = str(w).strip()
        got = {k for k, t in things.items() if t['origin'] == w[1:]} if w.startswith('@') else {w} & set(things)
        if w and not got:
            return None, "'%s' is not in this chain" % w
        out |= got
    return out, None


def _open(manager, chain, held, excluded, suppose_research=''):
    things, why = _load(manager, chain, str(suppose_research).lower() in ('yes', 'true', '1'))
    if why:
        return None, None, None, {'ok': False, 'error': why}
    (h, w1), (x, w2) = _pick(things, held), _pick(things, excluded)
    if w1 or w2:
        return None, None, None, {'ok': False, 'error': w1 or w2}
    return things, h - x, x, None


def _there(things, held, excluded):
    return {k for k, t in things.items() if k not in excluded and (t['origin'] in ALWAYS or k in held)}


def _works(way, there):
    return all(n & there for n in way)


def _close(things, held, excluded, recycled=True):
    leaf = _there(things, held, excluded)
    sources = set(things) if recycled else {k for k, t in things.items() if t['origin'] != 'recycled'}
    # a need that only a recycled stream can meet is no source; recycled things themselves may still be made
    ways = {k: [w for w in t['ways'] if all(n & sources for n in w)] for k, t in things.items()}
    s = leaf | {k for k, t in things.items() if ways[k] and k not in excluded}
    while True:
        out = {k for k in s - leaf if not any(_works(w, s) for w in ways[k])}
        if not out:
            return s
        s -= out


def _made(things, excluded=()):
    return [k for k, t in things.items() if t['ways'] and k not in excluded]


@read_only
def loop_closure(manager, chain='', held='', excluded='', recycled_counts='yes', suppose_research='', **_):
    """analysis loop-closure"""
    things, h, x, err = _open(manager, chain, held, excluded, suppose_research)
    if err:
        return err
    s = _close(things, h, x, str(recycled_counts).lower() not in ('no', 'false', '0'))
    made = _made(things, x)
    lacks = {k: [sorted(' or '.join(sorted(n)) for n in w if not n & s) for w in things[k]['ways']]
             for k in made if k not in s}
    return {'ok': True, 'chain': chain or DEFAULT_CHAIN, 'inside': [k for k in things if k in s], 'insideCount': len(s),
            'makeable': len(made), 'makeableInside': sum(k in s for k in made), 'outsideLacks': lacks, 'note': NOTE}


@read_only
def loop_start_order(manager, chain='', held='', excluded='', suppose_research='', **_):
    """analysis loop-start-order"""
    things, h, x, err = _open(manager, chain, held, excluded, suppose_research)
    if err:
        return err
    inside = _close(things, h, x)
    order = [k for k in things if k in inside]

    def grow(has):
        while True:
            new = {k for k in inside - has if any(_works(w, has) for w in things[k]['ways'])}
            if not new:
                return has
            has = has | new
    has, once = grow(_there(things, h, x)), []
    while len(has) < len(inside):
        best = None
        for k in order:
            if k not in has:
                g = grow(has | {k})
                key = (len(g), RANK.get(things[k]['kind'], 0))
                if best is None or key > best[0]:
                    best = (key, k, g)
        once.append({'resource': best[1], 'label': things[best[1]]['label'], 'unlocks': len(best[2]) - len(has)})
        has = best[2]
    return {'ok': True, 'chain': chain or DEFAULT_CHAIN, 'insideCount': len(inside), 'getOnce': once,
            'note': NOTE + '; one good order, found step by step, not proven the shortest'}


@read_only
def loop_lasting_imports(manager, chain='', held='', excluded='', strike_first='', suppose_research='', **_):
    """analysis loop-lasting-imports"""
    things, h, x, err = _open(manager, chain, held, excluded, suppose_research)
    if err:
        return err
    first = [w.strip() for w in str(strike_first or '').split(',') if w.strip()]
    _, why = _pick(things, first)
    if why:
        return {'ok': False, 'error': why}
    made = _made(things, x)

    def count(extra):
        s = _close(things, h | set(extra), x)
        return sum(k in s for k in made)
    need = sorted((k for k, t in things.items() if t['origin'] == 'bought' and k not in h | x),
                  key=lambda k: first.index(k) if k in first else len(first))
    most = count(need)
    for k in list(need):
        rest = [n for n in need if n != k]
        if count(rest) == most:
            need = rest
    rows = [{'resource': k, 'label': things[k]['label'], 'holds': most - count([n for n in need if n != k])} for k in need]
    return {'ok': True, 'chain': chain or DEFAULT_CHAIN, 'makeable': len(made), 'makeableInside': most,
            'imports': sorted(rows, key=lambda r: -r['holds']), 'note': NOTE}


@read_only
def loop_top_up(manager, chain='', held='', excluded='', suppose_research='', **_):
    """analysis loop-top-up"""
    things, h, x, err = _open(manager, chain, held, excluded, suppose_research)
    if err:
        return err
    a, b = _close(things, h, x), _close(things, h, x, recycled=False)
    gone = [k for k in things if k in a - b]
    # the cause: with all else granted, every way of its own still asks for a recycled stream
    direct = [k for k in gone if all(not _works(w, a) or any(all(things[r]['origin'] == 'recycled' for r in n) for n in w)
                                     for w in things[k]['ways'])]
    return {'ok': True, 'chain': chain or DEFAULT_CHAIN, 'needFreshSource': direct,
            'fallWithThem': [k for k in gone if k not in direct],
            'note': NOTE + '; recycling loses some every round, so these run down without a fresh source'}


@read_only
def loop_sources(manager, chain='', resource='', **_):
    """analysis loop-sources"""
    things, why = _load(manager, chain, True)
    if why:
        return {'ok': False, 'error': why}
    if resource and resource not in things:
        return {'ok': False, 'error': "'%s' is not in this chain" % resource}
    row = next(r for r in _table(manager, 'SupplyChainDefinition') if r.name == (chain or DEFAULT_CHAIN))
    names, out = set(json.loads(row.node_names_json)), {}
    for n in _table(manager, 'SupplyNode'):
        for o in json.loads(n.outputs_json or '[]') if n.name in names else []:
            if o.get('sources') and resource in ('', o['resource']):
                out[o['resource']] = dict(label=o['label'], research_until=o.get('research_until'), sources=o['sources'])
    found = {s['id']: s for t in out.values() for s in t['sources']}
    legal = {}
    for s in found.values():
        legal[s['legal']] = legal.get(s['legal'], 0) + 1
    return {'ok': True, 'chain': chain or DEFAULT_CHAIN, 'things': out, 'findingCount': len(found), 'byLegalStatus': legal,
            'patents': sorted({p for s in found.values() for p in s['patents']}),
            'note': 'US dates only; expiry of one patent does not clear later ones; a patent is a reference, not a design'}
