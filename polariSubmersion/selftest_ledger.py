"""selftest_ledger - submersible isles sub-1 + sub-2: row identity, row version, the change record and the
submersion stack, through the real managedDB save paths on real SQLite files.

Three isles (main, x, y) start from one database.  Each is surfaced in turn: it takes what it is owed, its app saves
rows (single-row save and whole-class batch), and its changes go to the stack.  Pinned:
  - off by default: no POLARI_ISLE_NAME, no new columns, no change record;
  - a save that changes nothing records nothing; a change records before/after, base and new version;
  - keys: a row from before submersion is base/<id> on every isle, a new row is <isle>/<id>;
  - a row the whole-class write leaves out is a deletion, and the deletion reaches the other isles;
  - every change to the same row is kept until every isle that holds the class has it;
  - harvest and apply can be repeated without doubling anything;
  - in every order of surfacing, one cycle leaves all isles with the same rows and the stack empty;
  - a change whose base version does not match the target row is held, with every later change to that row,
    never applied silently;
  - an untracked class and a class without an id.

Run:  PYTHONPATH=.:modules python3 polariSubmersion/selftest_ledger.py
"""
import itertools
import os
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from polariDBmanagement.managedDB import managedDatabase as managedDB
from polariDBmanagement.sqlite_adapter import SqliteAdapter
from polariSubmersion import ledger as L

PASS = FAIL = 0
ISLES = ('main', 'x', 'y')
OWED = {'Widget': list(ISLES)}


def check(label, condition, extra=''):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if condition else (PASS, FAIL + 1)
    print(f'  {"ok" if condition else "FAIL"}: {label}' + (f' {extra}' if extra and not condition else ''))


class NoCache:
    def getTable(self, *a): return None
    def setTable(self, *a): pass
    def invalidateTable(self, *a): pass


managedDB.cache = property(lambda self: NoCache())


class Widget:
    def __init__(self, id, name, size=None):
        self.id, self.name, self.size = id, name, size


class Gadget(Widget):
    pass


def make_base(tmp):
    path = os.path.join(tmp, 'base.db')
    conn = sqlite3.connect(path)
    conn.execute('CREATE TABLE Widget (id TEXT PRIMARY KEY, name TEXT, size TEXT)')
    conn.execute('CREATE TABLE Gadget (id TEXT PRIMARY KEY, name TEXT, size TEXT)')
    conn.execute('CREATE TABLE Nameless (name TEXT, size TEXT)')
    conn.executemany('INSERT INTO Widget VALUES (?, ?, ?)', [('w1', 'one', 's'), ('w2', 'two', 'm')])
    conn.commit()
    conn.close()
    return path


def isle_db(tmp, base, isle, ledger=True):
    shutil.copy(base, os.path.join(tmp, isle + '.db'))
    db = managedDB.__new__(managedDB)
    db.__dict__.update({'name': isle, 'Path': tmp, 'isRemote': False, 'tables': ['Widget', 'Gadget', 'Nameless'],
                        'manager': None, '_instanceScope': '', '_adapter': SqliteAdapter(isle, tmp)})
    if ledger is not None:
        db.__dict__['_isleLedger'] = L.Ledger(isle, ['Widget', 'Nameless'], OWED, cause='selftest') if ledger else None
    return db


def rows(db, table='Widget'):
    conn = db.adapter.connect()
    cur = conn.cursor()
    cur.execute(f'SELECT * FROM {table} ORDER BY id')
    out = L._rows(cur)
    conn.close()
    return out


def deltas(db):
    conn = db.adapter.connect()
    try:
        cur = conn.cursor()
        cur.execute(f'SELECT * FROM {L.DELTA_TABLE} ORDER BY seq')
        return L._rows(cur)
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()


class World:
    def __init__(self, tmp):
        self.tmp = tmp
        base = make_base(tmp)
        self.dbs = {i: isle_db(tmp, base, i) for i in ISLES}
        stackAdapter = SqliteAdapter('stack', tmp)
        self.stack = L.Stack(stackAdapter.connect, stackAdapter)

    def surface(self, isle):
        db = self.dbs[isle]
        conn = db.adapter.connect()
        try:
            return self.stack.apply(isle, conn, db.adapter)
        finally:
            conn.close()

    def submerge(self, isle):
        db = self.dbs[isle]
        conn = db.adapter.connect()
        try:
            return self.stack.harvest(conn, db.adapter, isle)
        finally:
            conn.close()

    def cycle(self):
        return {i: self.surface(i) for i in ISLES}


