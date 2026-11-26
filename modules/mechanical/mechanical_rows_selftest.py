"""
@module mechanical.mechanical_rows_selftest

The replacement proof for the custom /api/mechanical/* doors: the app's two engines (custom/app_engine, seeded as
AnalysisDefinition + SolutionDefinition rows) persist rows that equal, field for field, what each door answered for
the same saved Bench designs. Until this passes the doors stay the page's source.

  parity      rack (default ground) and rack with a named ground: designs/checks/steps/dof doors == the rows
  pieces      MechAppPiece rows == /pieces; MechAppEngine rows == /engines
  refusals    no design / unknown design -> ok False with the reason; nothing written
  revisions   re-saving a design (rev 1 -> 2) adds rows under the new check_key and keeps rev 1's rows as history
  seeds       every analysis names a callable that imports; every solution's AnalysisCall names a seeded analysis

Run: PYTHONPATH=.:modules python3 -m mechanical.mechanical_rows_selftest
"""
import importlib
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

from mechanical.custom import app_engine
from mechanical.mechanical_api import BASE, MechanicalAppAPI
from mechanical.mechanical_seed import SEED_MECH_APP_ANALYSES, SEED_MECH_APP_SOLUTIONS, SEED_MECH_APP_PIECES


def _rows_of(manager, cls, **match):
    table = manager.objectTables.get(cls) or {}
    return [r for r in table.values() if all(r.get(k) == v for k, v in match.items())]


class Harness(unittest.TestCase):
    #: the app engine reads MechBenchDesign rows, so the doors it is compared with must read them too
    STORE_ENV = {'POLARI_BENCH_STORE': 'rows'}

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, POLARI_ASSEMBLY_BENCH_DB=str(Path(temp.name) / 'bench.sqlite'),
                         POLARI_MECHANICAL_LIBRARY_DIR='', **self.STORE_ENV)
        env.start()
        self.addCleanup(env.stop)
        app = falcon.App()
        self.mgr = SimpleNamespace(objectTables={})
        server = SimpleNamespace(manager=self.mgr if self.STORE_ENV else None, falconServer=app)
        AssemblyBenchAPI(server)
        MechanicalAppAPI(server)
        self.client = TestClient(app)

    def save(self, body, revision=0):
        out = self.client.simulate_put('/api/mech/assembly-bench/designs/' + body['id'],
                                       json=dict(design=body, revision=revision))
        self.assertEqual(out.status_code, 200, out.text)

    def door(self, path, **params):
        out = self.client.simulate_get(BASE + path, params=params)
        self.assertEqual(out.status_code, 200, out.text)
        return out.json['rows']


