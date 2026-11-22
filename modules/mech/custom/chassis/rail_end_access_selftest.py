import unittest
from . import rail_capture as c, rail_end_access as a
from .rail_capture_selftest import inputs


def fixture():
    d=c.build(*inputs());refs=d['moving_refs']+['beam','rail']+['screw'+str(i) for i in range(10)]+['obstacle'+str(i) for i in range(300)]
    n=dict(capture_revision=d['revision'],rail_ref='rail',host_ref='beam',moving_refs=d['moving_refs'],obstacle_refs=refs[12:],samples=[dict(dz_mm=z,aabb_candidate_refs=[],positive_intersections=[]) for z in c.AXIAL_SAMPLES])
    return d,refs,n


class EndAccessTests(unittest.TestCase):
    def test_directions_and_tiny_intersection_preserved(self):
        d,refs,n=fixture();s=n['samples'][10];s['aabb_candidate_refs']=['obstacle1'];s['positive_intersections']=[dict(instance_ref='obstacle1',common_mm3=1e-12,is_frame_beam=True)]
        result=a.build(d,refs,n);a.validate(result)
        self.assertFalse(result['directions']['negative_end']['has_sampled_obstruction'])
        self.assertTrue(result['directions']['positive_end']['has_sampled_obstruction'])
        self.assertFalse(result['qualification']['physical_insertion'])
    def test_incomplete_scene_obstacles_and_samples(self):
        for target in ['scene','obstacles','samples']:
            d,refs,n=fixture()
            if target=='scene':refs.pop()
            elif target=='obstacles':n['obstacle_refs'].pop()
            else:n['samples'].pop()
            with self.assertRaises(ValueError):a.build(d,refs,n)
    def test_stale_and_promoted_definition(self):
        d,refs,n=fixture();n['capture_revision']='stale'
        with self.assertRaises(ValueError):a.build(d,refs,n)
        result=a.build(*fixture());result['qualification']['installation_stage_approved']=True
        with self.assertRaises(ValueError):a.validate(result)
    def test_unobserved_and_nonfinite_intersection(self):
        for volume in [1,float('nan')]:
            d,refs,n=fixture();s=n['samples'][1];s['positive_intersections']=[dict(instance_ref='obstacle1',common_mm3=volume,is_frame_beam=True)]
            if volume!=1:s['aabb_candidate_refs']=['obstacle1']
            with self.assertRaises(ValueError):a.build(d,refs,n)


if __name__=='__main__':unittest.main()
