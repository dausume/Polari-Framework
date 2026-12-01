"""Verify the source-package adapter and the native proof/display boundary."""
import json
import os
import tempfile
import unittest
from graphlib import TopologicalSorter
from types import SimpleNamespace

from mech.custom import assembly_geometry as ag
from mech.custom import assembly_steps
from mech.custom.voron.build_rows import package_root, record_build


@unittest.skipUnless(os.environ.get('POLARI_VORON_PACKAGE_DIR'), 'Voron mechanical package required')
class VoronBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manager = SimpleNamespace(objectTables={})
        cls.report = record_build(cls.manager)
        if not cls.report['ok']:
            raise AssertionError(cls.report)
        cls.rows = cls.manager.objectTables

    def test_routing_and_replay(self):
        ops = self.rows['RoutingOperation']
        deps = {k:json.loads(row['notes'])['requires_operations'] for k,row in ops.items()}
        self.assertEqual(set(TopologicalSorter(deps).static_order()), set(ops))
        self.assertEqual(set(ops),set(self.rows['MechAssemblyOperation']))
        self.assertTrue(all(set(json.loads(row['join_inputs_json'])) <= self.rows['MechPartInstance'].keys()
                            for row in ops.values()))
        self.assertTrue(all(not row['proof_ref'] for row in self.rows['MechAssemblyOperation'].values()))
        before = json.dumps(self.rows,sort_keys=True)
        self.assertEqual(record_build(self.manager),self.report)
        self.assertEqual(before,json.dumps(self.rows,sort_keys=True))
        self.assertTrue(assembly_steps.plan(self.manager,self.report['assembly'])['refused'])

    def test_every_native_transform_applied_once(self):
        root = package_root()
        model = ag.assembly_model(self.manager,self.report['assembly'])
        for row in self.rows['MechPartInstance'].values():
            note = json.loads(row['notes'])
            binding = json.loads((root/note['binding']).read_text())
            native = next(r for r in binding['representations'] if r['kind']=='native-cad')
            pose = native['frame']['to_component']
            body = model['bodies'][note['source_occurrence']]
            self.assertEqual(body['pos'],[axis[3] for axis in pose[:3]])
            for i in range(3):
                for j in range(3):
                    self.assertAlmostEqual(body['rot'][i][j],pose[i][j],places=9)
            self.assertIn(row['component_ref'],self.rows['PartComponentDefinition'])
            dims = json.loads(self.rows['MechPartVariant'][body['variant']]['dims_json'])
            self.assertEqual(dims['native']['sha256'],native['asset']['sha256'])

    @unittest.skipUnless(ag.freecad_available()[0], 'FreeCAD worker required')
    def test_guidler_valid_before_and_after_display_cache(self):
        variant = next(v['name'] for v in self.rows['MechPartVariant'].values() if v['designation']=='Guidler')
        spec = ag.variant_spec(self.manager,variant)['spec']
        key = ag.spec_key(spec)
        with tempfile.TemporaryDirectory() as cache:
            for expected in ('built','disk'):
                w = ag.Worker()
                try:
                    shape = w('build',specs={key:spec},cache_dir=cache)[key]
                    self.assertTrue(shape['valid'])
                    self.assertEqual(shape['cached'],expected)
                finally:
                    w.close()


if __name__ == '__main__':
    unittest.main()
