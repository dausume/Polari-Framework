import copy,hashlib,importlib,json,os,tempfile,unittest
from pathlib import Path
from .frame_hardware_rows import build,merge,validate,export_bundle
from . import late_support_rows as base

class FrameHardwareRowsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r=Path(os.environ['CHASSIS_ARTIFACT_ROOT']);cls.root=r
        sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        cls.kw={}
        for key,name in [('base','late-support-rows'),('hardware','early-frame-hardware-source'),('joint','early-frame-joint-audit')]:
            cls.kw[key+'_dir']=r/name;cls.kw[key+'_manifest_sha256']=sha(r/name/'MANIFEST.json')
        cls.old=json.loads((r/'late-support-rows/ROWS.json').read_text());cls.inventory=json.loads((r/'early-frame-hardware-source/INVENTORY.json').read_text())
        cls.audit=json.loads((r/'early-frame-joint-audit/JOINT-AUDIT.json').read_text());cls.selected=json.loads((r/'early-frame-joint-audit/SOURCE-HARDWARE-8.json').read_text())
        cls.bundle=build(**cls.kw)

    def test_stable_originals_and_counts(self):
        b=self.bundle;self.assertTrue(validate(b));self.assertEqual(len(b['rows']['MechPartInstance']),131)
        for table in ['MechPartInstance','MechPartVariant','PartComponentDefinition']:
            self.assertEqual(b['rows'][table][:len(self.old['rows'][table])],self.old['rows'][table])
        self.assertEqual(b['geometry_bindings'][:123],self.old['geometry_bindings'])
        self.assertEqual(len(b['rows']['MechPartVariant'])-len(self.old['rows']['MechPartVariant']),2)
        self.assertEqual(b['rows']['MechAssembly'],self.old['rows']['MechAssembly'])
        self.assertEqual(len(b['manual_unplaced_requirements']),14)
        self.assertTrue(all(x['placement'] is None and x['new_canonical_instances']==0 for x in b['manual_unplaced_requirements']))
        self.assertEqual(self.old,json.loads((self.root/'late-support-rows/ROWS.json').read_text()))

    def test_actual_canonical_constructors_and_candidate(self):
        prefixes={'PartComponentDefinition':'composition.objects.component.','CompositionNode':'composition.objects.node.',
                  'MechPartVariant':'mech.objects.catalog.','MechAssembly':'mech.objects.assembly.','MechPartInstance':'mech.objects.assembly.'}
        for name,rows in self.bundle['rows'].items():
            constructor=getattr(importlib.import_module(prefixes[name]+name),name)
            for row in rows:constructor(**row)
        from mech.mech_catalog_seed import SEED_PART_VARIANTS
        self.assertIn('iso7380-1-M3x10',{x['name'] for x in SEED_PART_VARIANTS})

    def test_source_identity_pose_and_duplicate_refusals(self):
        for alter in [lambda i:i.update(upstream_source_sha256='0'*64),
                      lambda i:i['occurrences'][0].update(source_pd=999),
                      lambda i:i['occurrences'].__setitem__(1,copy.deepcopy(i['occurrences'][0])),
                      lambda i:i['occurrences'][0]['matrix_global_rowmajor'].__setitem__(3,12),
                      lambda i:i['occurrences'][0]['world_mesh'].update(placement_baked=False),
                      lambda i:i['occurrences'][0].update(procurement_quantity=1)]:
            i=copy.deepcopy(self.inventory);alter(i)
            with self.assertRaises(ValueError):merge(self.old,i,self.audit,self.selected)
        s=copy.deepcopy(self.selected);s['occurrences'][0]['source_occurrence_key']='wrong/key'
        with self.assertRaises(ValueError):merge(self.old,self.inventory,self.audit,s)
        with self.assertRaisesRegex(ValueError,'manifest identity'):build(**dict(self.kw,hardware_manifest_sha256='0'*64))

    def test_double_pose_and_promoted_requirements_refused(self):
        b=copy.deepcopy(self.bundle);b['rows']['MechPartInstance'][-1]['placement_json']=json.dumps({'origin':[1,0,0],'rotation':[1,0,0,0],'placement_basis':'given'})
        with self.assertRaisesRegex(ValueError,'double transform'):validate(b)
        b=copy.deepcopy(self.bundle);b['manual_unplaced_requirements'][0]['placement']=[0,0,0]
        with self.assertRaisesRegex(ValueError,'placed instances'):validate(b)

    def test_portable_package_all_assets_and_units(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);b=export_bundle(self.bundle,root);self.assertTrue(validate(b))
            for x in b['geometry_bindings']:
                base._asset(root,x['world_mesh'])
                if x['local_native']:base._asset(root,x['local_native']['asset'])
            for req in b['manual_unplaced_requirements']:
                for page in req['manual_pages']:base._asset(root,page)
            for path,rec in json.loads((root/'MANIFEST.json').read_text())['files'].items():base._asset(root,dict(path=path,sha256=rec['sha256']))
            self.assertTrue(all(x['world_mesh']['units']=='mm' and not x['collision_approved'] for x in b['geometry_bindings'][-8:]))


    def test_quantity_variant_and_requirement_invariants(self):
        alterations=[
            lambda b:b['rows']['MechPartInstance'][0].update(quantity=2),
            lambda b:b['rows']['PartComponentDefinition'][0].update(quantity=True),
            lambda b:b['rows']['MechPartVariant'].pop(),
            lambda b:b['counts'].update(variant_definitions=999),
            lambda b:b['rows']['MechPartInstance'][0].update(variant_ref='missing-variant'),
            lambda b:b['manual_unplaced_requirements'][0].update(count_in_this_manual_scope=9),
            lambda b:b['manual_unplaced_requirements'][0].update(count_in_this_manual_scope=True),
            lambda b:b['manual_unplaced_requirements'][0].update(candidate_variant_ref='iso7380-1-M2x99'),
            lambda b:b['manual_unplaced_requirements'][1].update(id=b['manual_unplaced_requirements'][0]['id'])]
        for alter in alterations:
            b=copy.deepcopy(self.bundle);alter(b)
            with self.assertRaises(ValueError):validate(b)
        old=copy.deepcopy(self.old);old['rows']['MechPartInstance'][0]['quantity']=2
        with self.assertRaisesRegex(ValueError,'quantity'):merge(old,self.inventory,self.audit,self.selected)

    def test_empty_manifests_and_unlisted_assets_refused(self):
        import shutil
        from .frame_hardware_rows import _manifest_asset
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for name,files in [('late-support-rows',['ROWS.json']),('early-frame-hardware-source',['INVENTORY.json']),('early-frame-joint-audit',['JOINT-AUDIT.json','SOURCE-HARDWARE-8.json'])]:
                d=root/name;d.mkdir()
                for file in files:shutil.copy2(self.root/name/file,d/file)
                (d/'MANIFEST.json').write_text('{"files":{}}')
            with self.assertRaisesRegex(ValueError,'missing from manifest'):
                build(base_dir=root/'late-support-rows',base_manifest_sha256=base._sha(root/'late-support-rows/MANIFEST.json'),hardware_dir=root/'early-frame-hardware-source',hardware_manifest_sha256=base._sha(root/'early-frame-hardware-source/MANIFEST.json'),joint_dir=root/'early-frame-joint-audit',joint_manifest_sha256=base._sha(root/'early-frame-joint-audit/MANIFEST.json'))
            asset=root/'exists.stl';asset.write_bytes(b'present but not pinned');record={'path':'exists.stl','sha256':base._sha(asset)}
            with self.assertRaisesRegex(ValueError,'missing from manifest'):_manifest_asset(root,{},record)
            with self.assertRaisesRegex(ValueError,'manifest hash mismatch'):_manifest_asset(root,{'exists.stl':{'sha256':'0'*64}},record)

if __name__=='__main__':unittest.main()
