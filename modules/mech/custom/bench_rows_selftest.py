"""
@module mech.custom.bench_rows_selftest

The replacement proof for the Bench's private SQLite store: with POLARI_BENCH_STORE=rows and a stub object tree,

  bench suite       every AssemblyBenchTest (custom/assembly_bench_selftest) runs on the mech-bench-* analyses over
                    rows (custom/bench_client; the bench_api door was retired 2026-12-09)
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
from mech.custom.assembly_bench_selftest import AssemblyBenchTest, rack  # noqa: F401  (runs here too)

ROWS = {'POLARI_BENCH_STORE': 'rows'}


def _tree():
    return SimpleNamespace(objectTables={})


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
