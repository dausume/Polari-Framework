"""
@module mech.custom.bench_rows_selftest

The replacement proof for the Bench's private SQLite store: with POLARI_BENCH_STORE=rows and a stub object tree,

  bench suite       every AssemblyBenchTest (custom/assembly_bench_selftest) passes unchanged, twice: through the
                    doors on POLARI_BENCH_STORE=rows, and answered by the mech-bench-* analyses (no door at all)
  app suites        mechanical_selftest.RoundTripTest and mechanical_rows_selftest pass unchanged
  script parity     one operation script (save, conflicting save, re-save with fewer parts, generated definitions,
                    used_by, live fixtures, restore_catalog, load) gives identical answers from both backends
  migration         import_sqlite copies a SQLite store into rows (designs, uses, generated entries), is idempotent,
                    and never lowers a newer row revision
  knob              no manager under rows -> RuntimeError naming the knob; an unknown knob value -> ValueError

Run: PYTHONPATH=.:modules python3 -m mech.custom.bench_rows_selftest
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from mech.custom import bench_rows, bench_store as store
from mech.custom.assembly_bench_selftest import AssemblyBenchTest, rack

ROWS = {'POLARI_BENCH_STORE': 'rows'}


def _tree():
    return SimpleNamespace(objectTables={})


class BenchSuiteOnRows(AssemblyBenchTest):
    STORE_ENV = ROWS
    make_manager = staticmethod(_tree)


class _Result:
    def __init__(self, status, payload=None, text=''):
        self.status_code, self.json, self.text = status, payload, text or ('' if payload is None else str(payload))


class AnalysisClient:
    """Test-only: answers the Bench suite's door calls by running the mech-bench-* analyses (custom/bench_analyses)
    against the object tree, and the two read doors from MechBenchDesign rows (what GET /MechBenchDesign serves).
    The suite then proves the analyses behave exactly like the doors they replace."""

    def __init__(self, manager):
        from mech.custom import bench_analyses as a
        self.a, self.m = a, manager

    @staticmethod
    def _answer(result):
        result = dict(result)
        if result.pop('ok'):
            return _Result(200, result)
        return _Result(result.pop('status'), {'error': result['error']})

    def _route(self, method, path, body):
        from mech.custom.assembly_bench_selftest import BASE
        from mech.custom.bench_design import process_plan, short_id
        rest = path[len(BASE):].strip('/').split('/')
        if rest[0] == 'parts' and len(rest) == 1:
            return self._answer(self.a.bench_parts(self.m))
        if rest[0] == 'parts' and len(rest) == 3 and rest[2] == 'cad':
            out = self.a.bench_cad(self.m, part=rest[1])
            return _Result(200, None, out['text']) if out['ok'] else self._answer(out)
        if rest[0] == 'parts':
            return self._answer(self.a.bench_inspect(self.m, part=rest[1],
                                                     fixtures=(body or {}).get('fixtures') if method == 'POST' else None))
        if rest == ['fixture']:
            return self._answer(self.a.bench_fixture(self.m, params=body))
        if rest == ['compile']:
            return self._answer(self.a.bench_compile(self.m, design=body))
        if rest == ['replay']:
            return self._answer(self.a.bench_replay(self.m, design=body))
        if rest == ['designs']:
            return _Result(200, {'designs': bench_rows.saved(self.m)})
        if rest[0] == 'designs' and method == 'GET':
            try:
                snap = bench_rows.load(self.m, short_id(rest[1]))
            except KeyError:
                return _Result(404, {'error': 'Assembly not found.'})
            return _Result(200, {**snap, 'process': process_plan(snap['objects'])})
        if rest[0] == 'designs' and method == 'PUT':
            design = (body or {}).get('design')
            if not isinstance(design, dict) or design.get('id') != short_id(rest[1]):
                return _Result(400, {'error': 'Assembly identity mismatch.'})
            return self._answer(self.a.bench_save(self.m, design=design, revision=(body or {}).get('revision')))
        raise AssertionError('no analysis answers %s %s' % (method, path))

    def simulate_get(self, path, params=None, **_):
        return self._route('GET', path, None)

    def simulate_post(self, path, json=None, **_):
        return self._route('POST', path, json)

    def simulate_put(self, path, json=None, **_):
        return self._route('PUT', path, json)


class BenchSuiteOnAnalyses(AssemblyBenchTest):
    """The whole Bench suite, unchanged, answered by the mech-bench-* analyses instead of the doors."""

    def setUp(self):
        super().setUp()
        self.manager = _tree()
        self.client = AnalysisClient(self.manager)


try:
    from mechanical.mechanical_selftest import RoundTripTest
    from mechanical import mechanical_rows_selftest as app_rows

    class MechanicalRoundTripOnRows(RoundTripTest):
        STORE_ENV = ROWS
        make_manager = staticmethod(_tree)

    class MechanicalParityOnRows(app_rows.ParityTest):
        STORE_ENV = ROWS

    class MechanicalRefusalsOnRows(app_rows.RefusalAndRevisionTest):
        STORE_ENV = ROWS
except ImportError:                                  # mechanical not downloaded: the bench suite still proves rows
    pass


def _script(manager):
    """The same operations against whichever backend the env selects; returns every answer."""
    out = []
    d = rack()
    objects = {'MechAssembly': [{'name': 'a'}]}
    gen = [('MechPartVariant', {'name': 'printed-screw~abc', 'k': 1}), ('MechFeature', {'name': 'f~1', 'k': 2})]
    out.append(store.save(d, objects, 0, gen, manager=manager))
    try:
        store.save(d, objects, 0, manager=manager)
        out.append('no conflict')
    except store.RevisionConflict as exc:
        out.append('conflict: %s' % exc)
    d2 = dict(d, parts=[p for p in d['parts'] if p['id'] != 'screw'],
              steps=[s for s in d['steps'] if 'screw' not in (s['a'], s['b'])])
    d2['parts'].append(dict(d['parts'][0], id='fixture', part='printed-screw~abc'))
    out.append(store.save(d2, objects, 1, [('MechPartVariant', {'name': 'printed-screw~abc', 'k': 99})],
                          manager=manager))
    other = dict(rack(), id='other', name='Another rack')
    out.append(store.save(other, objects, 0, manager=manager))
    out.append(store.saved(manager=manager))
    for part in sorted({p['part'] for p in d['parts'] + d2['parts']}):
        out.append((part, store.used_by(part, manager=manager)))
    out.append(sorted(store.live_fixture_ids(manager=manager)))
    cat = SimpleNamespace(parts={}, features={})
    store.restore_catalog(cat, manager=manager)
    out.append((cat.parts, cat.features))
    out.append(store.load('rack', manager=manager))
    try:
        store.load('nope', manager=manager)
        out.append('found nope')
    except KeyError:
        out.append('KeyError nope')
    return out


class ParityAndMigrationTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = str(Path(temp.name) / 'bench.sqlite')

    def run_with(self, backend, manager, db=None):
        with patch.dict(os.environ, POLARI_BENCH_STORE=backend, POLARI_ASSEMBLY_BENCH_DB=db or self.db):
            return _script(manager)

    def test_script_parity(self):
        sql = self.run_with('sqlite', None)
        rows = self.run_with('rows', _tree())
        self.assertEqual(len(sql), len(rows))
        for i, (a, b) in enumerate(zip(sql, rows)):
            self.assertEqual(a, b, 'answer %d differs' % i)
        # hand-checked: two saves of rack -> revision 2; the conflicting save refused; generated entry kept first
        self.assertEqual((sql[0], sql[2], sql[3]), (1, 2, 1))
        self.assertTrue(sql[1].startswith('conflict'))
        self.assertEqual(sql[-3][0]['printed-screw~abc'], {'name': 'printed-screw~abc', 'k': 1})

    def test_import_sqlite(self):
        self.run_with('sqlite', None)                       # fill the SQLite store
        tree = _tree()
        with patch.dict(os.environ, POLARI_ASSEMBLY_BENCH_DB=self.db):
            first = bench_rows.import_sqlite(tree)
            again = bench_rows.import_sqlite(tree)
            with patch.dict(os.environ, POLARI_BENCH_STORE='sqlite'):
                want = (store.saved(), store.load('rack'), store.used_by('printed-screw~abc'),
                        sorted(store.live_fixture_ids()))
            with patch.dict(os.environ, POLARI_BENCH_STORE='rows'):
                got = (store.saved(manager=tree), store.load('rack', manager=tree),
                       store.used_by('printed-screw~abc', manager=tree), sorted(store.live_fixture_ids(manager=tree)))
                # a newer row revision is never lowered by a later import
                store.save(store.load('rack', manager=tree)['design'], {}, 2, manager=tree)
            third = bench_rows.import_sqlite(tree)
        self.assertEqual((first['imported'], first['generated']), (['other', 'rack'], 2))
        self.assertEqual((again['imported'], again['skipped'], again['generated']), ([], ['other', 'rack'], 0))
        self.assertEqual(want, got)
        self.assertIn('rack', third['skipped'])
        with patch.dict(os.environ, POLARI_BENCH_STORE='rows'):
            self.assertEqual(store.load('rack', manager=tree)['revision'], 3)

    def test_knob_refusals(self):
        with patch.dict(os.environ, POLARI_BENCH_STORE='rows'):
            with self.assertRaises(RuntimeError) as ctx:
                store.saved()
            self.assertIn('POLARI_BENCH_STORE', str(ctx.exception))
        with patch.dict(os.environ, POLARI_BENCH_STORE='files'):
            with self.assertRaises(ValueError):
                store.saved()


if __name__ == '__main__':
    unittest.main()
