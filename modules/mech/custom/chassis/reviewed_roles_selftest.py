"""Pinned real-package integration plus independently repinned malformed review tests."""
import copy
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from .reviewed_roles import apply_roles

class ReviewedRoleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT'])
        cls.review=cls.root/'heatset-use-review'
        cls.bundle=json.loads((cls.root/'late-support-rows/ROWS.json').read_text())
        cls.pin=hashlib.sha256((cls.review/'MANIFEST.json').read_bytes()).hexdigest()

    def test_real_bindings_are_independent_and_immutable(self):
        before=copy.deepcopy(self.bundle)
        out=apply_roles(self.bundle,self.review,self.pin)
        self.assertEqual(len(out['bindings']),123)
        self.assertEqual(sum(x['evidence'] is not None for x in out['bindings']),20)
        self.assertEqual(sum(x['effective_asset_role']=='drive-half-connector-screw' for x in out['bindings']),4)
        self.assertTrue(all(not x['source_scope_updated'] for x in out['bindings']))
        out['bindings'][0]['effective_asset_role']='modified consumer result'
        self.assertEqual(self.bundle,before)

    def test_bundle_identity_refusals(self):
        for alter in [lambda b:b['source'].update(upstream_master_sha256='0'*64),
                      lambda b:b['source_evidence'][1].update(sha256='0'*64),
                      lambda b:next(x for x in b['geometry_bindings'] if x['asset_role']=='motor-screw').update(source_pd=123),
                      lambda b:next(x for x in b['geometry_bindings'] if x['asset_role']=='motor-screw').update(asset_role='beam')]:
            b=copy.deepcopy(self.bundle);alter(b)
            with self.assertRaises(ValueError):apply_roles(b,self.review,self.pin)

    def modified(self,alter,filename='ROLE-CORRECTIONS.json'):
        with tempfile.TemporaryDirectory() as temp:
            r=Path(temp);shutil.copytree(self.review,r,dirs_exist_ok=True)
            p=r/filename;d=json.loads(p.read_text());alter(d);p.write_text(json.dumps(d))
            m=json.loads((r/'MANIFEST.json').read_text());m['files'][filename]=hashlib.sha256(p.read_bytes()).hexdigest()
            (r/'MANIFEST.json').write_text(json.dumps(m));pin=hashlib.sha256((r/'MANIFEST.json').read_bytes()).hexdigest()
            with self.assertRaises(ValueError):apply_roles(self.bundle,r,pin)

    def test_repinned_semantic_refusals(self):
        for change in [lambda d:d['changes'].append(d['changes'][0]),
                       lambda d:d['changes'].__setitem__(1,copy.deepcopy(d['changes'][0])),
                       lambda d:d['changes'][0].update(source_occurrence_key='unknown'),
                       lambda d:d['changes'][0].update(quantity_change=1),
                       lambda d:d['changes'][0].update(quantity_change=False),
                       lambda d:d['changes'][0].update(manual_sha256='0'*64),
                       lambda d:d['changes'][0].update(manual_pages=[999]),
                       lambda d:d['changes'][0].update(evidence_qualification='')]:self.modified(change)
        self.modified(lambda d:d['manual'].update(sha256='0'*64),'HEATSET-USE-REVIEW.json')

    def test_pin_file_and_path_refusals(self):
        with self.assertRaises(ValueError):apply_roles(self.bundle,self.review,'0'*64)
        for path in ['../outside','/etc/passwd','escape']:
            with tempfile.TemporaryDirectory() as temp:
                r=Path(temp);shutil.copytree(self.review,r,dirs_exist_ok=True)
                if path=='escape':(r/path).symlink_to('/etc/passwd')
                m=json.loads((r/'MANIFEST.json').read_text());m['files'][path]='0'*64
                (r/'MANIFEST.json').write_text(json.dumps(m));pin=hashlib.sha256((r/'MANIFEST.json').read_bytes()).hexdigest()
                with self.assertRaises(ValueError):apply_roles(self.bundle,r,pin)
        with tempfile.TemporaryDirectory() as temp:
            r=Path(temp);shutil.copytree(self.review,r,dirs_exist_ok=True)
            (r/'ROLE-CORRECTIONS.json').write_text('{}')
            with self.assertRaises(ValueError):apply_roles(self.bundle,r,self.pin)

if __name__=='__main__':unittest.main()
