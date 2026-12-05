"""selftest_marks - submersible isles sub-3: the submersible-or-constant mark, what blocks turning submersion on, and
the owed-to lists derived from the marks and manifests.

Made-up modules only (a temporary modules folder), so the result does not depend on how the real modules are marked:
  core_res  required by the core            people  nothing required
  shapes    nothing required                gears   requires shapes
  farm      nothing required                town    requires farm

Pinned:
  - unmarked modules block turning submersion on, by name; so does a wrong word in a manifest;
  - a module the core requires cannot be submersible; a constant module cannot require a submersible one;
  - the constant / submersible / unmark commands write the manifest, refuse the two cases above, and can take a mark off again;
  - an isle holds the submersible modules it names, what those require, and every constant module;
  - a change is owed to every other isle that holds the class; a class no module claims is the core's (all isles);
  - a class only one isle holds is not followed at all;
  - the overlap of two isles, in the overlap advisor's words;
  - through the real save path: a half-turned-on isle saves nothing; a turned-on isle records a shared class with
    the owed-to list from the manifests, and leaves a class only it holds alone.

Run:  PYTHONPATH=.:modules python3 polariSubmersion/selftest_marks.py
"""
import contextlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from moduleService import manifests as M
from polariDBmanagement.managedDB import managedDatabase as managedDB
from polariDBmanagement.sqlite_adapter import SqliteAdapter
from polariSubmersion import ledger as L
from polariSubmersion import marks as K

PASS = FAIL = 0
MODULES = {'core_res': ([], ['Resource'], True), 'people': ([], ['Person'], False), 'shapes': ([], ['Shape'], False),
           'gears': (['shapes'], ['Gear'], False), 'farm': ([], ['Field'], False), 'town': (['farm'], ['House'], False)}
GOOD = {'core_res': 'constant', 'people': 'constant', 'shapes': 'submersible', 'gears': 'submersible',
        'farm': 'submersible', 'town': 'submersible'}
SETS = {'main': [], 'x': ['gears'], 'y': ['town', 'shapes']}


def check(label, condition, extra=''):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if condition else (PASS, FAIL + 1)
    print(f'  {"ok" if condition else "FAIL"}: {label}' + (f' {extra}' if extra and not condition else ''))


def refused(fn, *words):
    try:
        fn()
    except L.Refused as e:
        return all(w in str(e) for w in words)
    return False


def write_modules(root, marks=None):
    for pkg, (requires, classes, core) in MODULES.items():
        d = os.path.join(root, pkg)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, '__init__.py'), 'w').close()
        app = {'kind': 'polari-app', 'agentTier': 'member'}
        if marks and marks.get(pkg):
            app['submersion'] = marks[pkg]
        with open(os.path.join(d, M.MANIFEST_NAME), 'w') as fh:
            json.dump({'schema': M.SCHEMA, 'id': pkg, 'package': pkg, 'title': pkg, 'app': app,
                       'requires': {'modules': requires, 'libraries': [], 'engines': []}, 'files': {},
                       'classes': classes, 'coreRequired': core}, fh)


