"""
@module product_safety.custom.safety_checks

Read-only questions: may this product be used without cancer or breathing risk, and what must a machine keep people away
from while making it. Not medical or legal advice; 'passes' means no row speaks against it.
"""
import json

from polariNoCode.analysis_calls import read_only

ORDER = ('change', 'factory only', 'lock and test', 'seal and test', 'passes')


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _verdict(h, agent):
    if h.held == 'none' or not agent.avoid:
        return 'passes'
    if h.held == 'sealed':
        return 'passes' if h.proven else 'seal and test'
    if h.held == 'factory':
        return 'factory only'
    if h.held == 'locked':
        return 'passes' if h.proven else 'lock and test'
    return 'change'


@read_only
def product_screen(manager, product='', **_):
    """analysis product-safety-screen: product = one product_ref, '' = all. change = as designed now it must not be used;
    factory only = an intermediate that never leaves closed machines; lock and test = only once a wear test shows that no harmful part comes free; seal and test = only with the harmful part shut in and a release test; passes = nothing known against it."""
    agents, out = {a.name: a for a in _rows(manager, 'HazardAgent')}, {}
    for h in _rows(manager, 'ProductHazard'):
        if product and h.product_ref != product:
            continue
        a = agents.get(h.agent_ref)
        if a is None:
            return {'ok': False, 'error': "'%s' names unknown agent '%s'" % (h.name, h.agent_ref)}
        out.setdefault(h.product_ref, []).append(dict(agent=a.title, iarc=a.iarc_group or 'not listed', lung=bool(a.lung_hazard),
                                                      held=h.held, paths=json.loads(h.paths_json or '[]'), change=h.change,
                                                      verdict=_verdict(h, a)))
    if product and not out:
        return {'ok': True, 'product': product, 'verdict': 'not screened', 'note': 'no rows: nobody has looked, which is not a pass'}
    res = {p: dict(verdict=min((r['verdict'] for r in rows), key=ORDER.index), agents=rows) for p, rows in out.items()}
    return {'ok': True, 'products': res, 'count': {v: sum(r['verdict'] == v for r in res.values()) for v in ORDER}}


@read_only
def not_screened(manager, chain='economic-loop-round-3', **_):
    """analysis product-safety-missing: things people would use (parts, products, goods) without any row"""
    row = next((r for r in _rows(manager, 'SupplyChainDefinition') if r.name == chain), None)
    if row is None:
        return {'ok': False, 'error': "no SupplyChainDefinition named '%s'" % chain}
    names, have, miss = set(json.loads(row.node_names_json or '[]')), {h.product_ref for h in _rows(manager, 'ProductHazard')}, {}
    for n in _rows(manager, 'SupplyNode'):
        if n.name in names and n.module != 'external-feedstock':
            for o in json.loads(n.outputs_json or '[]'):
                if '%s:%s' % (chain, o['resource']) not in have:
                    miss[o['resource']] = o.get('label') or o['resource']
    return {'ok': True, 'chain': chain, 'missing': miss, 'count': len(miss)}


@read_only
def making_hazards(manager, maker='', **_):
    """analysis making-hazards: what making something sets free, and how people are kept away"""
    agents = {a.name: a for a in _rows(manager, 'HazardAgent')}
    rows = [dict(maker=m.maker_ref, step=m.step, agent=agents[m.agent_ref].title, iarc=agents[m.agent_ref].iarc_group or 'not listed',
                 control=m.control, byHand=m.by_hand) for m in _rows(manager, 'MakingHazard') if not maker or m.maker_ref == maker]
    return {'ok': True, 'rows': rows, 'open': [r for r in rows if r['control'] == 'open']}
