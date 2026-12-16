"""
@module engineered_items.custom.item_view

The reader and the builder of engineered items (arc eit). Pure functions over `manager.objectTables`; imports
nothing from any domain module (rows are found by class NAME and row name).

  build_items(manager, root_class='', write='yes')   EngineeredItemLinkRule rows -> items + facet trees + coverage
  item_tree(manager, item)                            one item as a nested dict (discipline > aspect > leaf)
  facet(manager, item, discipline, aspect)            the target row(s) of a leaf, resolved now
  coverage(manager, item)                             {discipline: {defined, partial, missing, not-applicable}}

Joins compare one root value with a target path ('equals'), test membership in a target list ('in-list': JSON
list / comma text / list of objects read at `list_key`), or match a class-qualified ref ('qualified':
'voron.PrinterDefinition:voron-2.4-350'); a root value that is a JSON list matches by each element; with `use_aliases` the root value's EngineeredItemAlias rows
match too (one thing, several module names - renames deferred, eit-0).

A REQUIRED template leaf no rule fills stays `missing` (an optional one is left out); a join that finds a row flagged as an estimate is `partial`; a target
that no longer resolves reads as missing with its name kept.
"""
import json
import re

from engineered_items.objects.item._shared import PROV, loads

#: the only value transforms a rule may name (data picks one; code never joins by special case)
TRANSFORMS = {
    '': lambda v: v,
    'nema-number': lambda v: re.sub(r'^NEMA', '', str(v)),   # 'NEMA17' -> '17'
}


def _rows(manager, cls):
    return list((getattr(manager, 'objectTables', {}) or {}).get(cls, {}).values())


def _g(row, key, default=''):
    if isinstance(row, dict):
        return row.get(key, default)
    return getattr(row, key, default)


def path_value(row, path):
    """'name' / 'dims_json.motor_ref' / 'axis_values_json.series': a field, or a key inside a *_json field."""
    head, _, rest = str(path).partition('.')
    v = _g(row, head, None)
    while rest:
        k, _, rest = rest.partition('.')
        v = loads(v, {}).get(k) if not isinstance(v, dict) else v.get(k)
    return v


def _template(text, row):
    return re.sub(r'\{([\w.]+)\}', lambda m: str(path_value(row, m.group(1)) or ''), text or '')


def _matches(row, filt):
    """{path: value} all must hold; a list value means any of them."""
    return all(str(path_value(row, k)) in ([str(x) for x in v] if isinstance(v, list) else [str(v)])
               for k, v in (filt or {}).items())


def _aliases(manager, canonical, target_class):
    """the root value plus every EngineeredItemAlias of it valid for rows of `target_class`."""
    out = {str(canonical)}
    for a in _rows(manager, 'EngineeredItemAlias'):
        if str(_g(a, 'canonical')) == str(canonical) and _g(a, 'scope_class') in ('', None, target_class):
            out.add(str(_g(a, 'alias')))
    return out


def _as_list(v, key=''):
    """a JSON list, a comma-separated text, or a list -> [str]; `key` reads that key from object elements."""
    if isinstance(v, str):
        parsed = loads(v, None)
        v = parsed if isinstance(parsed, list) else [x.strip() for x in v.split(',') if x.strip()]
    if not isinstance(v, list):
        return [] if v in (None, '') else [str(v)]
    out = []
    for e in v:
        if isinstance(e, dict):
            if key and e.get(key) not in (None, ''):
                out.append(str(e.get(key)))
        elif e not in (None, ''):
            out.append(str(e))
    return out


def _join_hit(rule, row, wants):
    v = path_value(row, _g(rule, 'target_path'))
    mode = _g(rule, 'match') or 'equals'
    if mode == 'in-list':
        return any(x in wants for x in _as_list(v, _g(rule, 'list_key')))
    if mode == 'qualified':      # '<module>.<Class>:<name>' or plain '<name>'; the name may hold ':' ('ose:x', ose-2)
        head, sep, tail = str(v).partition(':')
        return (tail if sep and _QUALIFIER.match(head) else str(v)) in wants
    return str(v) in wants