def test_off_by_default(tmp):
    print('[off by default]')
    check('no POLARI_ISLE_NAME: no ledger', L.Ledger.from_env({}) is None)
    base = make_base(tmp)
    db = isle_db(tmp, base, 'plain', ledger=None)
    os.environ.pop('POLARI_ISLE_NAME', None)
    check('the managedDB property reads it as off', db.isleLedger is None)
    db.saveInstanceInDB(Widget('w1', 'one', 'L'))
    check('a save adds no column and no change record', list(rows(db)[0]) == ['id', 'name', 'size'] and not deltas(db))
    try:
        L.Ledger.from_env({'POLARI_ISLE_NAME': 'x', 'POLARI_ISLE_TRACKED': 'Widget', 'POLARI_ISLE_OWED': '{"Widget": ["main"]}'}, {})
        ok = False
    except L.Refused:
        ok = True
    check('a name alone turns nothing on, and classes cannot be named by hand (selftest_marks has the rest)', ok)
    led = L.Ledger('x', ['Widget', 'Gadget'], {'Widget': ['main', 'x']})
    fn = L.Ledger('x', lambda c: c == 'Widget', lambda c: ['main', 'x', 'y'])
    check('tracked classes and owed-to lists, given as collections or as functions',
          led.tracks('Gadget') and not led.tracks('Other') and led.owed('Widget') == ['main']
          and fn.tracks('Widget') and not fn.tracks('Gadget') and fn.owed('Widget') == ['main', 'y'])
    for bad in ('base', 'a/b', ' '):
        try:
            L.Ledger(bad, [], {}); ok = False
        except L.Refused:
            ok = True
        check(f"the isle name '{bad}' is refused", ok)


def test_change_record(tmp):
    print('[the change record]')
    w = World(tmp)
    x = w.dbs['x']
    check('a save that changes nothing records nothing', x.saveInstanceInDB(Widget('w1', 'one', 's')) and not deltas(x))
    r = {r['id']: r for r in rows(x)}
    check('but the row now carries its key and version', (r['w1']['_isle_key'], r['w1']['_version']) == ('base/w1', 0))
    x.saveInstanceInDB(Widget('w1', 'one', 'XL'))
    d = deltas(x)
    check('a change records before/after, base and new version', len(d) == 1 and d[0]['changes'] == '{"size": ["s", "XL"]}'
          and (d[0]['base_version'], d[0]['new_version']) == (0, 1), str(d))
    check('owed to every other isle holding the class, with its cause', d[0]['owed'] == '["main", "y"]' and d[0]['cause'] == 'selftest')
    x.saveInstanceInDB(Widget('w9', 'nine'))
    r = {r['id']: r for r in rows(x)}
    check('a new row is keyed by the isle that made it', (r['w9']['_isle_key'], r['w9']['_version']) == ('x/w9', 1))
    x.saveInstanceInDB(Widget('w1', 'one'))
    check('a field left empty by a save is recorded as cleared', deltas(x)[-1]['changes'] == '{"size": ["XL", null]}')
    before = len(deltas(x))
    x.saveInstanceInDB(Gadget('g1', 'gadget'))
    check('an untracked class records nothing', len(deltas(x)) == before and '_isle_key' not in rows(x, 'Gadget')[0])
    check('a tracked class without an id is refused by name', x.saveInstanceInDB(type('Nameless', (), {})()) is False)


def test_batch_and_deletion(tmp):
    print('[the whole-class write, and deletions]')
    w = World(tmp)
    y = w.dbs['y']
    ok, n, err = y.saveClassBatch('Widget', [Widget('w1', 'one', 's'), Widget('w3', 'three', 'l')])
    check('the batch write lands', ok and n == 2, err)
    kinds = sorted((d['isle_key'], d['new_version']) for d in deltas(y))
    check('unchanged w1 records nothing, new w3 is created, missing w2 is a deletion',
          kinds == [('base/w2', L.DELETED), ('y/w3', 1)], str(kinds))
    w.submerge('y')
    for isle in ('main', 'x'):
        w.surface(isle)
    check('the deletion and the new row reach the other isles', [r['id'] for r in rows(w.dbs['main'])] == ['w1', 'w3']
          and [r['id'] for r in rows(w.dbs['x'])] == ['w1', 'w3'])
    check('and the stack is empty', w.stack.size()['deltas'] == 0, str(w.stack.size()))
    x = w.dbs['x']
    ok, (cols, prepared), err = x.prepareClassBatch('Widget', [Widget('w1', 'one', 'tree'), Widget('w3', 'three', 'l')])
    res = x.writePreparedBatches([('Widget', cols, prepared)])
    d = deltas(x)
    check('the whole-tree flush records the change in its own transaction', res[0] and res[1] == ['Widget'] and len(d) == 1
          and d[0]['changes'] == '{"size": ["s", "tree"]}' and d[0]['new_version'] == 1, str((res, d)))


