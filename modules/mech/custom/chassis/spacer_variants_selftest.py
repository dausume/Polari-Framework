"""Source identity, distinct bores, final Matrix and non-equivalence checks."""
import importlib,inspect,json,math,os,tempfile,unittest
from pathlib import Path
from .spacer_variants import candidate,DATA,export_bundle,TEMPLATE_SHA
from ..threads.metric_basic import manager_from_rows
from .representation_bindings import _rigid

class SpacerVariantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.root=Path(os.environ['SPACER_PACKAGE'])
    def spec(self,pd):return candidate(pd,source_step=self.root/('source-pd'+str(pd)+'.step'))
    def test_source_identity_distinct_bores(self):
        a,b=[self.spec(pd) for pd in DATA]
        self.assertNotEqual(a['candidate_id'],b['candidate_id'])
        self.assertEqual(a['field']['spec']['inner_diameter_mm'],3.4);self.assertEqual(b['field']['spec']['inner_diameter_mm'],3.6)
        self.assertEqual(a['family_ref'],'');self.assertFalse(a['source_comparison']['source_geometry_equivalent']);self.assertIsNone(a['material'])
        with self.assertRaises(ValueError):candidate(True,source_step=self.root/'source-pd2452888.step')
        with self.assertRaisesRegex(ValueError,'hash mismatch'):candidate(2452888,source_step=self.root/'source-pd2452915.step')
    def test_final_matrix_bore_caps_and_distinct_membership(self):
        from mathshapes.custom.shape_anchor import evaluate_offset
        from matrices.matrix_equation_executor import evaluate_equation
        for pd in DATA:
            b=self.spec(pd)['field'];m=manager_from_rows(b['rows']);r=DATA[pd]['bore_mm']/2
            for radius,z,inside in [(r-.01,4.5,False),(r+.01,4.5,True),(3.49,4.5,True),(3.51,4.5,False),(2.5,-.01,False),(2.5,9.01,False),(2.5,.01,True),(1.75,4.5,pd==2452888)]:
                p=[radius/10,0,z/10];offset=evaluate_offset(m,b['offset_ref'],*p)
                value=float(evaluate_equation(m.objectTables['MatrixEquationDefinition'][b['field_ref']],{'p':p+[1]},manager=m))
                self.assertTrue(offset['ok']);self.assertAlmostEqual(value,offset['result'],places=10);self.assertEqual(offset['insideResult'],inside)
    def test_native_difference_and_template_reuse(self):
        report=json.loads((self.root/'NATIVE-COMPARISON.json').read_text());self.assertEqual(report['template_sha256'],TEMPLATE_SHA)
        for rec in report['variants']:
            spec=self.spec(rec['pd'])['field']['spec'];self.assertAlmostEqual(spec['volume_mm3'],rec['candidate_volume_mm3'],places=7)
            self.assertGreater(rec['excess_ideal_volume_mm3'],5);self.assertTrue(rec['mesh_reload_closed']);self.assertTrue(rec['reopen_recompute_passed']);self.assertTrue(rec['parameter_edit_10mm_passed'])
            for witness in rec['witnesses'][:2]:
                self.assertTrue(witness['ideal_inside']);self.assertFalse(witness['source_inside']);self.assertGreater(witness['source_boundary_distance_mm'],.01)
    def test_independent_source_sections_and_datum(self):
        records=json.loads((self.root/'SOURCE-PROFILE-AUDIT.json').read_text())
        for rec in records:
            c=self.spec(rec['pd']);matrix=c['source_comparison']['candidate_to_source_definition'];_rigid(matrix)
            self.assertEqual([row[3] for row in matrix[:3]],rec['axis_origin'])
            self.assertEqual([row[2] for row in matrix[:3]],rec['axis_direction'])
            self.assertEqual(len([f for f in rec['faces'] if f['type']=='Cone']),4)
            for section in rec['sections']:
                z=section['axis_distance_from_selected_end_mm'];cut=max(0,.4-min(z,9-z));r=DATA[rec['pd']]['bore_mm']/2
                got=section['radial_material_intervals_mm'];self.assertEqual(len(got),1)
                self.assertAlmostEqual(got[0][0],r+cut,places=7);self.assertAlmostEqual(got[0][1],3.5-cut,places=7)
    def test_existing_binding_policy_and_constructors(self):
        # Export into an isolated copy so this test never mutates frozen evidence.
        import shutil
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for p in self.root.iterdir():
                if p.is_file():shutil.copy2(p,root/p.name)
            b=export_bundle(root)
            self.assertFalse(b['catalog_family_binding']);self.assertFalse(b['installed_instances'])
            for c in b['variants']:
                self.assertTrue(c['source_comparison_asset']['not_a_candidate_representation'])
                self.assertEqual(len(c['representations']['representations']),4)
                for name,records in c['rows'].items():
                    prefix='composition.objects.component.' if name=='PartComponentDefinition' else 'mech.objects.catalog.'
                    cls=getattr(importlib.import_module(prefix+name),name);fields=set(inspect.signature(cls.__init__).parameters)-{'self','manager'}
                    for row in records:
                        self.assertFalse(set(row)-fields);obj=cls(**row);self.assertIsNone(obj.manager)
                for rep in c['representations']['representations']:self.assertFalse(rep['automatic_substitution_allowed'])

if __name__=='__main__':unittest.main()
