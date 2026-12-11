"""
@cross-cutting
@module materialsScience.localizability_scorecard

The material localizability scorecard (Dustin 2026-12-10: "we should have a Scorecard system for Material
Localizability"; arc orl, score shape D-orl-5: a profile of terms, the weakest link, and an optional weighted composite
whose weights live in an editable LocalizabilityWeights row).

  element_card(manager, symbol)          the element terms: crustal abundance and geographic concentration, each
                                         scored 0..1, their weighted composite, and the element's tier
                                         (ruled, or derived from the 30 ppm cutoff, D-orl-25)
  material_scorecard(manager, material)  every scorecard term for one material: element availability (weakest
                                         element + mass-weighted mean), the localizable-anywhere gate (D-orl-30),
                                         the route terms read from the route chains (mfr-6: origins, tool openness,
                                         process conditions; shown, not scored), and the terms not built yet (local
                                         makeability, end of life), named as missing and never scored as zero
  scorecards(manager, tag)               the material cards side by side, ranked

All three are pure reads (read_only), so their solutions run without the single-writer lease. The grade follows material
coverage: `valid` / `provisional` (any missing term, prior or derived value) / `invalid` (no composition held).
"""
import json
import math

from materialsScience import material_view as mv
from materialsScience.element_sourcing import tier as element_tier
from polariNoCode.analysis_calls import read_only

#: scorecard terms planned in arc orl but not built yet: shown as missing, never scored (no silent zeros)
PENDING_TERMS = {
    'local-makeability': 'feasibility scenario + buy-origin tier per user profile (orl-6)',
    'end-of-life': 'recyclable / decomposable, derived from EndOfLife rows (orl-3c)',
}


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values())


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _knob(manager, name='default'):
    w = next((x for x in _rows(manager, 'LocalizabilityWeights') if _g(x, 'name') == name), None)
    if w is None:
        return None
    return {'name': name, 'weights': json.loads(_g(w, 'weights_json', '{}') or '{}'),
            'params': json.loads(_g(w, 'params_json', '{}') or '{}'),
            'status': json.loads(_g(w, 'status_json', '{}') or '{}')}


def _metric(manager, symbol, kind):
    return next((m for m in _rows(manager, 'ElementAvailabilityMetric')
                 if _g(m, 'symbol') == symbol and _g(m, 'kind') == kind), None)


def abundance_score(ppm, params):
    """log scale in two pieces: floor_ppm -> 0, the ruled pseudo-abundant cutoff -> 0.5, saturate_ppm -> 1."""
    floor, cut, sat = (float(params.get(k)) for k in ('floor_ppm', 'pseudo_abundant_max_ppm', 'saturate_ppm'))
    if ppm <= floor:
        return 0.0
    if ppm >= sat:
        return 1.0
    if ppm <= cut:
        return 0.5 * math.log10(ppm / floor) / math.log10(cut / floor)
    return 0.5 + 0.5 * math.log10(ppm / cut) / math.log10(sat / cut)


@read_only
def element_card(manager, symbol='', knob='default', **_):
    """One element's availability terms, composite and tier."""
    k = _knob(manager, knob)
    if k is None:
        return {'ok': False, 'refusal': 'no LocalizabilityWeights row named %r' % knob}
    terms, missing = {}, []
    a = _metric(manager, symbol, 'crustal-abundance')
    if a is not None:
        ppm = float(_g(a, 'value'))
        terms['crustal-abundance'] = {'value': ppm, 'unit': 'ppm', 'score': round(abundance_score(ppm, k['params']), 3),
                                      'source': _g(a, 'edition'), 'year': _g(a, 'year'), 'source_url': _g(a, 'source_url')}
    else:
        missing.append('crustal-abundance')
    c = _metric(manager, symbol, 'geographic-concentration')
    if c is not None:
        hhi = float(_g(c, 'value'))
        terms['geographic-concentration'] = {'value': hhi, 'unit': 'HHI', 'score': round(1.0 - hhi, 3),
                                             'reservoir': _g(c, 'reservoir'), 'source': _g(c, 'edition'),
                                             'year': _g(c, 'year'), 'source_url': _g(c, 'source_url')}
    else:
        missing.append('geographic-concentration')
    held = {t: k['weights'].get(t, 0.0) for t in terms}
    wsum = sum(held.values())
    composite = round(sum(terms[t]['score'] * w for t, w in held.items()) / wsum, 3) if wsum else None
    t = element_tier(manager, symbol)
    return {'ok': True, 'symbol': symbol, 'terms': terms, 'missing': missing, 'composite': composite,
            'composite_note': ('composite over %s only (%s missing; weights renormalised)' % (', '.join(terms), ', '.join(missing))
                               if missing and terms else ''),
            'tier': t, 'grade': 'invalid' if not terms else ('provisional' if missing else 'valid'),
            'weights': {t: (k['weights'].get(t), k['status'].get(t, 'proposed')) for t in ('crustal-abundance',
                                                                                           'geographic-concentration')}}


