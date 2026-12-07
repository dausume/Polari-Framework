import copy
import unittest
from . import rail_mounting as m


def fixture():
    def binding(ref, label):
        return dict(instance_ref=ref, source_label_path=[label], local_native=dict(asset=dict(sha256='a'*64)))
    datums = [dict(id=f'mount-{i+1:02}', origin_local_mm=[0,-2.4,5+15*i], axis_local=[0,1,0], through_radius_mm=1.2) for i in range(10)]
    def cylinder(i, radius):
        return dict(face_index=i, axis=[0,1,0], center_mm=[0,-5.9,5+15*i], radius_mm=radius)
    members = []
    for role, label in [('screw','M2x6 SHCS'),('nut','M2 Hex Nut')]:
        for i in range(10):
            members.append(dict(binding=binding(role+str(i),label),role=role,valid=True,solid_count=1,cylinders=[cylinder(i,1)]))
    members.append(dict(binding=binding('adapter','M2 Hex Adapter'),role='adapter',valid=True,solid_count=1,cylinders=[cylinder(i,1.2) for i in range(10)]))
    return dict(pair=dict(rail_instance_ref='rail',axis='Y',selected_mounting_holes=None,member_instance_refs=[x['binding']['instance_ref'] for x in members],source_nut_count=11,host_interface=dict(host_instance_ref='beam')),
        rail_binding=binding('rail','MGN7 Rail'),mount=dict(source_instance_ref='rail',source_sha256='a'*64,datums=datums),members=members)


class MountingTests(unittest.TestCase):
    def test_identity_and_patterns(self):
        d=m.build(fixture());m.validate(d)
        self.assertEqual(d['source_counts'],dict(screw=10,nut=10,adapter=1))
        a=m.study_pattern(d,'alternate_odd'); b=m.study_pattern(d,'alternate_even')
        self.assertEqual(len(a['reserved_nut_refs']),5)
        self.assertFalse(set(a['reserved_nut_refs']) & set(b['reserved_nut_refs']))
        self.assertEqual(a['shared_adapter_ref'],b['shared_adapter_ref'])
        self.assertFalse(a['execution_ready'])
    def test_missing_duplicate_and_renamed_members(self):
        for mutation in ('missing','duplicate','renamed'):
            o=fixture()
            if mutation=='missing':o['members'].pop()
            elif mutation=='duplicate':o['members'][1]=copy.deepcopy(o['members'][0])
            else:o['members'][0]['binding']['source_label_path']=['M2 Hex Adapter']
            with self.assertRaises(ValueError):m.build(o)
    def test_moved_axis_wrong_axis_and_nonfinite(self):
        for key,value in [('center_mm',[0,-5.9,6]),('axis',[1,0,0]),('radius_mm',float('nan'))]:
            o=fixture();o['members'][0]['cylinders'][0][key]=value
            with self.assertRaises(ValueError):m.build(o)
    def test_stale_source(self):
        o=fixture();o['mount']['source_sha256']='b'*64
        with self.assertRaises(ValueError):m.build(o)
    def test_qualification_tampering(self):
        d=m.build(fixture());d['qualification']['physical_installation']=True
        with self.assertRaises(ValueError):m.study_pattern(d,'source_all')
    def test_selection_and_unknown_candidate_refused(self):
        o=fixture();o['pair']['selected_mounting_holes']=[1,3,5]
        with self.assertRaises(ValueError):m.build(o)
        with self.assertRaises(ValueError):m.study_pattern(m.build(fixture()),'installed')


if __name__=='__main__':unittest.main()
