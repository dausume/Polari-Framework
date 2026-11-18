import copy,json,os,unittest
from pathlib import Path
from .frame_joint_plan import build,build_pinned
from . import process

class FrameJointPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT'])
        cls.context=json.loads((cls.root/'frame-hardware-rows/ROWS.json').read_text())
        cls.audit=json.loads((cls.root/'early-frame-joint-audit/JOINT-AUDIT.json').read_text())
    def test_complete_joint_coverage_existing_refs_immutable(self):
        original=copy.deepcopy(self.context);p=build(self.context,self.audit)
        self.assertEqual(sum(o['kind']=='engage' for o in p['recipe']['operations']),18)
        self.assertEqual(len(p['unplaced_fastener_requirements']),14)
        self.assertEqual(p['counts']['new_canonical_instances'],0)
        self.assertTrue(set(p['recipe']['part_refs'])<={x['name'] for x in self.context['rows']['MechPartInstance']})
        self.assertEqual(self.context,original)
        self.assertTrue(all('motion' not in op for op in p['recipe']['operations']))
    def test_unverified_gates_and_no_physical_completion(self):
        p=build(self.context,self.audit);r=p['recipe']
        with self.assertRaisesRegex(ValueError,'physical evidence missing'):process.replay(r)
        first=process.replay(r,[r['operations'][0]['id']]);self.assertFalse(first['states'][0]['physical_completion_verified'])
        run=process.replay(r,verified_evidence=[x['id'] for x in p['physical_evidence_requirements']])
        self.assertTrue(all(x['status']=='planned-state' and x['motion'] is None and not x['physical_completion_verified'] for x in run['states']))
    def test_preload_and_dependency_order(self):
        p=build(self.context,self.audit);ops=p['recipe']['operations'];ids=[o['id'] for o in ops]
        cpre='voron.v02.early-frame.preload-C-before-upper-B'
        self.assertLess(ids.index(cpre),min(i for i,o in enumerate(ops) if o['id'].endswith(('rear-B-C-20332','rear-B-C-20337'))))
        for op in ops:
            if op.get('unplaced_fastener_requirement_ref'):
                self.assertTrue(any(x.endswith('.missing-fastener-instance-resolution') for x in op['required_evidence']))
                self.assertTrue(any(x.endswith('.nut-preload-before-closure') for x in op['required_evidence']))
        with self.assertRaisesRegex(ValueError,'prerequisite'):process.replay(p['recipe'],[ops[-1]['id']])
    def test_identity_and_missing_requirements_refused(self):
        a=copy.deepcopy(self.audit);a['rear_source_slot_joints'][0]['screw']['source_pd']=1
        with self.assertRaisesRegex(ValueError,'identity'):build(self.context,a)
        c=copy.deepcopy(self.context);c['manual_unplaced_requirements'][0]['placement']=[0,0,0]
        with self.assertRaises(ValueError):build(c,self.audit)
        with self.assertRaisesRegex(ValueError,'hash'):build_pinned(self.root/'frame-hardware-rows/ROWS.json','0'*64,self.root/'early-frame-joint-audit/JOINT-AUDIT.json','0'*64)

if __name__=='__main__':unittest.main()
