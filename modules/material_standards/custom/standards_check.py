"""
@module material_standards.custom.standards_check

Checks a material against the material-use standards that apply where it will be used (arc msd). These are pure reads
over `manager.objectTables`, declared read_only, so their solutions run without the single-writer lease.

  check_material(manager, material, context, use_conditions)   every applicable requirement -> a verdict, plus an overall
  candidates(manager, context, tag, use_conditions)             materials ranked by overall verdict for a context
  check_assignment(manager, assignment)                         a part's MaterialUseAssignment, checked now

A verdict is derived, never stored. The overall verdict is the worst one (VERDICTS order). "no-requirements" means no
seeded requirement covers this material in this context. It does NOT mean the material is allowed.
"""
from materialsScience import material_view as mv
from material_standards.objects.standard._shared import ANY_USE, VERDICTS, loads
from polariNoCode.analysis_calls import read_only


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values())


def _g(row, key, default=''):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _by_name(manager, cls):
    return {_g(r, 'name'): r for r in _rows(manager, cls)}


def split_contexts(context):
    return [c.strip() for c in (context or '').split('+') if c.strip()]


def context_closure(manager, context):
    """The context plus every broader context it implies (transitively). Several contexts join with '+'
    (e.g. 'food-zone+localizable-anywhere': a food-zone part that must also be localizable anywhere, D-orl-30)."""
    ctx = _by_name(manager, 'MaterialUseContext')
    seen, todo = [], split_contexts(context)
    while todo:
        c = todo.pop(0)
        if c in seen:
            continue
        seen.append(c)
        todo += [i for i in loads(_g(ctx.get(c, {}), 'implies_json', '[]'), []) if i not in seen]
    if ANY_USE in ctx and ANY_USE not in seen:          # internal policy applies wherever a material is used
        seen.append(ANY_USE)
    return seen


def _material(manager, ref):
    """(core row, feedstock row or None) for a core name, alias, module option row or MaterialFeedstock name."""
    feed = _by_name(manager, 'MaterialFeedstock').get(ref)
    core = mv.resolve(manager, _g(feed, 'material_name') if feed is not None else ref)
    return core, feed


def _holds(manager, core, element):
    try:
        return mv.value(manager, _g(core, 'name'), 'massFraction', direction=element) is not None
    except KeyError:
        return False


def _applies(req, core, manager=None):
    a = loads(_g(req, 'applies_json', '{}'), {})
    if a.get('holding') and not any(_holds(manager, core, e) for e in a['holding']):
        return False                                   # only materials that hold a value for the element
    name = _g(core, 'name')
    aliases = set(loads(_g(core, 'aliases_json', '[]'), []))
    tags = set(loads(_g(core, 'tags_json', '[]'), []))
    if a.get('all'):
        return True
    return (name in a.get('materials', []) or bool(aliases & set(a.get('materials', [])))
            or bool(tags & set(a.get('tags', []))) or _g(core, 'category') in a.get('categories', []))


def _edition(manager, ref):
    e = _by_name(manager, 'MaterialUseStandardEdition').get(ref)
    if e is None:
        return {'edition': ref, 'missing': True}
    s = _by_name(manager, 'MaterialUseStandard').get(_g(e, 'standard_ref'), {})
    return {'edition': ref, 'designation': _g(s, 'designation'), 'printed': _g(e, 'edition'), 'year': _g(e, 'year', 0),
            'status': _g(e, 'status'), 'read_status': _g(e, 'read_status'), 'source_url': _g(e, 'source_url')}


def _range(v):
    if v is None:
        return None
    if v.get('low') is not None and v.get('high') is not None:      # a range (material_view adds a midpoint 'value')
        return float(v['low']), float(v['high'])
    if v.get('value') is not None:
        return float(v['value']), float(v['value'])
    return None


def _limit_verdict(lohi, limit, minimum):
    lo, hi = lohi
    if minimum:
        return 'meets' if lo >= limit else ('fails' if hi < limit else 'not-guaranteed')
    return 'meets' if hi <= limit else ('fails' if lo > limit else 'not-guaranteed')


