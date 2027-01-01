"""
Numbers across a restart, and which fields of a stored row follow the code. Run: PYTHONPATH=.:modules:polariApiServer python3 -m polariDataTyping.selftest_restored_numbers
"""
import json
import sqlite3
import sys
import types

from polariApiServer import seed_converge as C
from polariDataTyping.restored_numbers import may_be_unknown, number, numbers_back

_ok = []


def check(what, good, seen=None):
    _ok.append(bool(good))
    print('%s: %s%s' % ('PASS' if good else 'FAIL', what, '' if good else '  %s' % str(seen)[:500]))


class Row:
    def __init__(self, name='', mass_kg=None, count=None, part_code=None, said: str = None, note='', price: float = None, manager=None):
        pass


COLS = ['name', 'mass_kg', 'count', 'part_code', 'said', 'note', 'price']
IN = [('7', 1.5, 3, '0123', '12', '5', 2), ('b', 1.7241e-08, None, '44', '13', '6', 2.25), ('c', -20.0, 10, 'x', '14', '7', None)]
db = sqlite3.connect(':memory:')
db.execute('CREATE TABLE Row (%s)' % ', '.join(c + ' TEXT' for c in COLS))
db.executemany('INSERT INTO Row VALUES (?,?,?,?,?,?,?)', IN)
raw = db.execute('SELECT * FROM Row').fetchall()
check('the fault is there: SQLite gives back text for numbers in a TEXT column', raw[0][1] == '1.5' and raw[0][2] == '3', raw)
out = numbers_back(Row, COLS, raw)
check('numbers are numbers again, whole ones whole, unknown stays unknown', [(r[1], r[2], r[6]) for r in out] == [(1.5, 3, 2), (1.7241e-08, None, 2.25), (-20.0, 10, None)] and type(out[0][2]) is int, out)
check('text stays text: a name of digits, a column with one code in it, a field declared as text, a note', [(r[0], r[3], r[4], r[5]) for r in out] == [('7', '0123', '12', '5'), ('b', '44', '13', '6'), ('c', 'x', '14', '7')], out)
check('plain numbers only: no leading zero, plus, blank, comma, nan, inf, version', [number(t) for t in ('0', '-0.5', '1e-08', '007', '+1', ' 1', '1,5', 'nan', 'inf', '1.2.3', '', '1e999')] == [0, -0.5, 1e-08] + [None] * 9)
check('nothing to turn: the very same rows come back', numbers_back(Row, ['name'], raw) is raw and numbers_back(len, COLS, raw) is raw and numbers_back(Row, COLS, []) == [])
check('manager, id and name are never touched', not may_be_unknown(Row) & {'manager', 'id', 'name'} and 'said' not in may_be_unknown(Row))

check('converge sees text where the seed has a number, and only that', C.differs('1.5', 1.5) and C.differs('1', 2) and not C.differs(1.5, 1.5) and not C.differs('a', 'a') and C.differs('1', 1) and not C.differs(True, True))
from polariNoCode import graph_builder as gb  # noqa: E402


def wrapper(analysis, params, **over):
    p = {k: gb.var_src(k) for k in params}
    p.update(over)
    return json.dumps(gb.solution('s', gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]), gb.node('Call', 'AnalysisCall', {'analysis': analysis, 'params': p, 'resultVariable': 'result'}, outs=[['Return']]), gb.ret('Return', 'result')))


row = lambda d: types.SimpleNamespace(definition=d)  # noqa: E731
new = dict(name='s', definition=wrapper('a', ['x', 'y']), contract_json='{}')
check('a generated wrapper that got a new input follows the code', C.fields('SolutionDefinition', new, row(wrapper('a', ['x']))) == ('definition', 'contract_json'))
edited = json.loads(wrapper('a', ['x']))
edited['stateInstances'].insert(2, dict(stateName='Mine', stateClass='FilterRows', boundObjectFieldValues={}))
check('one that a person changed is left alone: another step, a fixed value, another analysis, something unreadable',
      not any(C.fields('SolutionDefinition', new, row(d)) for d in (json.dumps(edited), wrapper('a', ['x'], x=dict(sourceType='constant', value=3)), wrapper('b', ['x']), 'not json', None)))
check('an analysis follows in where it lives and what it takes, not in enabled or notes; a seed that says so itself keeps its word', C.fields('AnalysisDefinition', dict(name='a'), None) == ('callable_ref', 'params_json')
      and C.fields('AnalysisDefinition', dict(name='a', _converge=()), None) == () and C.fields('AnalysisDefinition', dict(name='a', _converge=('notes',)), None) == ('notes',) and C.fields('MotorDesign', dict(name='a'), None) == ())
print('%d/%d checks passed' % (sum(_ok), len(_ok)))
sys.exit(0 if all(_ok) else 1)
