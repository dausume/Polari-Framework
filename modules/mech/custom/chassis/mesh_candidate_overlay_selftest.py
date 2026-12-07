"""Actual131 selection and strict stale identity/hash/pose/approval refusals."""
import copy,json,os,tempfile,unittest
from pathlib import Path
from .mesh_candidate_overlay import build,validate,select,export_bundle,_file

class MeshOverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT']);cls.overlay=build(cls.root);cls.source=json.loads((cls.root/'frame-hardware-rows/ROWS.json').read_text())
    def test_actual131_default_and_explicit_selection(self):
        before=copy.deepcopy(self.source);overlaybefore=copy.deepcopy(self.overlay)
        self.assertEqual(self.overlay['source_occurrence_count'],131);self.assertEqual(len(self.overlay['alternatives']),2)
        for a in self.overlay['alternatives']:
            original=select(self.overlay,source_bundle=self.source,package_root=self.root,instance_ref=a['instance_ref'])
            candidate=select(self.overlay,source_bundle=self.source,package_root=self.root,instance_ref=a['instance_ref'],representation='candidate')
            self.assertEqual(original['mesh']['sha256'],a['original']['sha256']);self.assertFalse(original['explicit_candidate_requested'])
            self.assertEqual(candidate['mesh']['sha256'],a['candidate']['sha256']);self.assertTrue(candidate['explicit_candidate_requested'])
            self.assertFalse(candidate['collision_approved']);self.assertFalse(candidate['fit_approved']);self.assertEqual(candidate['source_count'],131)
        self.assertEqual(self.source,before);self.assertEqual(self.overlay,overlaybefore)
    def test_overlay_negative_controls(self):
        for mode in ['hash','pose','ref','pd','approval','qualification','parent']:
            bad=copy.deepcopy(self.overlay);a=bad['alternatives'][0]
            if mode=='hash':a['candidate']['sha256']='0'*64
            if mode=='pose':a['instance_placement']['origin'][0]=1
            if mode=='ref':a['instance_ref']='unknown'
            if mode=='pd':a['source_pd']=2452939
            if mode=='approval':a['candidate']['collision_approved']=True
            if mode=='qualification':a['candidate']['qualification']='approved'
            if mode=='parent':bad['parent_manifest_pins']['frame-hardware-rows/MANIFEST.json']='0'*64
            with self.subTest(mode=mode),self.assertRaises(ValueError):validate(bad,source_bundle=self.source,package_root=self.root)
    def test_source_mutation_refused(self):
        for mode in ['pose','ref','count','material']:
            s=copy.deepcopy(self.source)
            if mode=='pose':s['rows']['MechPartInstance'][0]['placement_json']='{"origin":[1,0,0],"rotation":[1,0,0,0]}'
            if mode=='ref':s['rows']['MechPartInstance'][0]['name']='changed'
            if mode=='count':s['counts']['unique_source_occurrences']=133
            if mode=='material':s['rows']['PartComponentDefinition'][0]['material_ref']='guessed'
            with self.assertRaises(ValueError):validate(self.overlay,source_bundle=s,package_root=self.root)
    def test_selector_refusals(self):
        ref=self.overlay['alternatives'][0]['instance_ref']
        for value in [True,None,'auto','collision-approved']:
            with self.assertRaises(ValueError):select(self.overlay,source_bundle=self.source,package_root=self.root,instance_ref=ref,representation=value)
        with self.assertRaises(ValueError):select(self.overlay,source_bundle=self.source,package_root=self.root,instance_ref='missing',representation='candidate')
    def test_portable_export_and_stale_asset_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);overlay=export_bundle(self.root,root);self.assertEqual(overlay,self.overlay)
            validate(overlay,source_bundle=self.source,package_root=root)
            p=root/overlay['alternatives'][0]['candidate']['path'];p.write_bytes(p.read_bytes()+b'x')
            with self.assertRaisesRegex(ValueError,'hash mismatch'):build(root)
    def test_export_symlink_escape_refused(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            root=Path(temp);(root/'frame-hardware-rows').symlink_to(outside,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'export path escapes'):export_bundle(self.root,root)
            self.assertEqual(list(Path(outside).iterdir()),[])
    def test_path_confinement(self):
        for path in ['/etc/passwd','../outside','frame-hardware-rows/../../outside']:
            with self.assertRaises(ValueError):_file(self.root,path,'0'*64)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);link=root/'outside';link.symlink_to('/etc/passwd')
            with self.assertRaisesRegex(ValueError,'escapes'):_file(root,'outside','0'*64)

if __name__=='__main__':unittest.main()
