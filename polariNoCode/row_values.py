"""
@module polariNoCode.row_values

Numbers that come back from the database as text.

A row class that states a field as `x=None` ("not known") gives the database no type to go by, so the column is made TEXT: 1.5 goes in, '1.5' comes back after the next boot. The boot's
converge compares str(stored) with str(seed), so it does not mend it either. Seen live on 2026-12-31: mech-arm-suite worked on a first boot and in every selftest and failed on a second
boot ("can't multiply sequence by non-int of type 'float'").

  value(row, key, default)   the attribute of a live row or a dict; a number again where the class says `key=None` and the text is one
  as_dict(row)               all of a row that way

Only fields whose default is None are touched: a name, a ref or a note that looks like a number has '' as its default and stays text. 'None' is what an unknown value can come back as.
"""
import functools
import inspect


@functools.lru_cache(maxsize=None)
def may_be_unknown(cls):
    """the fields this row class states as None"""
    try:
        return frozenset(n for n, p in inspect.signature(cls.__init__).parameters.items() if p.default is None and n not in ('manager', 'branch', 'id'))
    except (TypeError, ValueError):
        return frozenset()


def number(v):
    """the number a text stands for; the text itself when it stands for none"""
    t = v.strip()
    if t in ('', 'None'):
        return None
    try:
        return int(t)
    except ValueError:
        pass
    try:
        f = float(t)
    except ValueError:
        return v
    return f if f == f and f not in (float('inf'), float('-inf')) else v


def value(row, key, default=None):
    if isinstance(row, dict):
        return row.get(key, default)
    v = getattr(row, key, default)
    return number(v) if isinstance(v, str) and key in may_be_unknown(type(row)) else v


def as_dict(row):
    return {k: value(row, k) for k in dir(row) if not k.startswith('_') and not callable(getattr(row, k))}
