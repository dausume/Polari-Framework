import copy,hashlib,json,os,tempfile,unittest
from pathlib import Path
from .drive_half_plan import build
from . import process

class DriveHalfPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT']);r=cls.root
        cls.bundle=json.loads((r/'late-support-rows/ROWS.json').read_text())
        sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        cls.kw=dict(review_dir=r/'heatset-use-review',review_manifest_sha256=sha(r/'heatset-use-review/MANIFEST.json'),
                    fastener_report_path=r/'fasteners/m3x30/REPORT.json',fastener_report_sha256=sha(r/'fasteners/m3x30/REPORT.json'),
                    grip_report_path=r/'receiver-grip-v2/REPORT.json',grip_report_sha256=sha(r/'receiver-grip-v2/REPORT.json'))

    def test_existing_refs_and_no_motion_or_mutation(self):
        before=copy.deepcopy(self.bundle);plan=build(self.bundle,**self.kw)
        self.assertEqual(len(plan['recipe']['part_refs']),12)
        self.assertTrue(set(plan['recipe']['part_refs']) <= {x['name'] for x in self.bundle['rows']['MechPartInstance']})
        self.assertEqual(plan['new_instances'],0);self.assertEqual(self.bundle,before)
        for op in plan['recipe']['operations']:self.assertNotIn('motion',op)
        for drive in plan['drives'].values():
            self.assertIsNone(drive['zero_engagement_pose']);self.assertIsNone(drive['screw_turn_angle_rad'])
            self.assertEqual(len(drive['screw_receiver_pairs']),2)
        self.assertTrue(all(x['status']=='unverified' for x in plan['physical_evidence_requirements']))

    def test_unverified_gates_fail_and_preparation_is_only_planned(self):
        p=build(self.bundle,**self.kw);recipe=p['recipe']
        with self.assertRaisesRegex(ValueError,'physical evidence missing'):process.replay(recipe)
        selected=[x['id'] for x in recipe['operations'] if x['kind']=='prepare']
        run=process.replay(recipe,selected)
        self.assertEqual(len(run['states']),2)
        self.assertTrue(all(not x['physical_completion_verified'] for x in run['states']))
        self.assertTrue(all(x['status']=='planned-state' for x in run['states']))
        with self.assertRaisesRegex(ValueError,'prerequisite'):process.replay(recipe,[recipe['operations'][2]['id']])

    def test_even_supplied_evidence_tokens_never_certify_completion(self):
        p=build(self.bundle,**self.kw)
        # Synthetic tokens exercise generic planning semantics, NOT actual evidence.
        run=process.replay(p['recipe'],verified_evidence=[x['id'] for x in p['physical_evidence_requirements']])
        self.assertEqual(len(run['states']),6)
        self.assertTrue(all(x['motion'] is None and not x['physical_completion_verified'] for x in run['states']))
        self.assertFalse(p['physical_completion_verified'])

    def test_identity_and_report_refusals(self):
        b=copy.deepcopy(self.bundle)
        next(x for x in b['geometry_bindings'] if x['source_pd']==2452886)['source_pd']=999
        with self.assertRaisesRegex(ValueError,'printed half'):build(b,**self.kw)
        kw=dict(self.kw,grip_report_sha256='0'*64)
        with self.assertRaisesRegex(ValueError,'report hash'):build(self.bundle,**kw)
        with tempfile.TemporaryDirectory() as temp:
            report=json.loads(self.kw['fastener_report_path'].read_text());report['dimension_tables']['ISO7380-1def']['s_mean']=2.5
            path=Path(temp)/'REPORT.json';path.write_text(json.dumps(report))
            kw=dict(self.kw,fastener_report_path=path,fastener_report_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            with self.assertRaisesRegex(ValueError,'socket'):build(self.bundle,**kw)

if __name__=='__main__':unittest.main()