#: the '<module>.<Class>' head of a qualified ref (at least one dot; a bare 'ose' head is part of the name)
_QUALIFIER = re.compile(r'^[A-Za-z_][\w]*(\.[A-Za-z_]\w*)+$')


def _state(rule, row):
    if _g(rule, 'state_rule') == 'partial-if-estimate' and bool(_g(row, 'is_estimate', False)):
        return 'partial'
    return 'defined'


def _template_for(manager, archetype):
    rows = _rows(manager, 'EngineeredItemFacetTemplate')
    t = next((r for r in rows if _g(r, 'archetype_ref') == archetype), None) or \
        next((r for r in rows if _g(r, 'archetype_ref') == '*'), None)
    return loads(_g(t, 'facets_json', '[]'), []) if t is not None else []


def plan_items(manager, root_class=''):
    """-> (items, facets): the rows the rules imply, not written. Deterministic (sorted)."""
    rules = sorted(_rows(manager, 'EngineeredItemLinkRule'), key=lambda r: _g(r, 'name'))
    items, facets = [], []
    for rr in (r for r in rules if _g(r, 'kind') == 'root'):
        rc = _g(rr, 'target_class')
        if root_class and rc != root_class:
            continue
        roots = sorted((x for x in _rows(manager, rc) if _matches(x, loads(_g(rr, 'target_filter_json'), {}))),
                       key=lambda x: _g(x, 'name'))
        joins = [r for r in rules if _g(r, 'kind') == 'join' and _g(r, 'applies_to_root_class') == rc]
        for root in roots:
            iname = _template(_g(rr, 'item_name_template') or 'item:{name}', root)
            arch = _template(_g(rr, 'archetype_template'), root)
            item = dict(name=iname, display_name=_g(root, 'display_name') or _g(root, 'title') or _g(root, 'name'),
                        level=_g(rr, 'level'), archetype_ref=arch,
                        parent=_template(_g(rr, 'parent_template'), root),
                        maker=str(_g(root, 'company') or _g(root, 'vendor') or ''),
                        model=str(_g(root, 'model') or ''), root_class=rc, root_ref=_g(root, 'name'),
                        is_prior=True, provenance_id=PROV, notes='built by rule %s' % _g(rr, 'name'))
            leaves = {}       # (discipline, aspect) -> [facet dicts]
            # the root row itself is a leaf
            leaves.setdefault((_g(rr, 'discipline'), _g(rr, 'aspect')), []).append(
                dict(target_class=rc, target_ref=_g(root, 'name'), state='defined', basis=_g(rr, 'basis'),
                     rule_ref=_g(rr, 'name')))
            found_by = {}     # rule name -> the rows it found (for via_rule joins)
            for j in sorted(joins, key=lambda r: (bool(_g(r, 'via_rule')), _g(r, 'name'))):
                key = (_g(j, 'discipline'), _g(j, 'aspect'))
                if _g(j, 'constant_ref'):
                    if any(_g(x, 'name') == _g(j, 'constant_ref') for x in _rows(manager, _g(j, 'target_class'))):
                        leaves.setdefault(key, []).append(dict(target_class=_g(j, 'target_class'),
                                                               target_ref=_g(j, 'constant_ref'), state='defined',
                                                               basis=_g(j, 'basis'), rule_ref=_g(j, 'name')))
                    continue
                sources = [x for v in _as_list(_g(j, 'via_rule')) for x in found_by.get(v, [])] \
                    if _g(j, 'via_rule') else [root]
                wants = set()
                for src in sources:
                    raw = path_value(src, _g(j, 'root_path'))
                    for want in (_as_list(raw) if isinstance(raw, list) or str(raw or '').startswith('[') else [raw]):
                        want = TRANSFORMS[_g(j, 'root_transform') or ''](want)
                        if want in (None, ''):
                            continue
                        wants |= _aliases(manager, want, _g(j, 'target_class')) if _g(j, 'use_aliases') \
                            else {str(want)}
                if _g(j, 'root_alias_path') and not _g(j, 'via_rule'):
                    wants |= set(_as_list(path_value(root, _g(j, 'root_alias_path'))))
                if not wants:
                    continue
                found = sorted((x for x in _rows(manager, _g(j, 'target_class'))
                                if _matches(x, loads(_g(j, 'target_filter_json'), {})) and _join_hit(j, x, wants)),
                               key=lambda x: _g(x, 'name'))
                if not _g(j, 'many'):
                    found = found[:1]
                found_by[_g(j, 'name')] = found
                have = {(f['target_class'], f['target_ref']) for f in leaves.get(key, [])}
                for x in found:
                    if (_g(j, 'target_class'), _g(x, 'name')) in have:
                        continue      # two rules (name / ref) found the same row: one leaf
                    have.add((_g(j, 'target_class'), _g(x, 'name')))
                    leaves.setdefault(key, []).append(dict(target_class=_g(j, 'target_class'),
                                                           target_ref=_g(x, 'name'), state=_state(j, x),
                                                           basis=_g(j, 'basis'), rule_ref=_g(j, 'name')))
            for t in _template_for(manager, arch):
                if t.get('required', True):     # an optional leaf nothing fills is left out, not 'missing'
                    leaves.setdefault((t['discipline'], t['aspect']), [])
            cov = {}
            for (disc, asp), found in sorted(leaves.items()):
                top = '%s/%s' % (iname, disc)
                if not any(f['name'] == top for f in facets):
                    facets.append(dict(name=top, item_ref=iname, parent='', discipline=disc, aspect='',
                                       target_class='', target_ref='', state='', basis='', rule_ref='',
                                       is_prior=True, provenance_id=PROV, notes=''))
                c = cov.setdefault(disc, {'defined': 0, 'partial': 0, 'missing': 0, 'not-applicable': 0})
                if not found:
                    facets.append(dict(name='%s/%s' % (top, asp), item_ref=iname, parent=top, discipline=disc,
                                       aspect=asp, target_class='', target_ref='', state='missing',
                                       basis='undetermined', rule_ref='', is_prior=True, provenance_id=PROV,
                                       notes='in the %s template; no rule found a row' % (arch or 'any-item')))
                    c['missing'] += 1
                    continue
                state = 'partial' if any(f['state'] == 'partial' for f in found) else 'defined'
                c[state] += 1
                if len(found) == 1:
                    f = found[0]
                    facets.append(dict(name='%s/%s' % (top, asp), item_ref=iname, parent=top, discipline=disc,
                                       aspect=asp, is_prior=True, provenance_id=PROV, notes='', **f))
                else:
                    mid = '%s/%s' % (top, asp)
                    facets.append(dict(name=mid, item_ref=iname, parent=top, discipline=disc, aspect=asp,
                                       target_class='', target_ref='', state=state, basis='', rule_ref='',
                                       is_prior=True, provenance_id=PROV, notes='%d rows' % len(found)))
                    for n, f in enumerate(found, 1):
                        facets.append(dict(name='%s/%d' % (mid, n), item_ref=iname, parent=mid, discipline=disc,
                                           aspect=asp, is_prior=True, provenance_id=PROV, notes='', **f))
            item['coverage_json'] = json.dumps(cov, sort_keys=True)
            items.append(item)
    return items, facets