def _verdict(manager, req, core, feed, use):
    kind, target, limit = _g(req, 'check_kind'), _g(req, 'target'), float(_g(req, 'limit', 0.0) or 0.0)
    name = _g(core, 'name')
    if kind in ('composition-min', 'composition-max', 'property-min', 'property-max'):
        key, direction = ('massFraction', target) if kind.startswith('composition') else (target, '')
        try:
            lohi = _range(mv.value(manager, name, key, direction=direction))
        except KeyError as e:
            return 'unknown', str(e)
        if lohi is None:
            return 'unknown', '%s holds no %s%s value' % (name, key, ':' + direction if direction else '')
        what = '%s %s%s is %g..%g %s' % (name, key, ':' + direction if direction else '', lohi[0], lohi[1], _g(req, 'unit'))
        return _limit_verdict(lohi, limit, kind.endswith('-min')), what
    if kind in ('use-max', 'use-min'):
        u = use.get(target)
        if u is None:
            return 'unknown', 'state the use condition %r to check this' % target
        return _limit_verdict((float(u), float(u)), limit, kind == 'use-min'), 'stated %s = %g' % (target, float(u))
    if kind == 'declaration':
        subjects = {name, _g(feed, 'name') if feed is not None else None} - {None, ''}
        ev = [e for e in _rows(manager, 'MaterialUseEvidence')
              if _g(e, 'requirement_ref') == _g(req, 'name') and _g(e, 'subject_ref') in subjects]
        if ev:
            return 'meets', 'evidence: ' + ', '.join('%s (%s)' % (_g(e, 'document') or _g(e, 'name'), _g(e, 'holder'))
                                                     for e in ev)
        return 'needs-evidence', 'no MaterialUseEvidence names %s for this requirement' % ' / '.join(sorted(subjects))
    if kind in ('listed', 'prohibited'):
        on = name in loads(_g(req, 'list_json', '[]'), [])
        return ('meets' if on == (kind == 'listed') else 'fails'), '%s %s the list' % (name, 'is on' if on else 'is not on')
    return 'needs-review', 'a %s requirement: judge it against the wording' % kind


@read_only
def check_material(manager, material='', context='', use_conditions='{}', **_):
    """Every requirement that applies to `material` in `context` (and the contexts it implies), with a verdict each."""
    core, feed = _material(manager, material)
    if core is None:
        return {'ok': False, 'refusal': 'no core material or feedstock named %r' % material}
    contexts = _by_name(manager, 'MaterialUseContext')
    bad = [c for c in split_contexts(context) if c not in contexts] or ([] if split_contexts(context) else [context])
    if bad:
        return {'ok': False, 'refusal': 'no MaterialUseContext named %r' % bad[0], 'contexts': sorted(contexts)}
    use = loads(use_conditions, {})
    closure = context_closure(manager, context)
    results = []
    for req in sorted(_rows(manager, 'MaterialUseRequirement'), key=lambda r: _g(r, 'name')):
        if _g(req, 'context_ref') not in closure or not _applies(req, core, manager):
            continue
        verdict, why = _verdict(manager, req, core, feed, use)
        results.append({'requirement': _g(req, 'name'), 'verdict': verdict, 'why': why, 'context': _g(req, 'context_ref'),
                        'check': _g(req, 'check_kind'), 'requirement_text': _g(req, 'requirement'),
                        'clause': _g(req, 'clause'), 'exemption': _g(req, 'exemption'), 'wording': _g(req, 'wording'),
                        'read_from': _edition(manager, _g(req, 'edition_ref')),
                        'confirm_in': _edition(manager, _g(req, 'confirm_in_ref')) if _g(req, 'confirm_in_ref') else None})
    order = {v: i for i, v in enumerate(VERDICTS)}
    overall = min((r['verdict'] for r in results), key=lambda v: order[v]) if results else 'no-requirements'
    return {'ok': True, 'material': _g(core, 'name'), 'feedstock': _g(feed, 'name') if feed is not None else '',
            'context': context, 'contexts': closure, 'use_conditions': use, 'overall': overall,
            'note': ('no seeded requirement covers this material here; that is not permission'
                     if overall == 'no-requirements' else ''),
            'requirements': results}


@read_only
def candidates(manager, context='', tag='', use_conditions='{}', **_):
    """Materials for a part in `context`, grouped by overall verdict. `tag` narrows the materials (e.g. gear-candidate)."""
    known = _by_name(manager, 'MaterialUseContext')
    if not split_contexts(context) or any(c not in known for c in split_contexts(context)):
        return {'ok': False, 'refusal': 'no MaterialUseContext named %r' % context}
    groups = {}
    for m in sorted(_rows(manager, 'MaterialsScienceMaterial'), key=lambda r: _g(r, 'name')):
        if tag and tag not in loads(_g(m, 'tags_json', '[]'), []):
            continue
        r = check_material(manager, _g(m, 'name'), context, use_conditions)
        if r.get('ok'):
            groups.setdefault(r['overall'], []).append(
                {'material': r['material'], 'failing': [x['requirement'] for x in r['requirements'] if x['verdict'] == 'fails'],
                 'open': [x['requirement'] for x in r['requirements'] if x['verdict'] not in ('meets', 'fails')]})
    order = list(VERDICTS) + ['no-requirements']
    return {'ok': True, 'context': context, 'tag': tag, 'by_verdict': {v: groups[v] for v in order if v in groups},
            'counts': {v: len(groups[v]) for v in order if v in groups}}


@read_only
def check_assignment(manager, assignment='', **_):
    """A part's MaterialUseAssignment checked now: its material in its context under its stated use conditions."""
    a = _by_name(manager, 'MaterialUseAssignment').get(assignment)
    if a is None:
        return {'ok': False, 'refusal': 'no MaterialUseAssignment named %r' % assignment}
    out = check_material(manager, _g(a, 'material_ref'), _g(a, 'context_ref'), _g(a, 'use_conditions_json', '{}'))
    out.update(assignment=assignment, part={'class': _g(a, 'target_class'), 'ref': _g(a, 'target_ref'), 'role': _g(a, 'role')})
    return out
