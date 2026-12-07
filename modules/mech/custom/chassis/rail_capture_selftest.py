import unittest
from . import rail_capture as c, rail_mounting as m
from .rail_mounting_selftest import fixture
from .ideal_frame_constraints import ident


def inputs():
    f=fixture();f['rail_binding']['local_native']['to_source_world']=ident()
    for v in f['members']:v['binding']['local_native']['to_source_world']=ident()
    mount=m.build(f)
    def measurement(**kw):return dict(common_mm3=0.0,distance_mm=0.0,**kw)
    nuts=['nut'+str(i) for i in range(10)]
    n=dict(rail_ref='rail',host_ref='beam',adapter_ref='adapter',nut_refs=nuts,
       capture=[dict(nut_ref=ref,source=measurement(),host=measurement(),normal_samples=[measurement(dy_mm=y) for y in c.NUT_SAMPLES]) for ref in nuts],
       adapter_host=measurement(),axial_samples=[measurement(dz_mm=z) for z in c.AXIAL_SAMPLES],normal_samples=[measurement(dy_mm=y) for y in c.NORMAL_SAMPLES])
    return mount,n


class CaptureTests(unittest.TestCase):
    def test_same_eleven_identities_move(self):
        d=c.build(*inputs());poses=c.sampled_pose(d,25)
        self.assertEqual(len(poses),11)
        self.assertEqual(poses['adapter'][2][3],25)
        self.assertFalse(d['qualification']['insertion'])
        self.assertFalse(any(k.startswith('screw') for k in poses))
    def test_local_axis_in_rotated_world_frame(self):
        mount,n=inputs()
        f=mount['observation']
        f['rail_binding']['local_native']['to_source_world']=[[1,0,0,9],[0,0,-1,7],[0,1,0,3],[0,0,0,1]]
        d=c.build(m.build(f),n)
        poses=c.sampled_pose(d,25)
        self.assertEqual([poses['adapter'][i][3] for i in range(3)],[0,-25,0])
    def test_non_sample_and_promoted_gate(self):
        d=c.build(*inputs())
        with self.assertRaises(ValueError):c.sampled_pose(d,1)
        d['qualification']['continuous_path']=True
        with self.assertRaises(ValueError):c.sampled_pose(d,0)
    def test_missing_samples_and_wrong_members(self):
        for field in ['axial_samples','capture','nut_refs']:
            m,n=inputs();n[field].pop()
            with self.assertRaises(ValueError):c.build(m,n)
        m,n=inputs();n['host_ref']='other-beam'
        with self.assertRaises(ValueError):c.build(m,n)
    def test_interference_preserved_and_nonfinite_refused(self):
        m,n=inputs();n['axial_samples'][3]['common_mm3']=0.00001
        self.assertEqual(c.build(m,n)['maximum_sampled_axial_overlap_mm3'],0.00001)
        n['capture'][0]['source']['distance_mm']=float('nan')
        with self.assertRaises(ValueError):c.build(m,n)


if __name__=='__main__':unittest.main()