def test_kept_until_all_have_it(tmp):
    print('[every change kept until every isle has it]')
    w = World(tmp)
    x = w.dbs['x']
    for size in ('a', 'b', 'c'):
        x.saveInstanceInDB(Widget('w1', 'one', size))
    check('harvest takes all three', w.submerge('x') == 3 and not deltas(x))
    check('harvest again takes nothing and doubles nothing', w.submerge('x') == 0 and w.stack.size()['deltas'] == 3)
    size = w.stack.size()
    check('the stack says who owes what', size['owedBy'] == {'main': 3, 'y': 3} and size['bytes'] > 0 and size['oldest'], str(size))
    rep = w.surface('main')
    check('main takes them in order', rep['applied'] == 3 and not rep['held'] and rows(w.dbs['main'])[0]['size'] == 'c'
          and rows(w.dbs['main'])[0]['_version'] == 3, str(rep))
    check('they stay in the stack, owed to y only', w.stack.size()['owedBy'] == {'y': 3})
    again = w.surface('main')
    check('surfacing main again changes nothing', again['applied'] == 0 and again['struck'] == 0)
    w.surface('y')
    check('once y has them, the stack is empty', w.stack.size()['deltas'] == 0)


def test_any_order(tmp):
    print('[any order of surfacing, then one cycle]')
    for order in itertools.permutations(ISLES):
        sub = tempfile.mkdtemp(dir=tmp)
        w = World(sub)
        for isle in order:
            rep = w.surface(isle)
            assert not rep['held'], rep
            db = w.dbs[isle]
            db.saveInstanceInDB(Widget('w1', 'one', isle))
            db.saveInstanceInDB(Widget('n-' + isle, 'new on ' + isle))
            w.submerge(isle)
        w.cycle()
        tables = [[(r['id'], r['size'], r['_isle_key'], r['_version']) for r in rows(w.dbs[i])] for i in ISLES]
        w1 = {r['id']: r for r in rows(w.dbs['main'])}['w1']
        check(f'order {"-".join(order)}: every isle the same, the last change wins, the stack empty',
              tables[0] == tables[1] == tables[2] and w1['size'] == order[-1] and w1['_version'] == 3
              and w.stack.size()['deltas'] == 0, str(tables))


def test_held(tmp):
    print('[a change that does not fit is held, never applied]')
    w = World(tmp)
    x = w.dbs['x']
    x.saveInstanceInDB(Widget('w1', 'one', 'p'))
    x.saveInstanceInDB(Widget('w1', 'one', 'q'))
    x.saveInstanceInDB(Widget('w2', 'two', 'r'))
    w.submerge('x')
    conn = w.dbs['y'].adapter.connect()
    conn.execute('ALTER TABLE Widget ADD COLUMN _isle_key TEXT')
    conn.execute('ALTER TABLE Widget ADD COLUMN _version INTEGER')
    conn.execute("UPDATE Widget SET size = 'hand', _version = 7, _isle_key = 'base/w1' WHERE id = 'w1'")
    conn.execute("UPDATE Widget SET _version = 0, _isle_key = 'base/w2' WHERE id = 'w2'")
    conn.commit()
    conn.close()
    rep = w.surface('y')
    r = {r['id']: r for r in rows(w.dbs['y'])}
    check('the row at another version is not touched', r['w1']['size'] == 'hand' and r['w1']['_version'] == 7)
    check('both changes to it are held, with the reason', [h['why'][:24] for h in rep['held']]
          == ['the row is at version 7,', 'an earlier change to thi'], str(rep['held']))
    check('the other row is applied', r['w2']['size'] == 'r' and rep['applied'] == 1)
    check('the held changes stay owed to y', w.stack.size()['owedBy'].get('y') == 2, str(w.stack.size()))


def main():
    tmp = tempfile.mkdtemp(prefix='isle-ledger-', dir=os.environ.get('TMPDIR'))
    try:
        for t in (test_off_by_default, test_change_record, test_batch_and_deletion, test_kept_until_all_have_it,
                  test_any_order, test_held):
            t(tempfile.mkdtemp(dir=tmp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'{PASS} passed, {FAIL} failed')
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