def _composition(manager, material):
    """{element: (low, high, basis)} from the material's massFraction values (composition section)."""
    v = mv.view(manager, material, sections=['composition'])
    if not v.get('ok'):
        return {}
    out = {}
    for cond in ('',):
        for key, val in (v['sections'].get('composition', {}).get(cond, {}).get('values', {}) or {}).items():
            if key.startswith('massFraction:'):
                lo, hi = val.get('low', val.get('value')), val.get('high', val.get('value'))
                out[key.split(':', 1)[1]] = (float(lo), float(hi), val.get('basis', ''), bool(val.get('is_prior')))
    return out


@read_only
def material_scorecard(manager, material='', knob='default', **_):
    """Every scorecard term for one material, with the weakest link and the grade."""
    core = mv.resolve(manager, material)
    if core is None:
        return {'ok': False, 'refusal': 'no core material named %r' % material}
    name = _g(core, 'name')
    k = _knob(manager, knob)
    if k is None:
        return {'ok': False, 'refusal': 'no LocalizabilityWeights row named %r' % knob}
    comp = _composition(manager, name)
    terms = {}
    if not comp:
        terms['element-availability'] = {'status': 'missing', 'why': 'no composition (massFraction) held for %s' % name}
    else:
        floor = float(k['params'].get('min_mass_pct_counted', 0.0))
        cards = {}
        for el, (lo, hi, basis, prior) in sorted(comp.items(), key=lambda x: -x[1][1]):
            if hi < floor:
                continue
            c = element_card(manager, el, knob)
            cards[el] = {'mass_pct': [lo, hi], 'composition_basis': 'prior' if prior else basis,
                         'composite': c['composite'], 'tier': (c['tier'] or {}).get('tier'),
                         'tier_how': (c['tier'] or {}).get('how'), 'missing': c['missing']}
        # an optional too-rare element (window from 0) is avoided by buying a heat without it: the policy gate flags it as
        # conditional, and the score is computed as for that heat
        avoidable = {e for e, c in cards.items() if c['tier'] == 'too-rare-to-use' and c['mass_pct'][0] == 0}
        scored = {e: c for e, c in cards.items() if c['composite'] is not None and e not in avoidable}
        weakest = min(scored, key=lambda e: scored[e]['composite']) if scored else None
        mass = sum((c['mass_pct'][0] + c['mass_pct'][1]) / 2 for c in scored.values())
        mean = (round(sum(c['composite'] * (c['mass_pct'][0] + c['mass_pct'][1]) / 2 for c in scored.values()) / mass, 3)
                if mass else None)
        agg = k['params'].get('element_aggregate', 'weakest')
        terms['element-availability'] = {
            'status': 'held', 'elements': cards, 'weakest_element': weakest,
            'weakest': cards[weakest]['composite'] if weakest else None, 'mass_weighted': mean,
            'score': (cards[weakest]['composite'] if weakest else None) if agg == 'weakest' else mean, 'aggregate': agg}
        rare = sorted(e for e, c in cards.items() if c['tier'] == 'too-rare-to-use')
        required = [e for e in rare if cards[e]['mass_pct'][0] > 0]          # optional (window from 0) = avoidable
        pseudo = sorted(e for e, c in cards.items() if c['tier'] in ('pseudo-abundant', 'rare'))
        # D-orl-30: the gate is the LOCALIZABLE-ANYWHERE criterion only. A material that misses it is still usable
        # (commercial, recycled, or from a locality with its own deposit: a partly localized business)
        gate = 'not-anywhere' if required else ('conditional' if rare else 'passes')
        terms['element-policy'] = {
            'status': 'held', 'gate': gate, 'scope': 'localizable-anywhere', 'too_rare_to_use': rare,
            'pseudo_abundant': pseudo,
            'usable_via': (['commercial', 'recycled', 'locality exception (own deposit)'] if (required or pseudo) else []),
            'route_focus': ('recycling + commercial routes for %s (pseudo-abundant / rare, D-orl-22)' % ', '.join(pseudo)) if pseudo else '',
            'why': ('holds %s: not localizable anywhere (D-orl-24); still usable commercially, recycled, or where a '
                    'locality has its own deposit (D-orl-30)' % ', '.join(required)) if required else
                   ('%s is optional in this grade: qualifies only from a heat without it (D-orl-24)' % ', '.join(rare)
                    if rare else '')}
    # mfr-6: route-origins, tool-openness and the proposed process terms come from the route chains (shown, not scored)
    from materialsScience.scorecard_route_terms import route_terms
    terms.update(route_terms(manager, name))
    for t, why in PENDING_TERMS.items():
        terms[t] = {'status': 'not-built', 'why': why}
    ea = terms['element-availability']
    gate = terms.get('element-policy', {}).get('gate')
    score = 0.0 if gate == 'not-anywhere' else ea.get('score')
    weakest_link = (terms['element-policy']['why'] if gate in ('not-anywhere', 'conditional') else
                    ('%s (%s)' % (ea['weakest_element'], ea['elements'][ea['weakest_element']]['tier'])
                     if ea.get('weakest_element') else ea.get('why', '')))
    soft = ea.get('status') == 'held' and any(c['composition_basis'] in ('prior', 'derived') or c['missing']
                                              for c in ea['elements'].values())
    grade = 'invalid' if ea.get('status') != 'held' else 'provisional'      # pending terms keep every card provisional
    return {'ok': True, 'material': name, 'score': score, 'scope': 'localizable-anywhere',
            'availability_score': ea.get('score'),     # element availability without the anywhere gate (partly commercial ok)
            'score_note': ('element terms set the score; route terms (mfr-6) are shown unscored; %s not built'
                           % ', '.join(PENDING_TERMS)), 'weakest_link': weakest_link,
            'grade': grade, 'grade_why': ['terms not built: ' + ', '.join(PENDING_TERMS)] +
                                         (['composition holds priors or derived values'] if soft else []) +
                                         (['element terms missing for some elements (e.g. geographic concentration)']
                                          if ea.get('status') == 'held' and any(c['missing'] for c in ea['elements'].values())
                                          else []),
            'terms': terms, 'knob': k['name']}


@read_only
def scorecards(manager, tag='', knob='default', **_):
    """The material scorecards side by side: gate first, then score (highest first); materials with no composition last."""
    cards = []
    for m in sorted(_rows(manager, 'MaterialsScienceMaterial'), key=lambda r: _g(r, 'name')):
        if tag and tag not in json.loads(_g(m, 'tags_json', '[]') or '[]'):
            continue
        c = material_scorecard(manager, _g(m, 'name'), knob)
        if c.get('ok'):
            cards.append({'material': c['material'], 'score': c['score'], 'grade': c['grade'],
                          'gate': c['terms'].get('element-policy', {}).get('gate', ''), 'availability_score': c['availability_score'],
                          'weakest_link': c['weakest_link'],
                          'route_origins': c['terms'].get('route-origins', {}).get('origins_direct', [])})
    cards.sort(key=lambda c: (c['score'] is None, c['gate'] == 'not-anywhere', -(c['score'] or 0)))
    return {'ok': True, 'tag': tag, 'cards': cards, 'count': len(cards)}
