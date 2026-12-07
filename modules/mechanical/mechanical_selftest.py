"""
@module mechanical.mechanical_selftest

The Mechanical assembly app proves what its manifest claims (the Electronics-app shape: conformance, requires
closure, worker tiles, every page door registered), then takes one real Bench design through the app's doors:

  manifest     validates and conforms (moduleService.manifests), declares only pieces that exist
  closure      every required module is present, and mech's own requires are inside this app's
  engines      the worker engine resolves to a catalog tile that provides it (islemesh, ea-0)
  page         no table reads a custom door (every table is a row class); every action names a seeded solution;
               every class table names a class mech or this app's closure declares; the pieces' in-app routes
  round trip   a rack joint saved through the Bench's own door -> /designs, checks, steps, dof (mobility 2 with
               the default ground; a named ground is used and said so; a foreign ground is refused)

Run: PYTHONPATH=.:modules python3 -m mechanical.mechanical_selftest
"""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import falcon
from falcon.testing import TestClient

from mech.bench_api import AssemblyBenchAPI
from mech.custom.assembly_bench_selftest import rack
from moduleService import manifests

from mechanical.mechanical_api import BASE, PIECES, MechanicalAppAPI, manifest
from mechanical.mechanical_page import SEED_MECHANICAL_PAGE_DISPLAYS


def _items(definition):
    for row in definition['rows'] + [r for tab in definition.get('tabs') or [] for r in tab['rows']]:
        for item in row['items']:
            yield item['id'], item.get('componentProps', {}).get('inputs', {})


def _page():
    return json.loads(SEED_MECHANICAL_PAGE_DISPLAYS[0]['definition'])


class ManifestTest(unittest.TestCase):
    def test_validates_and_conforms(self):
        self.assertEqual(manifests.validate(manifest()), [])
        report = manifests.conform('mechanical')
        self.assertTrue(report['ok'], report['findings'])

    def test_requires_closure(self):
        required = set(manifest()['requires']['modules'])
        for module in required:
            self.assertIsNotNone(manifests.load(module), 'required module %s has no manifest here' % module)
        self.assertLessEqual(set(manifests.load('mech')['requires']['modules']), required,
                             "mech's own requires must be inside the app's closure")

    def test_worker_engines_resolve(self):
        from islemesh.islemesh_catalog import resolve_worker_engines
        workers = manifests.worker_engines(manifest())
        self.assertTrue(workers, 'the app names its CAD worker')
        for result in resolve_worker_engines(workers):
            self.assertTrue(result['ok'], result['refusal'])


class PageTest(unittest.TestCase):
    def setUp(self):
        app = falcon.App()
        MechanicalAppAPI(SimpleNamespace(manager=None, falconServer=app))
        self.router = app._router

    def test_no_table_reads_a_custom_door(self):
        # Every table reads a row class through the generic CRUDE door (Dustin's rule: rows + no-code pages, no
        # custom API). The old /api/mechanical/* doors stay registered (RoundTripTest) until they are ruled out.
        items = list(_items(_page()))
        self.assertTrue(items)
        for item_id, inputs in items:
            self.assertFalse(inputs.get('dataPath'), '%s reads a custom door %s' % (item_id, inputs.get('dataPath')))
            self.assertTrue(inputs.get('className'), '%s names no row class' % item_id)

    def test_every_action_names_a_seeded_solution(self):
        from mech.mech_analysis_seed import SEED_MECH_SOLUTIONS
        from mechanical.mechanical_seed import SEED_MECH_APP_SOLUTIONS
        seeded = {s['name'] for s in SEED_MECH_SOLUTIONS + SEED_MECH_APP_SOLUTIONS}
        actions = [inputs['rowAction'] for _, inputs in _items(_page()) if inputs.get('rowAction')]
        self.assertTrue(actions)
        for action in actions:
            self.assertEqual(action['path'], '/executeSolutionStepped')
            self.assertIn(action['body_template']['solutionName'], seeded)

    def test_every_class_table_is_declared(self):
        declared = set(manifest().get('classes') or [])
        for module in manifest()['requires']['modules']:
            declared |= set(manifests.load(module).get('classes') or [])
        classes = {inputs['className'] for _, inputs in _items(_page()) if inputs.get('className')}
        self.assertTrue(classes)
        self.assertLessEqual(classes, declared)

    def test_pieces_open_in_app(self):
        routes = [route for _, _, route, _, _ in PIECES]
        self.assertEqual(len(routes), len(set(routes)))
        for route in routes:
            self.assertTrue(route.startswith('/') and not route.startswith('//'), route)
        tabs = {tab['key'] for tab in _page()['tabs']}
        for route in routes:
            if route.startswith('/display/mechanical?tab='):
                self.assertIn(route.split('=', 1)[1], tabs)


