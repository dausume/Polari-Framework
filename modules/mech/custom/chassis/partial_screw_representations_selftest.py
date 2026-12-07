"""Existing identities, all four alternatives and adverse cross-length/frame gates."""
import copy,importlib,inspect,json,os,tempfile,unittest
from pathlib import Path
from .partial_screw_representations import build,validate,export_bundle,IDS

class PartialScrewRepresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT']);cls.bundle=build(cls.root)
    def test_existing_identities_and_nominal_regions(self):
        b=self.bundle;self.assertFalse(b['new_families_created']);self.assertFalse(b['installed_instances']);self.assertFalse(b['source_occurrences_rebound'])
        self.assertEqual([v['variant_ref'] for v in b['variants']],[IDS[30],IDS[35]])
        for v in b['variants']:
            length=v['length_mm'];self.assertEqual(v['thread_region_signed_Z_mm'],[-length,-length+18]);self.assertEqual(v['thread_region_distance_from_underhead_mm'],[length-18,length])
            self.assertEqual(v['standard_table_member'],length==30);self.assertIsNone(v['usable_engagement_mm']);self.assertFalse(v['math_thread_phase_registered'])
            self.assertEqual(v['rows']['PartComponentDefinition'][0]['shape_ref'],'');self.assertEqual(len(v['representations']['representations']),4)
    def test_actual_row_constructors(self):
        for variant in self.bundle['variants']:
            for name,rows in variant['rows'].items():
                prefix='composition.objects.component.' if name=='PartComponentDefinition' else 'mech.objects.catalog.'
                cls=getattr(importlib.import_module(prefix+name),name);fields=set(inspect.signature(cls.__init__).parameters)-{'self','manager'}
                for row in rows:
                    self.assertFalse(set(row)-fields);obj=cls(**row);self.assertIsNone(obj.manager)
    def test_final_composed_fields_and_units(self):
        for variant in self.bundle['variants']:
            reps=variant['representations']['representations'];field=next(r for r in reps if r['kind']=='composed-field')
            self.assertEqual(field['unit_scale_to_component'],10)
            self.assertEqual(field['final_field_ref'],field['field_binding']['final_field_ref'])
            self.assertEqual(field['frame']['to_component'],[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]])
            for rep in reps:self.assertFalse(rep['automatic_substitution_allowed'])
    def test_swapped_identity_region_and_frame_refusals(self):
        for mode in ['id','swap-assets','regions','reflection','source-datum','phase','equivalence','blank']:
            b=copy.deepcopy(self.bundle);v=b['variants'][0];rep=v['representations']['representations'][-1]
            if mode=='id':v['variant_ref']=IDS[35]
            if mode=='swap-assets':rep['asset']=copy.deepcopy(b['variants'][1]['representations']['representations'][-1]['asset'])
            if mode=='regions':v['thread_region_signed_Z_mm']=[-30,0]
            if mode=='reflection':rep['frame']['to_component'][2][2]=-1
            if mode=='source-datum':rep['frame']['to_component'][2][3]=-1.65
            if mode=='phase':v['math_thread_phase_registered']=True
            if mode=='equivalence':rep['equivalent_to']='native'
            if mode=='blank':rep['final_field_ref']='solidblank'
            with self.subTest(mode=mode),self.assertRaises(ValueError):validate(b,self.root)
    def test_portable_export_and_stale_hash_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);b=export_bundle(self.root,root);self.assertEqual(b,self.bundle);validate(b,root)
            p=root/'partial-screw-math/M3x30-FIELD.json';p.write_bytes(p.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'hash mismatch'):build(root)
    def test_export_path_confinement(self):
        with tempfile.TemporaryDirectory() as temp,tempfile.TemporaryDirectory() as outside:
            root=Path(temp);(root/'fasteners').symlink_to(outside,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'export path escapes'):export_bundle(self.root,root)
            self.assertEqual(list(Path(outside).iterdir()),[])

if __name__=='__main__':unittest.main()
