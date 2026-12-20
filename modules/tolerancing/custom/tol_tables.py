"""
@module tolerancing.custom.tol_tables

The standards' tables, read from rows (arc gdt-19). A check never holds a standard's numbers in code: it asks here for
a TolStandardTable and its TolStandardTableEntry rows.

  use(manager)                 the rows of this manager answer from now on
  @bound                       on an analysis f(manager, ...): calls use(manager) first
  table(name)                  the table row as a dict (cite, source_ref, kind, subject ...) or None
  per_key(name)                {key: values} of a per-key or family-rule table
  value(name, key)             the values of one key, or None
  band(name, key, x)           the values of the entry of `key` whose band holds x (lower < x <= upper), or None
  bands(name, key)             [(lower, upper, values)] in printed order
  tables(kind=, subject=)      the table rows matching
  cached(key, build)           a value built from the rows in use, rebuilt when use() is called

Where the manager in use does not hold the two tables at all (a selftest's hand-built manager, a call with no
manager), the seed rows answer. Where it holds them, only its rows answer: a table removed there is unknown.
"""
import functools
import json

_MANAGER = None
_INDEX = None


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def use(manager):
    """the rows of `manager` answer from now on; the index is rebuilt, so edited rows are seen"""
    global _MANAGER, _INDEX
    _MANAGER, _INDEX = manager, None


def bound(fn):
    """decorator for an analysis fn(manager=None, ...): the rows of its manager answer during the call and after"""
    @functools.wraps(fn)
    def run(*args, **kwargs):
        use(args[0] if args else kwargs.get('manager'))
        try:
            return fn(*args, **kwargs)
        except Missing as e:      # a table removed from this manager: the answer is unknown, never a built-in number
            return dict(ok=False, verdict='unknown', why=str(e))
    return run


def _rows():
    tables = getattr(_MANAGER, 'objectTables', None) if _MANAGER is not None else None
    if tables is not None and 'TolStandardTable' in tables and 'TolStandardTableEntry' in tables:
        return list(tables['TolStandardTable'].values()), list(tables['TolStandardTableEntry'].values())
    from tolerancing.tolerancing_tables_seed import SEED_STANDARD_TABLES, SEED_STANDARD_TABLE_ENTRIES
    from tolerancing.tolerancing_tables_data_seed import SEED_DATA_TABLES, SEED_DATA_TABLE_ENTRIES
    return SEED_STANDARD_TABLES + SEED_DATA_TABLES, SEED_STANDARD_TABLE_ENTRIES + SEED_DATA_TABLE_ENTRIES


def _num(v):
    if v in ('', None):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _load(text):
    try:
        v = json.loads(text or '{}')
    except (TypeError, ValueError):
        return {}
    return v if isinstance(v, dict) else {}


_KEY = {'int': int, 'float': float, 'str': str, 'pair': lambda k: tuple(k.split('|')),
        'num': lambda k: float(k) if ('.' in k or 'e' in k) else int(k)}


def _back(v, nested):
    """a stored value as the checks use it: a printed row of cells is a tuple; a nested table gets its key type back"""
    if isinstance(v, list):
        return tuple(_back(x, nested) for x in v)
    if isinstance(v, dict):
        return {_KEY.get(nested, str)(k): _back(x, nested) for k, x in v.items()}
    return v


class Missing(LookupError):
    """a table a check needs is not held by the manager in use"""


def constant(standard, name):
    """an as-printed table ('toltab:<standard>:<name>') in the structure the checks index: a dict by key, a tuple of
    lines in printed order, or one value. Raises Missing where the manager in use does not hold it."""
    meta, ent, cache = _index()
    full = 'toltab:%s:%s' % (standard, name)
    if full not in cache:
        head, lines = meta.get(full), ent.get(full)
        if head is None or not lines:
            raise Missing('%s is not held as a TolStandardTable with entries here' % full)
        c = head['columns']
        nested, vals = c.get('nested_key_type', ''), [(k, _back(v.get('v'), c.get('nested_key_type', ''))) for k, _l, _h, v in lines]
        if c.get('shape') == 'scalar':
            cache[full] = vals[0][1]
        elif c.get('shape') == 'sequence':
            cache[full] = tuple(v for _k, v in sorted(vals, key=lambda kv: int(kv[0])))
        else:
            cache[full] = {_KEY.get(c.get('key_type'), str)(k): v for k, v in vals}
    return cache[full]


def _index():
    global _INDEX
    if _INDEX is None:
        heads, lines = _rows()
        meta, ent = {}, {}
        for h in heads:
            meta[_g(h, 'name')] = dict(
                name=_g(h, 'name'), kind=_g(h, 'kind'), subject=_g(h, 'subject') or '', standard=_g(h, 'standard') or '',
                cite=_g(h, 'cite') or '', source=_g(h, 'source_ref') or '', status=_g(h, 'status') or 'read',
                notes=_g(h, 'notes') or '', columns=_load(_g(h, 'columns_json')))
        for e in sorted(lines, key=lambda e: (_g(e, 'table_ref') or '', int(_g(e, 'order') or 0))):
            try:
                vals = json.loads(_g(e, 'values_json') or '{}')
            except (TypeError, ValueError):
                continue                      # an unreadable entry gives no value: the check answers unknown
            ent.setdefault(_g(e, 'table_ref'), []).append(
                (str(_g(e, 'key')), _num(_g(e, 'lower')), _num(_g(e, 'upper')), vals))
        _INDEX = (meta, ent, {})
    return _INDEX


def table(name):
    return _index()[0].get(name)


def tables(kind=None, subject=None):
    return [t for t in _index()[0].values()
            if (kind is None or t['kind'] == kind) and (subject is None or t['subject'] == subject)]


def per_key(name):
    return {k: v for k, _lo, _hi, v in _index()[1].get(name, ())}


def value(name, key):
    return next((v for k, _lo, _hi, v in _index()[1].get(name, ()) if k == str(key)), None)


def bands(name, key=None):
    return [(lo, hi, v) for k, lo, hi, v in _index()[1].get(name, ()) if key is None or k == str(key)]


def band(name, key, x):
    if x is None:
        return None
    return next((v for lo, hi, v in bands(name, key) if (lo is None or lo < x) and (hi is None or x <= hi)), None)


def cached(key, build):
    """a value built from the rows in use, kept until use() is called again (the index is rebuilt then)"""
    cache = _index()[2]
    if key not in cache:
        cache[key] = build()
    return cache[key]