def _upsert(manager, cls_name, rows):
    from engineered_items.engineered_items_basis import EngineeredItem, EngineeredItemFacet
    cls = {'EngineeredItem': EngineeredItem, 'EngineeredItemFacet': EngineeredItemFacet}[cls_name]
    table = manager.objectTables.setdefault(cls_name, {})
    by_name = {_g(x, 'name'): x for x in table.values()}
    done = {'created': 0, 'updated': 0}
    for r in rows:
        row = by_name.get(r['name'])
        if row is None:
            cls(manager=manager, **r)
            done['created'] += 1
        else:
            for k, v in r.items():
                setattr(row, k, v)
            done['updated'] += 1
    return done


def _prune(manager, item_names, keep):
    """facets of the REBUILT items that the rules no longer imply (a leaf turned optional, a row that went away) are
    dropped; facets of items not rebuilt here are left alone."""
    t = manager.objectTables.get('EngineeredItemFacet', {})
    keys = [k for k, r in t.items() if _g(r, 'item_ref') in item_names and _g(r, 'name') not in keep]
    for k in keys:
        row = t.pop(k)
        db = getattr(manager, 'db', None)
        if db is not None and hasattr(db, 'deleteInstanceInDB'):
            try:
                db.deleteInstanceInDB(row)
            except Exception:  # noqa: BLE001 - the in-memory drop still converges
                pass
    return len(keys)


