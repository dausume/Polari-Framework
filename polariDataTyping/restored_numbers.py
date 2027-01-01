"""
@module polariDataTyping.restored_numbers

Numbers stay numbers across a restart.

A field a class states as `x=None` ("not known") gives the table maker no type to go by; its column is TEXT, and SQLite turns every number stored in a TEXT column into text. 1.5 went in and
'1.5' came back after the next boot. Nothing noticed on a first boot or in a selftest; on a second boot a calculation failed or, worse, compared '10' < '9'. Found live on 2026-12-31: 91 such
columns in 33 classes of a real database, every one of them holding numbers only.

  numbers_back(create, columns, rows)   the rows with those columns as numbers again

A column is touched only when the constructor's default for it is None, it is not declared as text (`x: str = None`), and EVERY value it holds is a number written the plain way: one word, one code
with a leading zero, and the whole column stays the text it is. Works on databases that exist already; nothing in the database is changed until the next flush.
"""
import inspect
import re

PLAIN = re.compile(r'-?(0|[1-9]\d*)(\.\d+)?([eE][+-]?\d+)?\Z')
NEVER = ('self', 'manager', 'branch', 'id', 'name')


def _is_text(annotation):
    return annotation is str or 'str' in re.findall(r'\w+', annotation if isinstance(annotation, str) else str(annotation) if annotation is not inspect.Parameter.empty else '')


def number(text):
    """the number a plain text stands for, None when it stands for none"""
    if not PLAIN.match(text):
        return None
    if re.fullmatch(r'-?\d+', text):
        return int(text)
    value = float(text)
    return value if value not in (float('inf'), float('-inf')) else None


def may_be_unknown(create):
    """names of the constructor's arguments whose default is None and that are not declared as text"""
    try:
        parameters = inspect.signature(create).parameters
    except (TypeError, ValueError):
        return frozenset()
    return frozenset(n for n, p in parameters.items() if p.default is None and n not in NEVER and not _is_text(p.annotation))


def numbers_back(create, columns, rows):
    fields = may_be_unknown(create)
    if not fields or not rows:
        return rows
    turn = {}
    for i, column in enumerate(columns):
        if column not in fields:
            continue
        texts = {r[i] for r in rows if isinstance(r[i], str)}
        if not texts:
            continue
        values = {t: number(t) for t in texts}
        if all(v is not None for v in values.values()):
            turn[i] = values
    if not turn:
        return rows
    return [tuple(turn[i][v] if i in turn and isinstance(v, str) else v for i, v in enumerate(r)) for r in rows]
