"""Exact source identity/datum qualification gates; requires frozen packages."""
import copy,importlib,inspect,json,os,tempfile,unittest
from pathlib import Path
from .late_support_rows import build,validate,deduplicate,export_bundle,_sha,_asset

class LateSupportRowsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT'])
        cls.bundle=build(late_dir=cls.root/'late-support-assets',frame_dir=cls.root/'frame-source',
            late_manifest_sha256=os.environ['LATE_MANIFEST_SHA256'],frame_manifest_sha256=os.environ['FRAME_MANIFEST_SHA256'])
    def test_counts_and_source_scope(self):
        b=self.bundle;self.assertEqual(b['counts']['unique_source_occurrences'],123);self.assertEqual(b['counts']['overlap_occurrences'],4)
        self.assertEqual(b['counts']['stationary_beams'],15);self.assertEqual(len(b['rows']['MechPartInstance']),123)
        self.assertFalse(b['physics_ready']);self.assertEqual(b['rows']['MechAssembly'][0]['ground_instance'],'')
        for row in b['rows']['PartComponentDefinition']:self.assertEqual((row['shape_ref'],row['material_ref']),('',''))
        for row in b['rows']['MechPartVariant']:self.assertEqual(row['family_ref'],'')
        for r in b['geometry_bindings']:self.assertIsNone(r['procurement_quantity']);self.assertFalse(r['collision_approved'])
    def test_actual_row_constructors(self):
        for name,records in self.bundle['rows'].items():
            prefix=('composition.objects.component.' if name=='PartComponentDefinition' else 'composition.objects.node.' if name=='CompositionNode' else 'mech.objects.catalog.' if name=='MechPartVariant' else 'mech.objects.assembly.')
            cls=getattr(importlib.import_module(prefix+name),name);fields=set(inspect.signature(cls.__init__).parameters)-{'self','manager'}
            # One of each class is enough to test schema; every row's kwargs checked.
            for r in records:self.assertFalse(set(r)-fields)
            obj=cls(**records[0]);self.assertIsNone(obj.manager)
            for k,v in records[0].items():self.assertEqual(getattr(obj,k),v)
    def test_dedup_independent_fullkey_and_pose(self):
        identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
        a={'key':'1/2/3','pd':7,'matrix':identity};other=dict(a,key='1/9/3')
        merged,overlap=deduplicate([a,other],[copy.deepcopy(a)]);self.assertEqual(len(merged),2);self.assertEqual(overlap,['1/2/3'])
        with self.assertRaisesRegex(ValueError,'duplicate occurrence key'):deduplicate([a,a],[])
        with self.assertRaisesRegex(ValueError,'definition disagreement'):deduplicate([a],[dict(a,pd=8)])
        bad=copy.deepcopy(a);bad['matrix'][3]=1
        with self.assertRaisesRegex(ValueError,'pose disagreement'):deduplicate([a],[bad])
        bad=copy.deepcopy(a);bad['matrix'][0]=True
        with self.assertRaisesRegex(ValueError,'finite numeric'):deduplicate([bad],[])
    def test_duplicate_and_double_transform_refused(self):
        b=copy.deepcopy(self.bundle);b['geometry_bindings'][1]['source_occurrence_key']=b['geometry_bindings'][0]['source_occurrence_key']
        with self.assertRaisesRegex(ValueError,'duplicate occurrence'):validate(b)
        b=copy.deepcopy(self.bundle);p=json.loads(b['rows']['MechPartInstance'][0]['placement_json']);p['origin'][0]=17;b['rows']['MechPartInstance'][0]['placement_json']=json.dumps(p)
        with self.assertRaisesRegex(ValueError,'double transform'):validate(b)
        b=copy.deepcopy(self.bundle);local=next(r for r in b['geometry_bindings'] if r['local_native']);local['local_native']['to_source_world'][0][3]+=1
        with self.assertRaisesRegex(ValueError,'datum mismatch'):validate(b)
    def test_missing_qualification_collision_refused(self):
        for k,v in [('qualification',''),('collision_approved',True)]:
            b=copy.deepcopy(self.bundle);b['geometry_bindings'][0][k]=v
            with self.assertRaisesRegex(ValueError,'qualification|collision'):validate(b)
    def test_export_portable_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp);b=export_bundle(self.bundle,d)
            for binding in b['geometry_bindings']:
                _asset(d,binding['world_mesh'])
                if binding['local_native']:_asset(d,binding['local_native']['asset'])
            m=json.loads((d/'MANIFEST.json').read_text())
            for rel,rec in m['files'].items():self.assertEqual(_sha(d/rel),rec['sha256'])
            validate(b)
    def test_manifest_identity_refusal(self):
        with self.assertRaisesRegex(ValueError,'manifest identity'):build(late_dir=self.root/'late-support-assets',frame_dir=self.root/'frame-source',late_manifest_sha256='0'*64,frame_manifest_sha256=os.environ['FRAME_MANIFEST_SHA256'])

if __name__=='__main__':unittest.main()
