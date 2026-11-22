import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from .staged_assembly import PrescribedAssemblyMotion, compile_package, validate, replay, read, write, start_run, load_run

SOURCE=Path('/home/dausume/collab/voron-assembly-model-20261121')

class MotionTests(unittest.TestCase):
    def test_exact_smoothstep_endpoints_and_midpoint(self):
        m=PrescribedAssemblyMotion('m',('a','b'),(10.,20.,-30.),1.,2.)
        self.assertEqual(m.offset(0), (10.,20.,-30.))
        self.assertEqual(m.offset(2), (5.,10.,-15.))
        self.assertEqual(m.offset(3), (0.,0.,0.))
        self.assertEqual(m.offset(9), (0.,0.,0.))
        with self.assertRaises(ValueError): m.offset(float('nan'))
    def test_invalid_commands(self):
        for refs,xyz,start,duration in [(('a','a'),(1,2,3),0,1),(('a',),(1,2,float('inf')),0,1),(('a',),(1,2,3),0,0)]:
            with self.assertRaises(ValueError): PrescribedAssemblyMotion('x',refs,xyz,start,duration)

@unittest.skipUnless(SOURCE.exists(),'source fixture unavailable')
class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.p=Path(self.temp.name)
        self.index=compile_package(SOURCE,self.p)
    def tearDown(self): self.temp.cleanup()
    def test_whole_and_branch_replay_are_repeatable(self):
        a=replay(self.p);self.assertEqual(a,replay(self.p));self.assertEqual(len(a['stage_refs']),29)
        branch='voron-v02-directory-xyz-movement-assemblies-xy-a-drive'
        self.assertEqual(replay(self.p,branch)['stage_refs'],[branch])
        index,stages=validate(self.p)
        self.assertEqual(len(stages[index['root_stage_ref']]['output_instance_refs']),323)
        self.assertTrue(stages[index['root_stage_ref']]['unbound_branch_refs'])
        self.assertEqual(a['physical_step_completion_effects'],{})
    def test_isolated_runs_and_stale_revision(self):
        start_run(self.p,'first');start_run(self.p,'second',self.index['bottom_up_order'][0])
        self.assertNotEqual(load_run(self.p,'first')['target_stage_ref'],load_run(self.p,'second')['target_stage_ref'])
        with self.assertRaises(FileExistsError): start_run(self.p,'first')
        ref=self.index['bottom_up_order'][0];p=self.p/self.index['stage_index'][ref]
        s=read(p);s['label']='Edited label';write(p,s)
        with self.assertRaises(ValueError):load_run(self.p,'first')
    def test_changed_membership_rejected(self):
        ref=self.index['root_stage_ref'];path=self.p/self.index['stage_index'][ref]
        stage=read(path);stage['direct_instance_refs'].append('invented');write(path,stage)
        with self.assertRaises(ValueError):validate(self.p)
    def test_phased_scene_cannot_claim_real_method(self):
        ref=self.index['root_stage_ref'];path=self.p/self.index['stage_index'][ref]
        stage=read(path);stage['real_assembly_method_ref']='imaginary-insertion-method';write(path,stage)
        with self.assertRaises(ValueError):validate(self.p)
    def test_physics_relabel_rejected(self):
        ref=self.index['bottom_up_order'][0];s=read(self.p/self.index['stage_index'][ref]);p=self.p/s['motion_approach_ref']
        a=read(p);a['simulation_result_refs']=['invented-simulation'];write(p,a)
        with self.assertRaises(ValueError):validate(self.p)
    def test_dependency_order_rejected(self):
        index=read(self.p/'index.json');index['bottom_up_order'].reverse();write(self.p/'index.json',index)
        with self.assertRaises(ValueError):validate(self.p)
    def test_child_rigidity_rejected(self):
        ref=self.index['root_stage_ref'];s=read(self.p/self.index['stage_index'][ref]);p=self.p/s['motion_approach_ref']
        a=read(p);m=a['motions'][0];extra=copy.deepcopy(m)
        extra['moving_instance_refs']=[m['moving_instance_refs'].pop()];a['motions'].append(extra);write(p,a)
        with self.assertRaises(ValueError):validate(self.p)

if __name__=='__main__':unittest.main()