def build_items(manager, root_class='', write='yes'):
    """the analysis: build every item the root rules imply, with its facet tree and coverage."""
    root_class = '' if root_class in (None,) else str(root_class)
    items, facets = plan_items(manager, root_class)
    out = {'ok': True, 'items': len(items), 'facets': len(facets),
           'coverage': {i['name']: json.loads(i['coverage_json']) for i in items}}
    if str(write).lower() in ('yes', 'true', '1'):
        out['written'] = {'EngineeredItem': _upsert(manager, 'EngineeredItem', items),
                          'EngineeredItemFacet': _upsert(manager, 'EngineeredItemFacet', facets)}
        out['written']['EngineeredItemFacet']['pruned'] = _prune(manager, {i['name'] for i in items},
                                                                {f['name'] for f in facets})
    return out


def item_tree(manager, item=''):
    """one item as {item, facets: {discipline: {aspect: [leaf]}}} with each target resolved NOW."""
    it = next((x for x in _rows(manager, 'EngineeredItem') if _g(x, 'name') == item), None)
    if it is None:
        return {'ok': False, 'refusal': 'no EngineeredItem %r' % item}
    tree = {}
    for f in sorted((x for x in _rows(manager, 'EngineeredItemFacet') if _g(x, 'item_ref') == item),
                    key=lambda x: _g(x, 'name')):
        if not _g(f, 'aspect') or (not _g(f, 'target_ref') and _g(f, 'state') != 'missing'):
            continue
        resolved = bool(_g(f, 'target_ref')) and any(
            _g(x, 'name') == _g(f, 'target_ref') for x in _rows(manager, _g(f, 'target_class')))
        tree.setdefault(_g(f, 'discipline'), {}).setdefault(_g(f, 'aspect'), []).append(dict(
            target_class=_g(f, 'target_class'), target_ref=_g(f, 'target_ref'),
            state=_g(f, 'state') if resolved or _g(f, 'state') == 'missing' else 'missing',
            resolves=resolved))
    return {'ok': True, 'item': item, 'archetype': _g(it, 'archetype_ref'), 'level': _g(it, 'level'),
            'coverage': loads(_g(it, 'coverage_json'), {}), 'facets': tree}


def facet(manager, item, discipline, aspect):
    """the target rows of one leaf, resolved now ([] = missing)."""
    out = []
    for f in _rows(manager, 'EngineeredItemFacet'):
        if (_g(f, 'item_ref'), _g(f, 'discipline'), _g(f, 'aspect')) == (item, discipline, aspect) \
                and _g(f, 'target_ref'):
            out += [x for x in _rows(manager, _g(f, 'target_class')) if _g(x, 'name') == _g(f, 'target_ref')]
    return out


def coverage(manager, item):
    it = next((x for x in _rows(manager, 'EngineeredItem') if _g(x, 'name') == item), None)
    return loads(_g(it, 'coverage_json'), {}) if it is not None else {}
