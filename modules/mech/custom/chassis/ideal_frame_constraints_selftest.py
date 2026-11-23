import copy,json,os,unittest,importlib,hashlib,tempfile
from pathlib import Path
from .ideal_frame_constraints import build,assess,build_pinned
class IdealFrameTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.root=Path(os.environ['CHASSIS_ARTIFACT_ROOT']);cls.context=json.loads((cls.root/'frame-hardware-rows/ROWS.json').read_text());cls.audit=json.loads((cls.root/'early-frame-joint-audit/JOINT-AUDIT.json').read_text());cls.bundle=build(cls.context,cls.audit)
 def test_connected_fixed_graph_and_no_source_mutation(self):
  r=assess(self.bundle);self.assertEqual(r['graph'],dict(vertices=13,edges=18,connected_components=1,cycle_rank=6));self.assertEqual(r['dof_result']['assembly_mobility'],0);self.assertEqual(r['dof_result']['under_constrained'],[]);self.assertTrue(r['pose_frames_consistent']);self.assertTrue(r['loop_frames_consistent']);self.assertEqual(len(r['dof_result']['groups']),1)
  self.assertEqual(self.context,json.loads((self.root/'frame-hardware-rows/ROWS.json').read_text()));self.assertFalse(self.bundle['physics_ready']);self.assertEqual(self.bundle['ground_assumption']['manual_designation'],'C')
 def test_actual_constructors_and_interfaces(self):
  prefixes={'PartComponentDefinition':'composition.objects.component.','CompositionNode':'composition.objects.node.','InterfaceDefinition':'composition.objects.interface.','MechPartVariant':'mech.objects.catalog.','MechFeature':'mech.objects.catalog.','MechAssembly':'mech.objects.assembly.','MechPartInstance':'mech.objects.assembly.','MechJoint':'mech.objects.assembly.'}
  for kind,rows in self.bundle['rows'].items():
   cls=getattr(importlib.import_module(prefixes[kind]+kind),kind)
   for row in rows:cls(**row)
  for interface in self.bundle['rows']['InterfaceDefinition']:
   self.assertEqual(interface['retention_scheme'],'none');self.assertEqual(len(json.loads(interface['dof_removed_json'])),6)
 def test_disconnection(self):
  b=copy.deepcopy(self.bundle);target=next(r['name'] for r in b['rows']['MechPartInstance'] if r['name']!=b['rows']['MechAssembly'][0]['ground_instance']);b['rows']['MechJoint']=[j for j in b['rows']['MechJoint'] if target not in [j['instance_a'],j['instance_b']]];r=assess(b);self.assertEqual(r['graph']['connected_components'],2);self.assertEqual(r['dof_result']['instances'][target]['free_count'],6)
 def test_changed_pose_not_detectable_by_dof_count(self):
  b=copy.deepcopy(self.bundle);row=b['rows']['MechPartInstance'][0];p=json.loads(row['placement_json']);p['origin'][0]=1;row['placement_json']=json.dumps(p);r=assess(b);self.assertFalse(r['pose_frames_consistent']);self.assertTrue(r['loop_frames_consistent']);self.assertEqual(r['dof_result']['assembly_mobility'],0)
 def test_changed_joint_loop_detected(self):
  b=copy.deepcopy(self.bundle);f=b['rows']['MechFeature'][0];p=json.loads(f['origin_json']);p[0]+=1;f['origin_json']=json.dumps(p);r=assess(b);self.assertFalse(r['loop_frames_consistent']);self.assertFalse(r['pose_frames_consistent']);self.assertEqual(r['dof_result']['assembly_mobility'],0)
 def test_nonfixed_not_misrepresented(self):
  b=copy.deepcopy(self.bundle);b['rows']['MechJoint'][0]['kind']='revolute'
  with self.assertRaises(ValueError):assess(b)
 def test_reference_ownership_and_interface_refusals(self):
  mutations=[lambda b:b['rows']['MechFeature'][0].update(variant_ref=b['rows']['MechPartInstance'][1]['variant_ref']),
   lambda b:b['rows']['MechJoint'][0].update(interface_ref='missing'),
   lambda b:b['rows']['MechJoint'][0].update(interface_ref=b['rows']['MechJoint'][1]['interface_ref']),
   lambda b:b['rows']['MechPartInstance'][0].update(assembly_ref='other'),
   lambda b:b['rows']['MechJoint'][0].update(assembly_ref='other'),
   lambda b:b['rows']['MechJoint'][0].update(instance_b='missing'),
   lambda b:b['rows']['MechPartInstance'].append(copy.deepcopy(b['rows']['MechPartInstance'][0]))]
  for mutate in mutations:
   b=copy.deepcopy(self.bundle)
   # Ensure the wrong-owner test selects the actual opposite endpoint variant.
   if mutate is mutations[0]:
    joint=b['rows']['MechJoint'][0];other=next(i for i in b['rows']['MechPartInstance'] if i['name']==joint['instance_b']);b['rows']['MechFeature'][0]['variant_ref']=other['variant_ref']
   else:mutate(b)
   with self.assertRaises(ValueError):assess(b)
 def test_rehashed_audit_cannot_replace_context_authority(self):
  a=copy.deepcopy(self.audit);a['manual_sha256']='0'*64;a['manual_blind_corner_joints'][0]['count']=99
  with self.assertRaises(ValueError):build(self.context,a)
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/'audit.json';path.write_text(json.dumps(a));context=self.root/'frame-hardware-rows/ROWS.json'
   with self.assertRaisesRegex(ValueError,'crosslink'):build_pinned(context,hashlib.sha256(context.read_bytes()).hexdigest(),path,hashlib.sha256(path.read_bytes()).hexdigest())
 def test_strict_composition_membership_and_ownership(self):
  for change in [dict(quantity=99),dict(quantity=True),dict(quantity=1.0),dict(kind='invalid')]:
   b=copy.deepcopy(self.bundle);node=b['rows']['CompositionNode'][0];members=json.loads(node['members_json']);members[0].update(change);node['members_json']=json.dumps(members)
   with self.assertRaises(ValueError):assess(b)
  for quantity in [True,1.0,99]:
   for kind in ['MechPartInstance','PartComponentDefinition']:
    b=copy.deepcopy(self.bundle);b['rows'][kind][0]['quantity']=quantity
    with self.assertRaises(ValueError):assess(b)
  b=copy.deepcopy(self.bundle);b['rows']['MechPartInstance'][1]['component_ref']=b['rows']['MechPartInstance'][0]['component_ref']
  with self.assertRaises(ValueError):assess(b)
 def test_hash_and_source_refusals(self):
  with self.assertRaises(ValueError):build_pinned(self.root/'frame-hardware-rows/ROWS.json','0'*64,self.root/'early-frame-joint-audit/JOINT-AUDIT.json','0'*64)
  a=copy.deepcopy(self.audit);a['manual_blind_corner_joints'][0]['threaded_end_beam']['source_pd']=1
  with self.assertRaises(ValueError):build(self.context,a)
if __name__=='__main__':unittest.main()
