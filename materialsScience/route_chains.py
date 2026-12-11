"""
@cross-cutting
@module materialsScience.route_chains

mfr-5: a MaterialRoute as an ordered chain of steps, the refine steps naming RefinementProcess rows (mfr-4). The chain
check reads the rows - it stores nothing - and reports:

  - findings: a step stage outside ROUTE_STAGES, a refine step without a process, a process or alternative that is not
    a row, a refine step that neither takes an earlier step's product nor feeds a later step (a chain break), a final
    product outside the candidate's family;
  - unchecked: links that rest on free-text refs no row backs, a candidate without a family, a final product not yet
    placed in the family tree;
  - the route's roll-up for the scorecard (mfr-6): weakest maturity, hottest known temperature, energy summed only when
    every refine step has a cited figure (unknown never becomes zero), the worst byproduct closure (D-mfr-9), the
    products and by-products with their roles (D-orl-31), the implementations and machine licences per process, and
    every carried warning (D-ose-3).

Optional steps (a remelt when direct reuse fails) are checked like the rest but do not set the final product.
Both analyses are read-only (`@read_only`), so their solutions run lease-free.
"""
import json

from materialsScience import material_families as mf
from materialsScience import refinement_processes as rp
from polariNoCode.analysis_calls import read_only

ROUTE_STAGES = ('sort', 'reuse', 'refine', 'buy', 'fabricate', 'qualify')
#: weakest first; commercial-only is not a rung - a route that needs it is not local at that step
MATURITY_ORDER = ('concept', 'lab', 'pilot', 'production')
CLOSURE_ORDER = ('fails', 'undeclared', 'fails-accepted-with-warning', 'closed', 'no-by-products')


def steps(route):
    v = rp._js(mf._g(route, 'steps_json', '[]'), [])
    return v if isinstance(v, list) else None


def _ref_key(manager, it):
    """One comparable key per endpoint: a feedstock counts as its core material; a material as its core name;
    free text as itself (equal text is a link the row author wrote, nothing more)."""
    ref, kind = it.get('ref'), it.get('kind') or 'text'
    if kind == 'feedstock':
        fs = rp._by_name(manager, 'MaterialFeedstock').get(ref)
        base = mf._g(fs, 'material_name') if fs is not None else ''
        return ('material', mf._core_name(manager, base) or base or ref.split('@')[0]), True
    if kind == 'material':
        return ('material', mf._core_name(manager, ref) or ref), True
    return ('text', ref), False


def _products(proc):
    return [o for o in (rp._js(mf._g(proc, 'outputs_json', '[]'), []) or []) if o.get('role') == 'product']


def _inputs(proc):
    return [i for i in (rp._js(mf._g(proc, 'inputs_json', '[]'), []) or []) if i.get('role') in ('feed', 'reagent')]


