"""
@module materialsScience.scorecard_route_terms

mfr-6: the scorecard terms read from the route chains (mfr-5) instead of being listed as not built.

  route-origins   which origins (raw / recycled / commercial-feedstock) have a route that makes the material.
                  'direct' = the route's last refine step makes the material; 'family' = a buy / reuse route (no
                  refine step) of a candidate whose family holds the material, kept apart and never counted as direct.
  tool-openness   per process on the direct routes: its implementations (machine kind, licence, warning) and the
                  processes with none. Not scored: the orl-5 openness score (licence + file completeness + maturity)
                  is not ruled, so the term lists what is held.
  process-conditions (proposed terms, plan §2): hottest known temperature, energy, reagents and byproduct closure
                  per direct route, from the chain roll-up. Shown, never scored: no temperature tier or energy band is
                  ruled yet. Unknown stays unknown.

Nothing here changes the score: the element terms still set it. A term with no route rows reads 'missing'.
"""
from materialsScience import material_families as mf
from materialsScience import refinement_processes as rp
from materialsScience import route_chains as rc

ORIGINS = ('raw', 'recycled', 'commercial-feedstock')


def _route_products(manager, route):
    """Core names the route MAKES: the products of its last refine step (optional or not) and of that step's
    alternatives. Intermediates (carbon steel on the way to electrical steel) are not what the route makes.
    None when the route has no refine step (buy / reuse only)."""
    procs = rp._by_name(manager, 'RefinementProcess')
    refine = [s for s in rc.steps(route) or [] if s.get('stage') == 'refine']
    if not refine:
        return None
    out = set()
    for pn in [refine[-1].get('process')] + list(refine[-1].get('alternatives') or []):
        p = procs.get(pn)
        for o in (rc._products(p) if p is not None else []):
            key, checkable = rc._ref_key(manager, o)
            if checkable:
                out.add(key[1])
    return out


def routes_for(manager, material):
    """(direct, family) MaterialRoute rows for a core material name."""
    anc = set(mf.ancestors(manager, material)) | {material}
    cands = rp._by_name(manager, 'LocalizableMaterialCandidate')
    direct, family = [], []
    for r in sorted(mf._rows(manager, 'MaterialRoute'), key=lambda x: mf._g(x, 'name')):
        made = _route_products(manager, r)
        if made is not None:
            if material in made:
                direct.append(r)
            continue                    # a chain that makes something else is not this material's route
        c = cands.get(mf._g(r, 'candidate_ref'))
        fam = mf._g(c, 'family_ref') if c is not None else ''
        if fam and fam in anc:
            family.append(r)
    return direct, family


def route_terms(manager, material):
    direct, family = routes_for(manager, material)
    terms = {}
    if not direct and not family:
        why = 'no MaterialRoute makes %s or serves its family' % material
        for t in ('route-origins', 'tool-openness', 'process-conditions'):
            terms[t] = {'status': 'missing', 'why': why}
        return terms
    by_origin = {o: [mf._g(r, 'name') for r in direct if mf._g(r, 'origin') == o] for o in ORIGINS}
    fam_origin = {o: [mf._g(r, 'name') for r in family if mf._g(r, 'origin') == o] for o in ORIGINS}
    terms['route-origins'] = {
        'status': 'held' if direct else 'family-only',
        'direct': by_origin, 'family': fam_origin,
        'origins_direct': [o for o in ORIGINS if by_origin[o]],
        'origins_family': [o for o in ORIGINS if fam_origin[o] and not by_origin[o]],
        'why': '' if direct else 'only family-level routes: no refine step names %s' % material,
        'scored': False}
    checks = [rc.check_route(manager, r) for r in direct]
    tools, without = {}, set()
    for c in checks:
        for t in (c.get('rollup') or {}).get('tools', []):
            tools.setdefault(t['process'], t['implementations'])
            if not t['implementations']:
                without.add(t['process'])
    terms['tool-openness'] = {
        'status': ('held' if tools and not without else 'partial' if tools else 'missing'),
        'processes': [{'process': p, 'implementations': i} for p, i in sorted(tools.items())],
        'without_implementation': sorted(without), 'scored': False,
        'why': 'orl-5 openness score not ruled: implementations and licences listed, not scored'}
    procs = rp._by_name(manager, 'RefinementProcess')
    conds = []
    for r, c in zip(direct, checks):
        ru = c.get('rollup') or {}
        reagents = sorted({i.get('ref') for s in rc.steps(r) or [] if s.get('stage') == 'refine'
                           for i in (rp._js(mf._g(procs.get(s.get('process')), 'inputs_json', '[]'), []) or []
                                     if s.get('process') in procs else [])
                           if i.get('role') == 'reagent'})
        conds.append({'route': c['route'], 'origin': c['origin'], 'maturity': ru.get('maturity'),
                      'max_temperature_c': ru.get('max_temperature_c'), 'energy_kwh_per_kg': ru.get('energy_kwh_per_kg'),
                      'reagents': reagents, 'closure': ru.get('closure'),
                      'warnings': [w['warning'][:80] + '...' for w in c.get('warnings', [])]})
    terms['process-conditions'] = {
        'status': 'held' if conds else 'missing', 'routes': conds, 'scored': False,
        'why': 'proposed terms (temperature tier, reagents, energy): shown, no bands ruled, never scored'}
    return terms
