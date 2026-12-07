"""
@module mech.custom.library_rows_selftest

The replacement proof for the read-only parts-library doors (category_api, implementation_api): the two door suites
run UNCHANGED with their falcon client swapped for LibraryClient, which answers every door call from the
mech-library-* analyses and the rows mech-run-library-refresh wrote (what GET /MechLibrary* serves) - no door at all.

  categories suite        custom/mechanical_categories_selftest.MechanicalCategoryTests
  implementations suite   custom/implementation_groups_selftest.ImplementationGroupTests
  row contract            refresh lists rows; a later refresh unlists what the package dropped (no delete);
                          a package that fails validation lists nothing (fail closed); seeds declared

Run: PYTHONPATH=.:modules python3 -m mech.custom.library_rows_selftest
"""
import base64
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from mech.custom import library_rows as lib
from mech.custom.mechanical_categories_selftest import MechanicalCategoryTests
from mech.custom.implementation_groups_selftest import ImplementationGroupTests


class _Result:
    def __init__(self, status, payload=None, content=b'', content_type='', headers=None):
        self.status_code, self.json, self.content = status, payload, content
        self.content_type, self.headers = content_type, headers or {}


class LibraryClient:
    """Test-only: answers the library suites' door calls by running the mech-library-* analyses against a stub object
    tree, and the two listing doors from rows (refresh, then the rows rebuilt into the door's payload)."""

    def __init__(self):
        self.m = SimpleNamespace(objectTables={})

    def _download(self, out, extra=None):
        if not out['ok']:
            return _Result(out['status'], {'ok': False, 'error': out['error']})
        data = out['text'].encode('utf-8') if 'text' in out else base64.b64decode(out['data_base64'])
        return _Result(200, None, data, out['content_type'],
                       {'content-disposition': 'attachment; filename="%s"' % out['filename'], **(extra or {})})

    def simulate_get(self, path, **_):
        rest = path.strip('/').split('/')[2:]
        if rest == ['part-categories']:
            out = lib.refresh_library(self.m)['categories']
            return _Result(200, lib.categories_view(self.m)) if out['ok'] else _Result(503, {'ok': False, 'error': out['error']})
        if rest == ['implementations']:
            out = lib.refresh_library(self.m)['implementations']
            return _Result(200, lib.implementations_view(self.m)) if out['ok'] else _Result(503, {'ok': False, 'error': out['error']})
        if rest[0] == 'part-categories' and rest[2] == 'definitions':
            return self._download(lib.library_definition(self.m, category=rest[1], definition=rest[3]))
        if rest[0] == 'implementations' and rest[2] == 'assets':
            out = lib.library_asset(self.m, group=rest[1], implementation=rest[3])
            return self._download(out, {'etag': '"%s"' % out.get('sha256', '')})
        raise AssertionError('no analysis answers GET %s' % path)


class CategoriesOnRows(MechanicalCategoryTests):
    def client(self):
        return LibraryClient()


class _FalconSwap:
    """The implementation suite builds its falcon app inline; swap the door class for one whose client is rows."""
    def setUp(self):
        super().setUp()
        import falcon.testing
        patcher = patch.object(falcon.testing, 'TestClient', lambda app: LibraryClient())
        patcher.start()
        self.addCleanup(patcher.stop)


class ImplementationsOnRows(_FalconSwap, ImplementationGroupTests):
    pass


class RowContractTest(MechanicalCategoryTests):
    def refresh(self, tree):
        with patch.dict(os.environ, {'POLARI_MECHANICAL_LIBRARY_DIR': str(self.root), 'POLARI_PART_IMPLEMENTATIONS_DIR': ''}):
            return lib.refresh_library(tree)

    def listed(self, tree, cls):
        return sorted(r['name'] for r in tree.objectTables.get(cls, {}).values() if r['listed'] == 'yes')

    def test_refresh_lists_rows_then_unlists_without_delete(self):
        tree = SimpleNamespace(objectTables={})
        out = self.refresh(tree)
        self.assertEqual((out['ok'], out['categories']['parts'], out['categories']['definitions']), (True, 3, 1))
        self.assertEqual(self.listed(tree, 'MechLibrarySourcePart'), ['pd-101', 'pd-102', 'pd-103'])
        self.assertEqual(self.listed(tree, 'MechLibraryDefinition'), ['spacer-definition'])
        self.assertEqual(len(self.listed(tree, 'MechLibraryCategory')), 7)
        self.assertEqual(tree.objectTables['MechLibrarySourcePart']['pd-101']['status'], 'math-defined')
        # the package drops part 103 and the definition: rows stay, unlisted
        self.inventory['parts'] = [p for p in self.inventory['parts'] if p['source_pd'] != 103]
        self.write_inventory()
        self.manifest['definitions'] = []
        self.write_catalog()
        self.refresh(tree)
        self.assertEqual(self.listed(tree, 'MechLibrarySourcePart'), ['pd-101', 'pd-102'])
        self.assertIn('pd-103', tree.objectTables['MechLibrarySourcePart'])
        self.assertEqual(self.listed(tree, 'MechLibraryDefinition'), [])
        self.assertEqual(tree.objectTables['MechLibrarySourcePart']['pd-101']['status'], 'needs-definition')
        self.assertEqual(tree.objectTables['MechLibrarySourcePart']['pd-103']['listed_under'], '')
        self.assertEqual(tree.objectTables['MechLibrarySourcePart']['pd-101']['listed_under'], 'fasteners')

    def test_failed_validation_lists_nothing(self):
        tree = SimpleNamespace(objectTables={})
        self.refresh(tree)
        self.definition['source_pds'] = [201]                   # binds an excluded part: the door answered 503
        self.write_catalog()
        out = self.refresh(tree)
        self.assertFalse(out['ok'])
        src = tree.objectTables['MechLibrarySource']['categories']
        self.assertEqual((src['ok'], src['error']), (False, lib.CATEGORY_ERROR))
        for cls in ('MechLibraryCategory', 'MechLibrarySourcePart', 'MechLibraryDefinition'):
            self.assertEqual(self.listed(tree, cls), [], cls)
        self.assertIsNone(lib.categories_view(tree))

    def test_seeds_declare_every_operation(self):
        from mech.mech_library_seed import LIBRARY_CLASSES, SEED_LIBRARY_ANALYSES, SEED_LIBRARY_SOLUTIONS
        from mech import mech_library_basis
        self.assertEqual({a['name'] for a in SEED_LIBRARY_ANALYSES},
                         {'mech-library-refresh', 'mech-library-definition', 'mech-library-asset'})
        for a in SEED_LIBRARY_ANALYSES:
            module, fn = a['callable_ref'].split(':')
            self.assertTrue(callable(getattr(__import__(module, fromlist=[fn]), fn)), a['callable_ref'])
        names = {s['name'] for s in SEED_LIBRARY_SOLUTIONS}
        self.assertEqual(names, {'mech-run-library-refresh', 'mech-run-library-definition', 'mech-run-library-asset'})
        for s in SEED_LIBRARY_SOLUTIONS:
            self.assertIn('AnalysisCall', json.dumps(s))
        for c in LIBRARY_CLASSES:
            self.assertTrue(hasattr(mech_library_basis, c))


if __name__ == '__main__':
    unittest.main()
