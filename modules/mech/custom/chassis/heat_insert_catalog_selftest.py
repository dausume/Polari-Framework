"""Opt-in candidate constructors, frozen provenance, frame and field refusals."""
import copy,importlib,inspect,json,os,tempfile,unittest
from pathlib import Path
from .heat_insert_catalog import catalog_rows,export_bundle,validate_bindings,VARIANT,COMPONENT,sha
from .square_nut_catalog import seed_rows

class HeatInsertCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT']);cls.wb=cls.root/'fasteners/FastenersWB'
        cls.temp=tempfile.TemporaryDirectory();cls.out=Path(cls.temp.name);cls.rep=cls.out/'representations'
        cls.bundle,cls.binding=export_bundle(source_root=cls.wb,native_dir=cls.root/'heat-insert',math_dir=cls.root/'heat-insert-math',catalog_dir=cls.out/'catalog',representations_dir=cls.rep)
        cls.raw=json.loads((cls.rep/'REPRESENTATION-INPUTS.json').read_text())
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_constructors(self):
        for name,records in self.bundle['rows'].items():
            module='composition.objects.component.' if name=='PartComponentDefinition' else 'mech.objects.catalog.'
            cls=getattr(importlib.import_module(module+name),name);fields=set(inspect.signature(cls.__init__).parameters)-{'self','manager'}
            for row in records:
                self.assertFalse(set(row)-fields);obj=cls(**row)
                for key,value in row.items():self.assertEqual(getattr(obj,key),value)
                self.assertIsNone(obj.manager)
    def test_identity_scope_dimensions(self):
        b=self.bundle;rows=b['rows'];f=rows['MechPartFamily'][0];v=rows['MechPartVariant'][0];t=rows['MechFeature'][0];c=rows['PartComponentDefinition'][0]
        self.assertEqual(v['name'],VARIANT);self.assertEqual(f['archetype_ref'],'at-nut');self.assertEqual(f['standard'],'')
        self.assertEqual(b['raw_WB_M3_defaults']['Length'],5.74);self.assertEqual(b['raw_WB_M3_defaults']['ExtDia'],4.55)
        self.assertEqual(b['explicit_candidate_overrides'],{'Length_mm':4,'ExternalDiam_mm':5})
        self.assertEqual((t['key'],t['role'],t['extent_mm']),('M3x0.5','female',4))
        self.assertEqual(json.loads(t['origin_json']),[0,0,-4]);self.assertEqual(json.loads(t['dims_json'])['engagement_available_mm'],-1)
        self.assertEqual(json.loads(t['load_rating_json']),{});self.assertEqual(len(rows['MechFeature']),1)
        self.assertEqual((c['shape_ref'],c['material_ref'],v['item_ref'],v['mass_g']),('','','',-1))
        self.assertFalse(b['candidate_is_exact_source_insert']);self.assertFalse(b['installed_instances']);self.assertFalse(b['quantity_rows'])
        self.assertEqual(json.loads(f['material_default_ids_json']),[])
    def test_bindings_scale_then_translation_and_final_field(self):
        reps=self.binding['representations'];self.assertEqual(len(reps),4)
        mathrep=next(r for r in reps if r['kind']=='composed-field')
        self.assertEqual(mathrep['unit_scale_to_component'],10);self.assertEqual(mathrep['frame']['to_component'][2],[0,0,1,-4])
        self.assertEqual([z*10-4 for z in [0,.4]],[-4,0])
        self.assertEqual(mathrep['field_binding']['final_field_ref'],mathrep['final_field_ref'])
        for r in reps:self.assertFalse(r['automatic_substitution_allowed'])
        self.assertFalse(self.binding['interchangeability_assessed'])
    def test_identity_frame_final_field_refusals(self):
        for change in ['variant','datum','blank','bool','hand']:
            b=copy.deepcopy(self.bundle);raw=copy.deepcopy(self.raw)
            if change=='variant':b['rows']['MechPartVariant'][0]['name']='source-PD2452904'
            if change=='datum':raw[-1]['frame']['to_component'][2][3]=0
            if change=='blank':raw[-1]['final_field_ref']='blank-cylinder'
            if change=='bool':raw[-1]['frame']['to_component'][0][0]=True
            if change=='hand':b['source_profile_spec']['thread']['handedness']='LH'
            with self.assertRaises(ValueError):validate_bindings(b,raw,source_root=self.wb,package_dir=self.rep)
    def test_collision_no_seed_mutation(self):
        before=copy.deepcopy(seed_rows())
        for name,rows in self.bundle['rows'].items():
            with self.assertRaisesRegex(ValueError,'collision'):catalog_rows(source_root=self.wb,existing_rows={name:[rows[0]]})
        self.assertEqual(before,seed_rows())
    def test_frozen_asset_refusal(self):
        p=self.rep/'assets/M3x5x4-FIELD.json';original=p.read_bytes()
        try:
            p.write_bytes(original+b'\n')
            with self.assertRaisesRegex(ValueError,'asset hash'):validate_bindings(self.bundle,self.raw,source_root=self.wb,package_dir=self.rep)
        finally:p.write_bytes(original)
    def test_source_hash_refusal(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for relative in ['FsData/HeatInserts.csv','FsFunctions/FSmakeHeatInsert.py','screw_maker.py','LICENSE']:
                p=root/relative;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(self.wb/relative,p)
            for relative in ['FsFunctions/FSmakeHeatInsert.py','LICENSE']:
                p=root/relative;original=p.read_bytes();p.write_bytes(original+b'\n')
                with self.assertRaisesRegex(ValueError,'hash mismatch'):catalog_rows(source_root=root)
                p.write_bytes(original)
    def test_export_hashes(self):
        for directory in [self.out/'catalog',self.rep]:
            for name,rec in json.loads((directory/'MANIFEST.json').read_text())['files'].items():self.assertEqual(sha(directory/name),rec['sha256'])

if __name__=='__main__':unittest.main()
