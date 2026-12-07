"""Real-source regression and adverse controls; XY_MODULE_REVIEW_ROOT is explicit."""
import copy,json,os,unittest
from pathlib import Path
from . import xy_module_recipe as r, process

class XYModuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native=json.loads((Path(os.environ['XY_MODULE_REVIEW_ROOT'])/'NATIVE.json').read_text())['modules']

    def test_all_source_modules_and_unverified_replay(self):
        for n in self.native:
            d=r.build(n,'assembly');r.validate(d)
            self.assertEqual(d['washer_shim_resolution'],'unresolved')
            self.assertFalse(d['manual_based_alternative']['accepted'])
            self.assertEqual(len(d['stack_plans']),1 if n['kind']=='idler' else 3)
            for p in d['stack_plans']:self.assertAlmostEqual(p['total_thickness_mm'],9)
            with self.assertRaises(ValueError):process.replay(d['recipe'])
            gates=[g['id'] for g in d['evidence_requirements']]
            result=process.replay(d['recipe'],verified_evidence=gates)
            self.assertFalse(result['final_facts'][d['module_id']+':installed'])
            self.assertTrue(all(not s['physical_completion_verified'] for s in result['states']))
            for gate in gates:
                with self.assertRaises(ValueError):process.replay(d['recipe'],verified_evidence=[g for g in gates if g!=gate])

    def test_source_fastener_topology_stays_distinct(self):
        for n in self.native:
            d=r.build(n,'assembly')
            if n['kind']=='idler':
                self.assertEqual(len(d['receiver_fasteners']),1)
                self.assertNotIn(d['receiver_fasteners'][0]['screw_ref'],d['axle_stack_groups'])
                self.assertEqual(len(d['cam_fasteners']),1)
                self.assertEqual(d['stack_hardware_mapping'][0]['receiver_refs'],[])
            else:
                self.assertEqual(sorted(map(len,d['axle_stack_groups'].values())),[1,2])
                self.assertEqual(sum(bool(m['spacer_refs']) for m in d['stack_hardware_mapping']),1)

    def test_contact_and_stack_coverage(self):
        for n in self.native:
            for mutation in [lambda x:x['pairs'].pop(),lambda x:x['stacks'].pop(),lambda x:x['members'].pop(),lambda x:x['stacks'][0]['layers'].append(copy.deepcopy(x['stacks'][0]['layers'][0]))]:
                bad=copy.deepcopy(n);mutation(bad)
                with self.assertRaises(ValueError):r.build(bad,'assembly')

    def test_stale_layers_and_dimensions(self):
        for n in self.native:
            for patch in [dict(source_sha256='0'*64),dict(solids=9),dict(axial_interval_mm=[0,100])]:
                bad=copy.deepcopy(n);bad['stacks'][0]['layers'][0].update(patch)
                with self.assertRaises(ValueError):r.build(bad,'assembly')

    def test_missing_or_moved_axis_candidate(self):
        for n in self.native:
            self.assertTrue(n['stacks'][0]['coaxial_members'])
            bad=copy.deepcopy(n);bad['stacks'][0]['coaxial_members'].pop()
            with self.assertRaises(ValueError):r.build(bad,'assembly')
            bad=copy.deepcopy(n);match=bad['stacks'][0]['coaxial_members'][0]
            member=next(m for m in bad['members'] if m['instance_ref']==match['instance_ref'])
            c=next(c for c in member['cylinders'] if c['face_index']==match['coaxial_face_indices'][0])
            c['center_mm']=[x+10 for x in c['center_mm']]
            with self.assertRaises(ValueError):r.build(bad,'assembly')

    def test_invalid_numeric_evidence(self):
        for n in self.native:
            for value in [float('nan'),-1,True]:
                bad=copy.deepcopy(n);bad['pairs'][0]['common_mm3']=value
                with self.assertRaises(ValueError):r.build(bad,'assembly')

    def test_cannot_promote_candidate_or_skip_sequence(self):
        for n in self.native:
            d=r.build(n,'assembly');bad=copy.deepcopy(d);bad['execution_ready']=True
            with self.assertRaises(ValueError):r.validate(bad)
            with self.assertRaises(ValueError):process.replay(d['recipe'],selected=[d['recipe']['operations'][-1]['id']],verified_evidence=[g['id'] for g in d['evidence_requirements']])

if __name__=='__main__':unittest.main()