def command(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = K.main(list(argv))
    return code, out.getvalue()


def test_marks(tmp):
    print('[the mark, and what blocks turning submersion on]')
    write_modules(tmp)
    found = K.enable_findings(M.all_manifests())
    check('six unmarked modules block it, by name', len(found) == 1 and found[0].startswith('6 of 6') and 'gears' in found[0], str(found))
    check('the isles cannot be set up while it is blocked', refused(lambda: K.IsleSets(SETS, M.all_manifests()), 'cannot be turned on', 'town'))
    code, out = command('check')
    check('the check command says so and fails', code == 1 and 'BLOCKS: 6 of 6' in out and 'cannot be turned on' in out)

    check('a wrong word in a manifest is a manifest problem', any('app.submersion' in p for p in M.validate(
        dict(M.load('gears'), app={'kind': 'polari-app', 'agentTier': 'member', 'submersion': 'floating'}))))
    check('the two right words and no word are not', not any('submersion' in p for mark in K.MARKS + (None,) for p in M.validate(
        dict(M.load('gears'), app=dict({'kind': 'polari-app', 'agentTier': 'member'}, **({'submersion': mark} if mark else {}))))))

    code, out = command('submersible', 'core_res')
    check('a module the core requires cannot be marked submersible', code == 1 and 'required by the core' in out and not K.mark_of(M.load('core_res')), out)
    code, out = command('constant', 'core_res', 'people', 'gears')
    check('marking writes the manifest', code == 0 and [K.mark_of(M.load(p)) for p in ('core_res', 'people', 'gears')] == ['constant'] * 3, out)
    code, out = command('submersible', 'shapes')
    check('a module a constant one requires cannot be marked submersible', code == 1 and 'gears' in out and not K.mark_of(M.load('shapes')), out)
    code, out = command('unmark', 'gears')
    check('a mark can be taken off', code == 0 and 'submersion' not in M.load('gears')['app'], out)
    code, out = command('submersible', 'shapes', 'farm', 'town')
    check('then it can be', code == 0 and K.mark_of(M.load('shapes')) == 'submersible', out)
    code, out = command('constant', 'gears')
    check('a constant module cannot require a submersible one', code == 1 and 'cannot require' in out and not K.mark_of(M.load('gears')), out)
    code, out = command('submersible', 'gears', 'nothere')
    check('an unknown module is refused, the known one is marked', code == 1 and 'nothere is not a module' in out and K.mark_of(M.load('gears')) == 'submersible')
    check('the word alone, or the old two-word form, changes nothing', command('constant')[0] == 2 and command('mark', 'constant', 'gears')[0] == 2
          and K.mark_of(M.load('gears')) == 'submersible')
    marks = K.survey(M.all_manifests())
    check('the survey: two constant, four submersible, none unmarked',
          (marks['constant'], marks['submersible'], marks['unmarked']) == (['core_res', 'people'], ['farm', 'gears', 'shapes', 'town'], []), str(marks))
    code, out = command('check')
    check('now the check passes', code == 0 and 'can be turned on' in out and 'BLOCKS' not in out, out)
    code, out = command('list')
    check('the list command shows each group and what a module requires', code == 0 and 'constant (2):' in out and 'unmarked (0)' in out and 'requires shapes' in out, out)

    # a mark set by hand in a file, around the command, is still caught when submersion is turned on
    hand = M.load('shapes')
    hand['app']['submersion'] = 'constant'
    M.write('shapes', hand)
    hand = M.load('people')
    hand['requires']['modules'] = ['town']
    M.write('people', hand)
    found = K.enable_findings(M.all_manifests())
    check('hand edits that break the rules still block it', len(found) == 1 and found[0].startswith('town is required by people'), str(found))


def test_isle_sets(tmp):
    print('[which isles hold what, and who a change is owed to]')
    write_modules(tmp, GOOD)
    manifests = M.all_manifests()
    sets = K.IsleSets(SETS, manifests)
    check('an isle holds what it names and what that requires', (sets.submersible_of('main'), sets.submersible_of('x'), sets.submersible_of('y'))
          == ([], ['gears', 'shapes'], ['farm', 'shapes', 'town']))
    check('and every constant module', sets.modules_of('main') == ['core_res', 'people'] and sets.modules_of('x') == ['core_res', 'gears', 'people', 'shapes'])
    check('who holds a class', (sets.holders('Gear'), sets.holders('Shape'), sets.holders('Field'), sets.holders('Person'))
          == (['x'], ['x', 'y'], ['y'], ['main', 'x', 'y']))
    check('a class no module claims is the core\'s: every isle', sets.holders('SomeCoreClass') == ['main', 'x', 'y'])
    check('a class only one isle holds is not followed', not sets.tracks('Gear', 'x') and not sets.tracks('Field', 'y'))
    check('a shared class is followed on the isles that hold it, and only there',
          sets.tracks('Shape', 'x') and sets.tracks('Shape', 'y') and not sets.tracks('Shape', 'main') and sets.tracks('Person', 'main'))
    led = sets.ledger('x', cause='run-1')
    check('the ledger of an isle: owed to every other holder', (led.owed('Shape'), led.owed('Person'), led.owed('Gear'), led.owed('SomeCoreClass'))
          == (['y'], ['main', 'y'], [], ['main', 'y']) and led.tracks('Shape') and not led.tracks('Gear') and led.cause == 'run-1')
    check('the classes a swap moves', (sets.submersible_classes('main'), sets.submersible_classes('x'), sets.submersible_classes('y'))
          == ([], ['Gear', 'Shape'], ['Field', 'House', 'Shape']))
    check('overlap of two isles', (sets.overlap('x', 'y'), sets.overlap('main', 'x')) == (['Person', 'Resource', 'Shape'], ['Person', 'Resource']), str(sets.overlap('x', 'y')))
    from simulationLocks.overlap_advisor import normalize_write_item
    check('the write set is in the advisor\'s words', all(normalize_write_item(i) == i for i in sets.write_set('y')) and len(sets.write_set('y')) == 5)

    check('no main isle is refused', refused(lambda: K.IsleSets({'x': []}, manifests), 'main'))
    check('naming a constant module is refused', refused(lambda: K.IsleSets({'main': [], 'x': ['people']}, manifests), 'people', 'constant'))
    check('naming an unknown module is refused', refused(lambda: K.IsleSets({'main': ['nothere']}, manifests), 'nothere'))
    check('an isle name that is not a plain word is refused', refused(lambda: K.IsleSets({'main': [], 'a/b': []}, manifests), 'a/b'))
    check('an isle that is not one of them is refused', refused(lambda: sets.ledger('z'), "'z'"))

    env = {'POLARI_ISLE_NAME': 'y', K.SETS_ENV: json.dumps(SETS)}
    check('from the environment, read from the module folder', L.Ledger.from_env(env).owed('Shape') == ['x'])
    check('a name without the sets is refused', refused(lambda: L.Ledger.from_env({'POLARI_ISLE_NAME': 'y'}), K.SETS_ENV))
    check('sets that are not JSON are refused', refused(lambda: L.Ledger.from_env({'POLARI_ISLE_NAME': 'y', K.SETS_ENV: '{'}), 'not JSON'))
    code, out = command('sets', json.dumps(SETS))
    check('the sets command counts it', code == 0 and 'constant modules on every isle: 2' in out and 'x and y share 1 submersible classes' in out
          and 'main and x share 0 submersible classes' in out, out)
    code, out = command('sets', json.dumps({'x': []}))
    check('and says why a set is refused', code == 1 and out.startswith('REFUSED'), out)


class Shape:
    def __init__(self, id, name):
        self.id, self.name = id, name


class Gear(Shape):
    pass


class NoCache:
    def getTable(self, *a): return None
    def setTable(self, *a): pass
    def invalidateTable(self, *a): pass


def isle_db(tmp, isle):
    conn = sqlite3.connect(os.path.join(tmp, isle + '.db'))
    for table in ('Shape', 'Gear'):
        conn.execute(f'CREATE TABLE {table} (id TEXT PRIMARY KEY, name TEXT)')
    conn.commit()
    conn.close()
    db = managedDB.__new__(managedDB)
    db.__dict__.update({'name': isle, 'Path': tmp, 'isRemote': False, 'tables': ['Shape', 'Gear'], 'manager': None,
                        '_instanceScope': '', '_adapter': SqliteAdapter(isle, tmp)})
    return db


def table(db, name):
    conn = db.adapter.connect()
    try:
        cur = conn.cursor()
        cur.execute(f'SELECT * FROM {name}')
        return L._rows(cur)
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()


def test_save_path(tmp):
    print('[through the real save path]')
    mods = os.path.join(tmp, 'modules')
    M._MODULES = mods
    write_modules(mods)
    os.environ.update({'POLARI_ISLE_NAME': 'x', K.SETS_ENV: json.dumps(SETS)})
    try:
        half = isle_db(tmp, 'half')
        check('named but unmarked: a save is refused', half.saveInstanceInDB(Shape('s1', 'square')) is False)
        check('and nothing was written', not table(half, 'Shape') and not table(half, L.DELTA_TABLE))
        check('the whole-class write is refused too', half.saveClassBatch('Shape', [Shape('s1', 'square')])[0] is False and not table(half, 'Shape'))

        write_modules(mods, GOOD)
        x = isle_db(tmp, 'x')
        check('marked: a shared class saves', x.saveInstanceInDB(Shape('s1', 'square')) is True)
        d = table(x, L.DELTA_TABLE)
        check('with a change record owed to the other holder, from the manifests', len(d) == 1 and (d[0]['class_name'], json.loads(d[0]['owed'])) == ('Shape', ['y']), str(d))
        check('and the row carries its key and version', (table(x, 'Shape')[0][L.KEY], table(x, 'Shape')[0][L.VERSION]) == ('x/s1', 1))
        check('a class only this isle holds saves as it always did', x.saveInstanceInDB(Gear('g1', 'spur')) is True
              and list(table(x, 'Gear')[0]) == ['id', 'name'] and len(table(x, L.DELTA_TABLE)) == 1)
    finally:
        os.environ.pop('POLARI_ISLE_NAME', None)
        os.environ.pop(K.SETS_ENV, None)


def main():
    managedDB.cache = property(lambda self: NoCache())
    real = M._MODULES
    tmp = tempfile.mkdtemp(prefix='isle-marks-', dir=os.environ.get('TMPDIR'))
    try:
        for t in (test_marks, test_isle_sets):
            M._MODULES = tempfile.mkdtemp(dir=tmp)
            t(M._MODULES)
        test_save_path(tempfile.mkdtemp(dir=tmp))
    finally:
        M._MODULES = real
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'{PASS} passed, {FAIL} failed')
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