def check_route(manager, route):
    g = lambda k, d='': mf._g(route, k, d)  # noqa: E731
    name = g('name')
    st = steps(route)
    findings, unchecked = [], []
    out = {'route': name, 'candidate': g('candidate_ref'), 'origin': g('origin'), 'findings': findings,
           'unchecked': unchecked}
    if st is None:
        findings.append('steps_json is not a JSON list')
        return out
    if not st:
        out['status'] = 'not-yet-chained'
        unchecked.append('no steps: the route is still outline text')
        return out
    procs = rp._by_name(manager, 'RefinementProcess')
    impls = mf._rows(manager, 'RefinementImplementation')
    chain = []                                  # [(step index, step, process row)]
    for n, s in enumerate(st):
        stage = s.get('stage')
        if stage not in ROUTE_STAGES:
            findings.append('step %d: stage %r is not one of %s' % (n, stage, ', '.join(ROUTE_STAGES)))
            continue
        if stage == 'buy' and s.get('feedstock'):
            if s['feedstock'] not in rp._by_name(manager, 'MaterialFeedstock'):
                findings.append('step %d: bought feedstock %r is not a MaterialFeedstock row' % (n, s['feedstock']))
        if stage != 'refine':
            if s.get('process'):
                findings.append('step %d: a %s step names a process (only refine steps do)' % (n, stage))
            continue
        pn = s.get('process')
        if not pn:
            findings.append('step %d: refine step names no RefinementProcess' % n)
            continue
        for alt in s.get('alternatives') or []:
            if alt not in procs:
                findings.append('step %d: alternative %r is not a RefinementProcess row' % (n, alt))
        if pn not in procs:
            findings.append('step %d: process %r is not a RefinementProcess row' % (n, pn))
            continue
        chain.append((n, s, procs[pn]))

    # links: each refine step takes an earlier product (or bought feedstock), or feeds a later step
    bought = [(n, _ref_key(manager, {'ref': s['feedstock'], 'kind': 'feedstock'})[0])
              for n, s in enumerate(st) if s.get('stage') == 'buy' and s.get('feedstock')]
    prods = [(n, _ref_key(manager, o)[0]) for n, _s, p in chain for o in _products(p)] + bought
    links = []
    for k, (n, s, p) in enumerate(chain):
        if len(chain) == 1 and not bought:
            break
        ins = {_ref_key(manager, i)[0] for i in _inputs(p)}
        outs = {_ref_key(manager, o)[0] for o in _products(p)}
        takes = [key for m, key in prods if m < n and key in ins]
        later_ins = set()
        for n2, _s2, p2 in chain:
            if n2 > n:
                later_ins |= {_ref_key(manager, i)[0] for i in _inputs(p2)}
        feeds = sorted(outs & later_ins)
        if takes or feeds:
            via = sorted(set(takes) | set(feeds))
            links.append({'step': n, 'process': mf._g(p, 'name'), 'via': [v[1] for v in via]})
            if all(v[0] == 'text' for v in via):
                unchecked.append('step %d links by free text only (%s)' % (n, ', '.join(v[1] for v in via)))
        elif k > 0 or any(m > n for m, _ in prods):
            findings.append('step %d: %s takes no earlier product and feeds no later step (chain break)'
                            % (n, mf._g(p, 'name')))
    out['links'] = links
    for m, key in bought:
        if chain and not any(key in {_ref_key(manager, i)[0] for i in _inputs(p)} for n, _s, p in chain if n > m):
            unchecked.append('step %d: the bought feedstock feeds no refine step (used by fabrication only)' % m)

    # final product: the last non-optional refine step's product, placed under the candidate's family
    main = [c for c in chain if not c[1].get('optional')]
    final = _products(main[-1][2]) if main else []
    out['final_products'] = [o.get('ref') for o in final]
    cand = rp._by_name(manager, 'LocalizableMaterialCandidate').get(g('candidate_ref'))
    fam = mf._g(cand, 'family_ref') if cand is not None else ''
    if not chain:
        out['status'] = 'no-refinement'          # sorting, reuse, buying and fabrication only
    elif not fam:
        unchecked.append('candidate %r has no family_ref: final product not checked' % g('candidate_ref'))
    else:
        for o in final:
            key, checkable = _ref_key(manager, o)
            if not checkable:
                unchecked.append('final product %r is free text' % o.get('ref'))
                continue
            anc = mf.ancestors(manager, key[1])
            if fam == key[1] or fam in anc:
                continue
            if not anc:
                unchecked.append('final product %r is not placed in the family tree yet (family %r)' % (key[1], fam))
            else:
                findings.append('final product %r is not under the candidate family %r (ancestors %s)'
                                % (key[1], fam, anc))

    # roll-up for the scorecard (mfr-6)
    mats, temps, energy, missing_e, missing_t = [], [], 0.0, [], []
    closures, byproducts, warnings, tools = [], [], [], []
    for n, s, p in chain:
        pn = mf._g(p, 'name')
        mats.append(mf._g(p, 'maturity'))
        t, e = float(mf._g(p, 'temperature_c', 0) or 0), float(mf._g(p, 'energy_kwh_per_kg', 0) or 0)
        (temps.append(t) if t > 0 else missing_t.append(pn))
        if e > 0:
            energy += e
        else:
            missing_e.append(pn)
        status, by = rp.closure(p)
        closures.append(status)
        byproducts += [dict(b, process=pn) for b in by]
        if mf._g(p, 'warning'):
            warnings.append({'process': pn, 'warning': mf._g(p, 'warning')})
        its = [i for i in impls if mf._g(i, 'process_ref') == pn]
        tools.append({'process': pn, 'optional': bool(s.get('optional')), 'alternatives': s.get('alternatives') or [],
                      'implementations': [{'name': mf._g(i, 'name'), 'machine_kind': mf._g(i, 'machine_kind'),
                                           'machine': mf._g(i, 'machine_ref'), 'licence': mf._g(i, 'design_licence'),
                                           'warning': mf._g(i, 'warning')} for i in its]})
        for alt in s.get('alternatives') or []:
            if alt in procs and mf._g(procs[alt], 'warning'):
                warnings.append({'process': alt, 'alternative_of': pn, 'warning': mf._g(procs[alt], 'warning')})
    ranked = [m for m in mats if m in MATURITY_ORDER]
    out['rollup'] = {
        'refine_steps': len(chain),
        'maturity': (min(ranked, key=MATURITY_ORDER.index) if ranked else 'unknown')
        + (' (+ commercial-only step)' if 'commercial-only' in mats else ''),
        'max_temperature_c': max(temps) if temps and not missing_t else
        ({'known_max': max(temps), 'unknown_for': missing_t} if temps else 'unknown'),
        'energy_kwh_per_kg': round(energy, 3) if chain and not missing_e else
        ('unknown (uncited: %s)' % ', '.join(missing_e) if chain else 'n/a'),
        'closure': min(closures, key=CLOSURE_ORDER.index) if closures else 'n/a',
        'byproducts': byproducts,
        'tools': tools,
        'without_implementation': [t['process'] for t in tools if not t['implementations']],
    }
    if warnings:
        out['warnings'] = warnings
    out.setdefault('status', 'chained')
    return out


@read_only
def route_chain(manager, route='', candidate='', **_):
    """One route's chain check + roll-up; or every route (optionally one candidate's) as a summary."""
    routes = rp._by_name(manager, 'MaterialRoute')
    if route:
        if route not in routes:
            return {'ok': False, 'refusal': 'no MaterialRoute named %r' % route}
        return dict(ok=True, **check_route(manager, routes[route]))
    res = [check_route(manager, r) for n, r in sorted(routes.items())
           if not candidate or mf._g(r, 'candidate_ref') == candidate]
    if candidate and not res:
        return {'ok': False, 'refusal': 'no MaterialRoute for candidate %r' % candidate}
    return {'ok': True, 'routes': len(res),
            'summary': [{'route': r['route'], 'status': r.get('status'), 'findings': len(r['findings']),
                         'unchecked': len(r['unchecked']),
                         'maturity': (r.get('rollup') or {}).get('maturity'),
                         'closure': (r.get('rollup') or {}).get('closure')} for r in res],
            'with_findings': [{'route': r['route'], 'findings': r['findings']} for r in res if r['findings']]}


def chain_json(route_steps):
    return json.dumps(route_steps)
