"""Portable binding package controls with synthetic, unqualified geometry."""
import json
from pathlib import Path
import tempfile
import unittest
from .assembly_package import (AssetStore, SCHEMA, assess, definition_revision,
                               key, load_package, write)
from .assembly_tree import AssemblyRun
from .assembly_tree_selftest import tree
from .checklist_selftest import specimen
from .representation_bindings import bind


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        # Geometry validity is deliberately outside binding validation.
        source = self.root / 'test.stl'; source.write_text('solid fixture\nendsolid fixture\n')
        asset = AssetStore(self.root).import_file(source, fmt='STL')
        rows = {'MechPartVariant': [{'name': 'variant'}],
                'PartComponentDefinition': [{'name': 'component', 'shape_ref': '', 'shape_units': 'mm'}],
                'MechPartInstance': [{'name': 'part', 'variant_ref': 'variant', 'component_ref': 'component',
                                      'placement_json': '{"origin":[0,0,0],"rotation":[1,0,0,0]}'}]}
        objects = {}
        for cls, records in rows.items():
            for row in records:
                objects[row['name']] = write(self.root, 'occurrences/' + row['name'] + '.json',
                                              {'id': row['name'], 'class_name': cls, 'row': row})
        rep = {'id': 'mesh', 'kind': 'mesh', 'variant_ref': 'variant', 'component_ref': 'component',
               'instance_ref': 'part', 'units': 'mm', 'asset': asset,
               'frame': {'coordinates': 'world', 'transform_policy': 'world-mesh-identity',
                         'to_component': None, 'basis': 'synthetic identity fixture'},
               'qualification': {'geometry_model': 'test', 'coverage': 'whole-part',
                                 'status': 'test-only', 'limits': ['No physical validity']}}
        binding = bind(rows, variant_ref='variant', component_ref='component', representations=[rep], package_dir=self.root)
        binding.update(instance_ref='part', exact_math_binding_ref=None, material_binding_ref=None)
        binding_path = write(self.root, 'bindings/part.json', binding)
        revision = definition_revision(self.root)
        self.plan = specimen(); self.tree = tree(self.plan)
        self.tree['definition_revision'] = revision
        write(self.root, 'workflows/plan.json', self.plan)
        write(self.root, 'workflows/tree.json', self.tree)
        groups = {}
        for node in self.tree['nodes']:
            groups[node['id']] = write(self.root, 'workflows/preassemblies/' + key(node['id']) + '.json', {
                **node, 'source_scope_instance_refs': ['part'], 'scope_binding_refs': [binding_path],
                'exact_member_allocation_complete': False})
        self.model = {'schema': SCHEMA, 'definition_revision': revision, 'object_index': objects,
                      'occurrence_binding_index': {'part': binding_path}, 'candidate_definition_index': {},
                      'math_definition_index': {}, 'source_candidate_association_index': {},
                      'workflow_definition_index': groups,
                      'plan_ref': 'workflows/plan.json', 'tree_ref': 'workflows/tree.json'}
        write(self.root, 'model.json', self.model)
        self.run = AssemblyRun(self.tree, self.plan, run_id='test-only')
        write(self.root, 'runs/voron-v02-unstarted/journal.json', self.run.snapshot())

    def test_assess_dimensions_independently(self):
        report = assess(self.root)
        self.assertEqual(report['part_definitions']['source_occurrences_bound'], 1)
        self.assertEqual(report['part_definitions']['source_exact_math_bindings'], 0)
        for step in self.run.session.steps:
            self.run.complete(step, actor='test')
        report = assess(self.root, self.run.snapshot())
        self.assertEqual(report['overall_assembly']['lanes']['review']['state'], 'complete')
        self.assertFalse(report['overall_assembly']['physical_completion_verified'])
        self.assertFalse(report['preassemblies']['left-module']['lanes']['observation']['prepared'])
        self.assertEqual(report['part_definitions']['source_exact_math_bindings'], 0)

    def test_changed_asset_invalidates_revision(self):
        next((self.root / 'assets').iterdir()).write_text('changed')
        with self.assertRaisesRegex(ValueError, 'revision'):
            load_package(self.root)

    def test_rebinding_instance_and_path_escape_refused(self):
        self.model['occurrence_binding_index'] = {'other-part': 'bindings/part.json'}
        write(self.root, 'model.json', self.model)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            load_package(self.root)
        self.model['occurrence_binding_index'] = {'part': 'bindings/part.json'}
        self.model['plan_ref'] = '../escape.json'
        write(self.root, 'model.json', self.model)
        with self.assertRaisesRegex(ValueError, 'reference'):
            load_package(self.root)

    def test_preassembly_definition_must_match_tree(self):
        path = self.root / self.model['workflow_definition_index']['left-module']
        data = json.loads(path.read_text()); data['step_refs'] = ['right']
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'disagree'):
            load_package(self.root)

    def test_stale_run_refused_after_definition_revision(self):
        old = self.run.snapshot()
        self.tree['definition_revision'] = 'new-definition-revision'
        with self.assertRaisesRegex(ValueError, 'migration'):
            AssemblyRun.restore(self.tree, self.plan, old)

    def test_persisted_run_refuses_stale_writer_and_keeps_lanes_separate(self):
        from .assembly_runs import start_run, record_event
        first = start_run(self.root, 'operator-build')
        result = record_event(self.root, 'operator-build',
                              {'action': 'complete', 'step_id': 'parts', 'actor': 'tester'},
                              expected_journal_sha256=first['journal_sha256'])
        self.assertEqual(result['snapshot']['progress']['review']['root']['completed_steps'], 1)
        self.assertEqual(result['snapshot']['progress']['observation']['root']['completed_steps'], 0)
        with self.assertRaisesRegex(ValueError, 'refresh'):
            record_event(self.root, 'operator-build',
                         {'action': 'complete', 'step_id': 'left', 'actor': 'tester'},
                         expected_journal_sha256=first['journal_sha256'])
        result = record_event(self.root, 'operator-build',
                              {'action': 'reopen', 'step_id': 'parts', 'actor': 'tester', 'note': 'rework'},
                              expected_journal_sha256=result['journal_sha256'])
        self.assertEqual(result['snapshot']['progress']['review']['root']['completed_steps'], 0)

    def test_run_identity_and_no_overwrite(self):
        from .assembly_runs import start_run
        with self.assertRaisesRegex(ValueError, 'identity'):
            start_run(self.root, '../escape')
        start_run(self.root, 'one-build')
        with self.assertRaises(FileExistsError):
            start_run(self.root, 'one-build')


if __name__ == '__main__':
    unittest.main()
