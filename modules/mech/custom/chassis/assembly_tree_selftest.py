"""Tree progression and reference safety tests, using explicitly synthetic parts."""
import copy
import json
import unittest
from .assembly_tree import SCHEMA, AssemblyRun, validate
from .checklist import digest
from .checklist_selftest import specimen


def tree(plan):
    def node(name, steps, children=(), prepared=None, installed=()):
        return {'id': name, 'step_refs': list(steps), 'children': list(children),
                'prepared_step_ref': prepared, 'installed_step_refs': list(installed)}
    return {'schema': SCHEMA, 'root_ref': 'root', 'plan_sha256': digest(plan),
            'nodes': [node('root', ['parts', 'join', 'inspect'], ['left-module', 'right-module']),
                      node('left-module', ['left'], prepared='left', installed=['join']),
                      node('right-module', ['right'], prepared='right', installed=['join'])]}


class AssemblyTreeTests(unittest.TestCase):
    def run_fixture(self):
        p = specimen()
        return AssemblyRun(tree(p), p, run_id='test-only')

    def test_prepared_is_not_installed_and_join_waits_for_both(self):
        r = self.run_fixture()
        for step in ['parts', 'left']:
            r.complete(step, actor='test')
        left = r.progress()['left-module']
        self.assertTrue(left['prepared'])
        self.assertFalse(left['installed'])
        self.assertEqual(left['state'], 'complete')
        self.assertNotEqual(r.progress()['root']['state'], 'complete')
        with self.assertRaises(ValueError):
            r.complete('join', actor='test')
        r.complete('right', actor='test')
        r.complete('join', actor='test')
        self.assertTrue(r.progress()['left-module']['installed'])
        self.assertEqual(r.progress()['root']['next_step_refs'], ['inspect'])
        self.assertFalse(r.progress('observation')['left-module']['prepared'])

    def test_rework_rolls_up_and_survives_restore(self):
        r = self.run_fixture()
        for name in r.session.steps:
            r.complete(name, actor='test')
        self.assertEqual(r.progress()['root']['state'], 'complete')
        r.reopen('left', actor='test', note='replace fixture module')
        self.assertFalse(r.progress()['left-module']['prepared'])
        self.assertFalse(r.progress()['right-module']['installed'])
        self.assertTrue(r.progress()['right-module']['prepared'])
        p = specimen()
        snap = json.loads(json.dumps(r.snapshot()))
        restored = AssemblyRun.restore(tree(p), p, snap)
        self.assertEqual(r.snapshot(), restored.snapshot())
        self.assertEqual(restored.run_id, 'test-only')

    def test_tree_topology_and_step_partition(self):
        p = specimen()
        for mutation in ('cycle', 'shared', 'missing-step', 'duplicate-step', 'orphan', 'bad-install'):
            t = tree(p)
            if mutation == 'cycle': t['nodes'][1]['children'] = ['root']
            elif mutation == 'shared': t['nodes'][2]['children'] = ['left-module']
            elif mutation == 'missing-step': t['nodes'][0]['step_refs'].remove('inspect')
            elif mutation == 'duplicate-step': t['nodes'][1]['step_refs'].append('parts')
            elif mutation == 'orphan': t['nodes'].append({'id': 'unused'})
            elif mutation == 'bad-install': t['nodes'][1]['installed_step_refs'] = ['right']
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate(t, p)

    def test_pins_and_derived_progress(self):
        p = specimen(); t = tree(p); r = self.run_fixture()
        snap = r.snapshot()
        snap['progress']['review']['root']['state'] = 'complete'
        self.assertNotEqual(AssemblyRun.restore(t, p, snap).progress()['root']['state'], 'complete')
        changed = copy.deepcopy(t); changed['nodes'][0]['label'] = 'new revision'
        with self.assertRaisesRegex(ValueError, 'migration'):
            AssemblyRun.restore(changed, p, snap)
        p['variant'] = 'new variant'
        with self.assertRaisesRegex(ValueError, 'pin'):
            validate(t, p)

    def test_run_independence(self):
        a, b = self.run_fixture(), self.run_fixture()
        a.complete('parts', actor='test')
        self.assertEqual(b.progress()['root']['completed_steps'], 0)


if __name__ == '__main__':
    unittest.main()
