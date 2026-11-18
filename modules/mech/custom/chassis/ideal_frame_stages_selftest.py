import copy,json,hashlib,os,tempfile,unittest
from pathlib import Path
from .ideal_frame_stages import build,build_pinned
class StageTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT']);r=cls.root
  cls.paths=dict(context_path=r/'frame-hardware-rows/ROWS.json',audit_path=r/'early-frame-joint-audit/JOINT-AUDIT.json',plan_path=r/'frame-joint-plan/PLAN.json',ideal_path=r/'ideal-frame-constraints/SCENARIO.json')
  cls.args=dict(cls.paths,**{k.replace('_path','_sha256'):hashlib.sha256(p.read_bytes()).hexdigest() for k,p in cls.paths.items()});cls.plan=json.loads(cls.paths['plan_path'].read_text());cls.ideal=json.loads(cls.paths['ideal_path'].read_text());cls.result=build_pinned(**cls.args)
 def test_initial_final_and_actual_solver(self):
  stages=self.result['stages'];self.assertEqual(len(stages),24);first,last=stages[0],stages[-1]
  self.assertEqual(first['assessment']['graph']['connected_components'],13);self.assertEqual(first['floating_rigid_group_DOF'],72)
  counts=[r['free_count'] for r in first['assessment']['dof_result']['instances'].values()];self.assertEqual(sorted(counts),[0]+[6]*12)
  self.assertEqual(last['floating_rigid_group_DOF'],0);self.assertEqual(last['assessment']['graph']['cycle_rank'],6);self.assertEqual(last['assessment']['dof_result']['assembly_mobility'],0)
  self.assertTrue(all(s['assessment']['pose_frames_consistent'] and s['assessment']['loop_frames_consistent'] for s in stages))
 def test_prepare_does_not_constrain_and_cycles_not_doublecounted(self):
  cycle_steps=0
  for prior,current in zip(self.result['stages'],self.result['stages'][1:]):
   if current['operation_kind']!='engage':self.assertEqual(prior['active_joint_refs'],current['active_joint_refs']);self.assertEqual(prior['floating_rigid_group_DOF'],current['floating_rigid_group_DOF'])
   elif current['assessment']['graph']['cycle_rank']>prior['assessment']['graph']['cycle_rank']:
    cycle_steps+=1;self.assertEqual(prior['floating_rigid_group_DOF'],current['floating_rigid_group_DOF'])
   else:self.assertEqual(prior['floating_rigid_group_DOF']-current['floating_rigid_group_DOF'],6)
  self.assertEqual(cycle_steps,6)
 def test_no_actual_evidence_or_source_mutation(self):
  self.assertEqual(self.plan,json.loads(self.paths['plan_path'].read_text()));self.assertEqual(self.ideal,json.loads(self.paths['ideal_path'].read_text()));self.assertEqual(len(self.result['physical_evidence_requirements']),90);self.assertTrue(self.result['actual_full_replay_refusal']);self.assertFalse(self.result['physical_completion_verified']);self.assertEqual(self.result['original_initial_facts'],self.plan['recipe']['initial_facts'])
 def test_mapping_and_qualification_refusals(self):
  for mutation in [lambda p:p['recipe']['operations'][1].update(part_refs=[]),lambda p:p.update(physical_completion_verified=True),lambda p:p['physical_evidence_requirements'][0].update(status='verified'),lambda p:p['recipe']['operations'][1].update(kind='prepare')]:
   p=copy.deepcopy(self.plan);mutation(p)
   with self.assertRaises(ValueError):build(p,self.ideal)
 def test_rehashed_plan_and_scenario_refused(self):
  for key,source in [('plan',self.plan),('ideal',self.ideal)]:
   changed=copy.deepcopy(source)
   if key=='plan':changed['recipe']['operations'][1]['evidence']['description']='changed'
   else:changed['rows']['MechJoint'][0]['notes']='changed'
   with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'altered.json';p.write_text(json.dumps(changed));args=dict(self.args);args[key+'_path']=p;args[key+'_sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
    with self.assertRaises(ValueError):build_pinned(**args)
if __name__=='__main__':unittest.main()