class ParityTest(Harness):
    def assert_design_parity(self, key):
        [summary] = [d for d in self.door('/designs') if d['id'] == key]
        self.assertTrue(app_engine.refresh_app(self.mgr)['ok'])
        result = app_engine.check_design(self.mgr, design=key)
        self.assertTrue(result['ok'], result)
        ck = app_engine.revision_key(key, summary['revision'])

        [row] = _rows_of(self.mgr, 'MechDesignSummary', design_ref=key)
        self.assertEqual(row['check_key'], ck)
        for door_field, row_field in (('id', 'design_ref'), ('name', 'display_name'), ('revision', 'revision'),
                                      ('occurrences', 'occurrences'), ('joins', 'joins'), ('ground', 'ground'),
                                      ('ground_basis', 'ground_basis'), ('planned_steps', 'planned_steps'),
                                      ('mobility', 'mobility'), ('dof_status', 'dof_status'),
                                      ('physically_verified', 'physically_verified')):
            self.assertEqual(row[row_field], summary[door_field], door_field)

        checks = sorted(_rows_of(self.mgr, 'MechDesignCheck', check_key=ck), key=lambda r: r['position'])
        self.assertEqual([{k: r[k] for k in ('check', 'result', 'detail', 'engine')} for r in checks],
                         self.door('/design-checks', design=key))

        steps = sorted(_rows_of(self.mgr, 'MechDesignStep', check_key=ck), key=lambda r: r['sequence'])
        door_steps = self.door('/design-steps', design=key)
        self.assertEqual([{k: r[k] for k in door_steps[0]} for r in steps], door_steps)

        dof = {r['occurrence']: r for r in _rows_of(self.mgr, 'MechDesignFreedom', check_key=ck)}
        door_dof = self.door('/design-dof', design=key)
        self.assertEqual(set(dof), {d['occurrence'] for d in door_dof})
        for d in door_dof:
            r = dof[d['occurrence']]
            self.assertEqual((r['part'], r['ground'], r['rigid_group'], r['free'], r['free_count'], r['unintended']),
                             (d['part'], d['ground'], d['group'], d['free'], d['free_count'], d['unintended']))
        return checks, steps, dof

    def test_default_ground_parity(self):
        self.save(rack())
        checks, steps, dof = self.assert_design_parity('rack')
        # hand-checked against mechanical_selftest's own expectations for the same design
        by = {c['check']: c['result'] for c in checks}
        self.assertEqual((by['Joints valid'], by['Assembly mobility'], by['Physically verified']), ('pass', '2', 'no'))
        self.assertEqual([s['method'] for s in steps], ['key', 'thread'])
        self.assertTrue(dof['panel']['ground'])

    def test_named_ground_parity(self):
        self.save(dict(rack(), ground='insert'))
        _, _, dof = self.assert_design_parity('rack')
        self.assertTrue(dof['insert']['ground'])

    def test_pieces_and_engines_parity(self):
        self.save(rack())
        app_engine.refresh_app(self.mgr)
        pieces = sorted(_rows_of(self.mgr, 'MechAppPiece'), key=lambda r: r['position'])
        door = self.door('/pieces')
        self.assertEqual([(r['name'], r['title'], r['what'], r['route'], r['count_key']) for r in pieces],
                         [(d['id'], d['piece'], d['what'], d['route'], d['counts']) for d in door])
        self.assertEqual([r['count'] for r in pieces], [d['count'] if d['count'] is not None else -1 for d in door])
        self.assertEqual(next(r for r in pieces if r['name'] == 'bench')['count'], 1)
        engines = {r['engine']: r for r in _rows_of(self.mgr, 'MechAppEngine')}
        for d in self.door('/engines'):
            r = engines[d['engine']]
            self.assertEqual((r['kind'], r['location'], r['state'], r['used_for']),
                             (d['kind'], d['where'], d['state'], d['used_for']))
        # the seeded piece rows are the same pieces (count undetermined until a refresh)
        self.assertEqual([p['name'] for p in SEED_MECH_APP_PIECES], [r['name'] for r in pieces])
        self.assertTrue(all(p['count'] == -1 for p in SEED_MECH_APP_PIECES))


class RefusalAndRevisionTest(Harness):
    def test_refusals_write_nothing(self):
        self.assertFalse(app_engine.check_design(self.mgr, design='')['ok'])
        out = app_engine.check_design(self.mgr, design='nope')
        self.assertFalse(out['ok'])
        self.assertIn('nope', out['refusal'])
        self.assertEqual(self.mgr.objectTables, {})

    def test_new_revision_keeps_history(self):
        self.save(rack())
        app_engine.check_design(self.mgr, design='rack')
        [first] = _rows_of(self.mgr, 'MechDesignSummary', design_ref='rack')
        old_key, old_checks = first['check_key'], len(_rows_of(self.mgr, 'MechDesignCheck'))
        self.save(dict(rack(), ground='insert'), revision=first['revision'])
        app_engine.check_design(self.mgr, design='rack')
        [summary] = _rows_of(self.mgr, 'MechDesignSummary', design_ref='rack')     # one summary, now current
        self.assertNotEqual(summary['check_key'], old_key)
        self.assertEqual(len(_rows_of(self.mgr, 'MechDesignCheck', check_key=old_key)), old_checks)
        self.assertEqual(len(_rows_of(self.mgr, 'MechDesignCheck', check_key=summary['check_key'])), old_checks)
        self.assertEqual(summary['ground'], 'insert')


class SeedTest(unittest.TestCase):
    def test_analyses_resolve_and_solutions_call_them(self):
        names = {a['name'] for a in SEED_MECH_APP_ANALYSES}
        for a in SEED_MECH_APP_ANALYSES:
            mod, fn = a['callable_ref'].split(':')
            self.assertTrue(callable(getattr(importlib.import_module(mod), fn)), a['callable_ref'])
        self.assertEqual({s['name'] for s in SEED_MECH_APP_SOLUTIONS},
                         {'mech-run-app-refresh', 'mech-run-design-check'})
        by_solution = {'mech-run-app-refresh': 'mech-app-refresh', 'mech-run-design-check': 'mech-design-check'}
        for s in SEED_MECH_APP_SOLUTIONS:
            graph = s['definition']
            self.assertIn('AnalysisCall', graph, s['name'])
            self.assertIn('"%s"' % by_solution[s['name']], graph, s['name'])
            self.assertIn(by_solution[s['name']], names)


if __name__ == '__main__':
    unittest.main()
