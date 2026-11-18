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


    def test_audit_requirement_crosschecks(self):
        for mode in ['pair','count','fastener','page','dependencies']:
            a=copy.deepcopy(self.audit);j=a['manual_blind_corner_joints'][0]
            if mode=='pair':j['head_capture_and_access_beam']=copy.deepcopy(a['manual_blind_corner_joints'][1]['head_capture_and_access_beam'])
            if mode=='count':j['count']=9
            if mode=='fastener':j['fastener']='M2x99'
            if mode=='page':j['manual_pages'][1]['page']=66
            if mode=='dependencies':j['page_dependencies']=[]
            with self.subTest(mode=mode),self.assertRaises(ValueError):build(self.context,a)
    def test_pinned_context_audit_crosslink(self):
        import tempfile,hashlib
        sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
        context=self.root/'frame-hardware-rows/ROWS.json';audit=self.root/'early-frame-joint-audit/JOINT-AUDIT.json'
        original=build_pinned(context,sha(context),audit,sha(audit));self.assertTrue(original['input_pins']['context_audit_crosslink_verified'])
        with tempfile.TemporaryDirectory() as temp:
            bad=Path(temp)/'audit.json';a=copy.deepcopy(self.audit);a['manual_sha256']='0'*64
            a['manual_blind_corner_joints'][0]['head_capture_and_access_beam']=copy.deepcopy(a['manual_blind_corner_joints'][1]['head_capture_and_access_beam'])
            bad.write_text(json.dumps(a))
            with self.assertRaisesRegex(ValueError,'trusted context audit crosslink'):build_pinned(context,sha(context),bad,sha(bad))
            c=copy.deepcopy(self.context);c['source_evidence']=[r for r in c['source_evidence'] if Path(r['path']).name!='JOINT-AUDIT.json'];c['source'].pop('joint_audit_sha256',None)
            unlinked=Path(temp)/'context.json';unlinked.write_text(json.dumps(c))
            with self.assertRaisesRegex(ValueError,'trusted audit crosslink'):build_pinned(unlinked,sha(unlinked),audit,sha(audit))

if __name__=='__main__':unittest.main()
