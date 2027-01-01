"""
@module waste_conversion.custom.waste_checks

Read-only questions: what becomes of each waste, which machines that takes, whether anything harmful is left without a
use, and how much of what comes out of making one kilogram.
"""
import json

from polariNoCode.analysis_calls import read_only

from waste_conversion.custom.reactions import kg_per_kg, parse
from waste_conversion.objects.waste._shared import ROLES


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _ways(manager, waste):
    return sorted((c for c in _rows(manager, 'WasteConversion') if c.waste_ref == waste), key=lambda c: ROLES.index(c.role))


def _way(c):
    return dict(conversion=c.name, role=c.role, product=c.product_ref, title=c.product_title, state=c.state,
                machines=json.loads(c.machines_json or '[]'), also_needs=json.loads(c.also_needs_json or '[]'),
                leaves=json.loads(c.leaves_json or '[]'), conditions=c.conditions, gap=c.gap)


@read_only
def waste_uses(manager, waste='', **_):
    """analysis waste-uses: one waste material, where it comes from and every way to use it, best first"""
    w = next((x for x in _rows(manager, 'WasteMaterial') if x.name == waste), None)
    if w is None:
        return {'ok': False, 'error': "no WasteMaterial named '%s'" % waste}
    return {'ok': True, 'waste': w.name, 'title': w.title, 'harmful': bool(w.harmful), 'harm': json.loads(w.harm_if_leaked),
            'leakRule': w.leak_rule, 'from': [s.maker_ref for s in _rows(manager, 'WasteSource') if s.waste_ref == waste],
            'uses': [_way(c) for c in _ways(manager, waste)]}


@read_only
def waste_closure(manager, state='documented', **_):
    """analysis waste-closure: follows each harmful waste through its conversions. closed = some way ends only in products;
    state is the least a conversion must be ('idea' counts all)."""
    rank = ('idea', 'documented', 'calculated', 'shown')
    if state not in rank:
        return {'ok': False, 'error': "state '%s' is not one of %s" % (state, ', '.join(rank))}
    mats = {w.name: w for w in _rows(manager, 'WasteMaterial')}
    done = {n for n, w in mats.items() if not w.must_convert}
    how = {}
    grown = True
    while grown:                                    # a way counts once everything it leaves is itself dealt with: no circles
        grown = False
        for n in mats:
            if n in done:
                continue
            for c in _ways(manager, n):
                if rank.index(c.state) >= rank.index(state) and all(x in done for x in json.loads(c.leaves_json or '[]')):
                    done.add(n)
                    how[n] = c.name
                    grown = True
                    break
    sources = {}
    for s in _rows(manager, 'WasteSource'):
        sources.setdefault(s.waste_ref, []).append(s.maker_ref)
    opened = {n: dict(title=mats[n].title, harm=json.loads(mats[n].harm_if_leaked), makers=sources.get(n, []),
                      ideas=[c.name for c in _ways(manager, n)]) for n in mats if n not in done}
    return {'ok': True, 'state': state, 'mustConvert': sum(bool(w.must_convert) for w in mats.values()), 'closed': how,
            'open': opened, 'allClosed': not opened}


@read_only
def waste_plan(manager, maker='', kg=1.0, recycle=0.0, **_):
    """analysis waste-plan: kg of each waste from making kg of maker, and what the preferred ways make of it, at full
    conversion (the most possible). recycle = share of the carbon dioxide from nanotube growth sent through hot charcoal and
    back to carbon monoxide, 0 to below 1."""
    kg, recycle = float(kg), float(recycle)
    if kg <= 0 or not 0 <= recycle < 1:
        return {'ok': False, 'error': 'kg must be above 0 and recycle from 0 to below 1'}
    src = [s for s in _rows(manager, 'WasteSource') if s.maker_ref == maker]
    if not src:
        return {'ok': False, 'error': "no WasteSource for '%s'" % maker}
    steps, products, feeds, machines, unknown = [], {}, {}, [], []
    queue = []
    for s in src:
        if not s.reaction:
            unknown.append(dict(waste=s.waste_ref, why='amount not known'))
            continue
        queue.append((s.waste_ref, s.waste_formula, kg * kg_per_kg(s.reaction, s.waste_formula, s.product_formula), 0))
    while queue:
        waste, formula, amount, depth = queue.pop(0)
        ways = [c for c in _ways(manager, waste) if c.reaction]
        if not ways or depth > 6:
            unknown.append(dict(waste=waste, kg=amount, why='no way with a reaction'))
            continue
        c = ways[0]
        if waste == 'co-rich' and c.waste_formula == 'CO':
            amount /= (1 - recycle)                 # geometric series: each round returns the share as the same amount of CO
            if recycle:
                feeds['C (charcoal)'] = feeds.get('C (charcoal)', 0) + recycle * amount * kg_per_kg('CO2 + C -> 2 CO', 'C', 'CO')
        left, right = parse(c.reaction)
        out = {f: amount * kg_per_kg(c.reaction, f, c.waste_formula) for f in right}
        for f in left:
            if f != c.waste_formula:
                feeds[f] = feeds.get(f, 0) + amount * kg_per_kg(c.reaction, f, c.waste_formula)
        products[c.product_ref] = products.get(c.product_ref, 0) + out[c.product_formula]
        machines += [x for x in json.loads(c.machines_json) if x not in machines]
        steps.append(dict(waste=waste, kg=amount, conversion=c.name, state=c.state, makes={k: round(v, 4) for k, v in out.items()}))
        for nxt in json.loads(c.leaves_json or '[]'):
            f = next(w.formula for w in _rows(manager, 'WasteMaterial') if w.name == nxt)
            if f in out:
                queue.append((nxt, f, out[f] * ((1 - recycle) if waste == 'co-rich' else 1), depth + 1))
            else:
                unknown.append(dict(waste=nxt, why='amount not known'))
    return {'ok': True, 'maker': maker, 'kg': kg, 'recycle': recycle, 'steps': steps, 'products': products, 'feeds': feeds,
            'machines': machines, 'unknown': unknown, 'basis': 'balanced equations at full conversion: upper limits, no yields'}
