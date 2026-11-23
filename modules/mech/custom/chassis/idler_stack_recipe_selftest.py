import copy,unittest
from . import idler_stack_recipe as r,process


def fixture():
 refs=['part'+str(i) for i in range(11)];bindings=[dict(instance_ref=ref,source_pd=i,local_native=dict(asset=dict(sha256='a'*64))) for i,ref in enumerate(refs)]
 intervals=[[0,.5],[.5,4.5],[4.5,8.5],[8.5,9]];layers=[]
 for i,interval in enumerate(intervals):
  bearing=i in (1,2)
  layers.append(dict(instance_ref=refs[i],source_pd=i,source_sha256='a'*64,role='bearing' if bearing else 'stack-shim',solids=2 if bearing else 1,axial_interval_mm=interval,cylinders=[dict(radius_mm=5.85,axial_interval_mm=[.5,1.5] if i==1 else [7.5,8.5])] if bearing else []))
 return dict(side='A',member_refs=refs,bindings=bindings,layers=layers,stack_frame_to_world=[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]],pairwise_contacts=[dict(a=refs[i],b=refs[j],common_mm3=0,distance_mm=0) for i in range(4) for j in range(i+1,4)])


class IdlerTests(unittest.TestCase):
 def test_part_vs_solid_counts_and_replay_gate(self):
  d=r.build(fixture(),'assembly');r.validate(d)
  self.assertEqual((d['bearing_occurrences'],d['bearing_ring_solids'],d['source_washers']),(2,4,2))
  self.assertEqual(d['observed_stack']['total_thickness_mm'],9)
  with self.assertRaises(ValueError):process.replay(d['recipe'])
 def test_flipped_flange_and_missing_contact_refuse(self):
  for mode in ['flange','contact']:
   n=fixture()
   if mode=='flange':n['layers'][1]['cylinders'][0]['axial_interval_mm']=[3.5,4.5]
   else:n['pairwise_contacts'].pop()
   with self.assertRaises(ValueError):r.build(n,'assembly')
 def test_no_silent_extra_shim_or_ring_removal(self):
  for mode in ['shim','ring']:
   n=fixture()
   if mode=='shim':n['layers'].append(copy.deepcopy(n['layers'][0]))
   else:n['layers'][1]['solids']=1
   with self.assertRaises(ValueError):r.build(n,'assembly')
 def test_promoted_execution_refused(self):
  d=r.build(fixture(),'assembly');d['execution_ready']=True
  with self.assertRaises(ValueError):r.validate(d)


if __name__=='__main__':unittest.main()
