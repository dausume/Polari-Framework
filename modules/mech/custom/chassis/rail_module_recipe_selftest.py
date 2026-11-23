import copy,unittest
from . import rail_module_recipe as r, rail_mounting as m, source_slider as s, process
from .rail_mounting_selftest import fixture as mounting_fixture
from .source_slider_selftest import measurement


def fixture():
    sm=measurement();f=mounting_fixture();f['rail_binding']['local_native']['to_source_world']=sm['rail']['local_native']['to_source_world'];mount=m.build(f);slider=s.build(sm)
    parts=['rail','carriage','beam','adapter']+['nut'+str(i) for i in range(10)]+['screw'+str(i) for i in [1,3,5,7,9]];scene=parts+['other'+str(i) for i in range(304)]
    samples=[]
    for q in [0,40]:
        for h in [2,4,6,8,10]:
            for radius in [1,3]:
                hit='rail' if radius==3 else 'carriage' if (q==0 and h==6) or (q==40 and h==8) else None
                samples.append(dict(q_mm=q,mount_id=f'mount-{h:02}',target_screw_ref='screw'+str(h-1),radius_mm=radius,length_mm=60,aabb_candidate_refs=[hit] if hit else [],positive_intersections=[dict(instance_ref=hit,common_mm3=.01)] if hit else []))
    n=dict(rail_ref='rail',mounting_revision=mount['revision'],slider_revision=slider['revision'],candidate_pattern='alternate_even',carriage_ref='carriage',stage_member_refs=parts,excluded_source_refs=scene[19:],q_samples_mm=[0,40],carriage_context_checks=[dict(q_mm=q,positive_intersections=[dict(instance_ref='rail',common_mm3=.006)]) for q in [0,40]],shaft_samples=samples)
    return mount,slider,n,scene,'assembly'


class RecipeTests(unittest.TestCase):
    def test_center_out_clear_candidate_sequence(self):
        d=r.build(*fixture());r.validate(d)
        self.assertEqual([x['mount_id'] for x in d['center_out_access_sequence']],['mount-06','mount-04','mount-08','mount-02','mount-10'])
        self.assertEqual([x['q_mm'] for x in d['center_out_access_sequence']],[40,40,0,0,0])
        self.assertEqual([o['id'].split(':')[-1] for o in d['recipe']['operations'][:4]],['verify-pair','retain-carriage','prepare-lubrication','approve-candidate'])
        self.assertEqual(len(d['recipe']['part_refs']),19)
        self.assertFalse(d['execution_ready'])
    def test_unverified_recipe_fails_existing_replay(self):
        d=r.build(*fixture())
        with self.assertRaises(ValueError):process.replay(d['recipe'])
        # Synthetic evidence exercises planning mechanics only; never physical completion.
        result=process.replay(d['recipe'],verified_evidence=[g['id'] for g in d['evidence_requirements']])
        self.assertTrue(result['final_facts'][d['module_id']+':prepared_plan'])
        self.assertFalse(result['final_facts'][d['module_id']+':installed'])
        self.assertTrue(all(not x['physical_completion_verified'] for x in result['states']))
    def test_missing_grid_and_stage_exclusions(self):
        for field in ['shaft_samples','excluded_source_refs','stage_member_refs']:
            args=list(fixture());args[2][field].pop()
            with self.assertRaises(ValueError):r.build(*args)
    def test_no_clear_pose_and_missing_control(self):
        for control in [False,True]:
            args=list(fixture())
            for row in args[2]['shaft_samples']:
                if control and row['radius_mm']==3:row['positive_intersections']=[]
                elif not control and row['radius_mm']==1:
                    row['aabb_candidate_refs']=['carriage'];row['positive_intersections']=[dict(instance_ref='carriage',common_mm3=.1)]
            with self.assertRaises(ValueError):r.build(*args)
    def test_stale_revision_and_wrong_pair(self):
        for key,value in [('slider_revision','stale'),('carriage_ref','other'),('candidate_pattern','source_all')]:
            args=list(fixture());args[2][key]=value
            with self.assertRaises(ValueError):r.build(*args)
    def test_gate_or_operation_tamper_refused(self):
        for mode in ['promote','gate','part']:
            d=r.build(*fixture())
            if mode=='promote':d['execution_ready']=True
            elif mode=='gate':d['recipe']['operations'][0]['required_evidence']=[]
            else:d['recipe']['operations'][0]['part_refs'].append('unknown')
            with self.assertRaises(ValueError):r.validate(d)
    def test_bypassing_operations_refused(self):
        d=r.build(*fixture())
        with self.assertRaises(ValueError):process.replay(d['recipe'],selected=[d['recipe']['operations'][-1]['id']],verified_evidence=[g['id'] for g in d['evidence_requirements']])


if __name__=='__main__':unittest.main()