class RoundTripTest(unittest.TestCase):
    """One design saved through the Bench's own PUT, read back through this app's doors."""
    STORE_ENV = {'POLARI_BENCH_STORE': 'sqlite'}

    @staticmethod
    def make_manager():
        return None

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, POLARI_ASSEMBLY_BENCH_DB=str(Path(temp.name) / 'bench.sqlite'),
                         POLARI_MECHANICAL_LIBRARY_DIR='', **self.STORE_ENV)
        env.start()
        self.addCleanup(env.stop)
        app = falcon.App()
        server = SimpleNamespace(manager=self.make_manager(), falconServer=app)
        AssemblyBenchAPI(server)
        MechanicalAppAPI(server)
        self.client = TestClient(app)

    def save(self, body):
        out = self.client.simulate_put('/api/mech/assembly-bench/designs/' + body['id'],
                                       json=dict(design=body, revision=0))
        self.assertEqual(out.status_code, 200, out.text)

    def rows(self, path, **params):
        out = self.client.simulate_get(BASE + path, params=params)
        self.assertEqual(out.status_code, 200, out.text)
        return out.json['rows']

    def test_saved_design_through_every_door(self):
        self.save(rack())
        [summary] = self.rows('/designs')
        self.assertEqual((summary['id'], summary['occurrences'], summary['joins']), ('rack', 3, 2))
        self.assertEqual((summary['ground'], summary['ground_basis']), ('panel', 'first-occurrence-default'))
        self.assertEqual((summary['mobility'], summary['dof_status'], summary['planned_steps']), (2, 'counted', '2/2'))
        self.assertIs(summary['physically_verified'], False)

        checks = {r['check']: r for r in self.rows('/design-checks', design='rack')}
        self.assertEqual(checks['Joints valid']['result'], 'pass')
        self.assertEqual(checks['Assembly mobility']['result'], '2')
        self.assertEqual(checks['Assembly sequence replays']['result'], 'planned')
        self.assertEqual(checks['Physically verified']['result'], 'no')
        self.assertTrue(all(r['engine'] for r in checks.values()))

        steps = self.rows('/design-steps', design='rack')
        self.assertEqual([s['method'] for s in steps], ['key', 'thread'])
        self.assertEqual(steps[1]['requires'], steps[0]['operation'])
        self.assertFalse(any(s['physically_verified'] for s in steps))

        dof = {r['occurrence']: r for r in self.rows('/design-dof', design='rack')}
        self.assertEqual(set(dof), {'panel', 'insert', 'screw'})
        self.assertTrue(dof['panel']['ground'])
        self.assertEqual(sum(r['ground'] for r in dof.values()), 1)

    def test_named_ground_is_used_and_said(self):
        body = dict(rack(), ground='insert')
        self.save(body)
        [summary] = self.rows('/designs')
        self.assertEqual((summary['ground'], summary['ground_basis']), ('insert', 'named'))
        dof = {r['occurrence']: r for r in self.rows('/design-dof', design='rack')}
        self.assertTrue(dof['insert']['ground'])

    def test_foreign_ground_is_refused(self):
        body = dict(rack(), ground='bracket')
        out = self.client.simulate_put('/api/mech/assembly-bench/designs/rack', json=dict(design=body, revision=0))
        self.assertEqual(out.status_code, 400)
        self.assertIn('ground', out.json['error'])

    def test_no_design_picked_and_unknown_design(self):
        self.assertEqual(self.rows('/design-checks', design=''), [])
        self.assertEqual(self.client.simulate_get(BASE + '/design-checks', params={'design': 'nope'}).status_code, 404)

    def test_pieces_and_engines_answer(self):
        pieces = self.rows('/pieces')
        self.assertEqual([p['id'] for p in pieces], [p[0] for p in PIECES])
        self.assertEqual(next(p for p in pieces if p['id'] == 'bench')['count'], 0)
        engines = {e['engine']: e for e in self.rows('/engines')}
        self.assertEqual(set(engines), {'cad', 'freecad', 'blender'})
        self.assertEqual(engines['cad']['kind'], 'worker')
        self.assertTrue(engines['cad']['state'].startswith(('not deployed on this isle', 'bound')))


if __name__ == '__main__':
    unittest.main()
