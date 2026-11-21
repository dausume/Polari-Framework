import copy,unittest
from . import source_slider as s


def measurement():
    tr=[[0,0,1,10],[1,0,0,20],[0,1,0,30],[0,0,0,1]]
    relative=s.translation(40);tc=s.mul(tr,relative)
    def b(name,t,pd):return dict(instance_ref=name,component_ref=name+'-part',variant_ref=name+'-variant',source_pd=pd,local_native=dict(asset=dict(sha256='a'*64),to_source_world=t))
    return dict(rail=b('rail',tr,1),carriage=b('carriage',tc,2),rail_solids=1,carriage_solids=9,
        rail_bounds_mm=[[-3.5,3.5],[-2.4,2.4],[0,150]],carriage_in_rail_bounds_mm=[[-8.5,8.5],[-.8,5.6],[25,55]],
        relative_matrix=[v for row in relative for v in row],source_common_mm3=.006)


class SourceSliderTests(unittest.TestCase):
    def test_existing_solver_and_geometric_limits_only(self):
        d=s.build(measurement())
        self.assertEqual(d['dof_result']['assembly_mobility'],1)
        self.assertEqual(d['axial_containment_interval_mm'],[-25,95])
        self.assertIsNone(d['operating_limits_mm'])
        self.assertFalse(d['qualification']['physical_fit'])
        self.assertEqual(d['rows']['MechJoint'][0]['limits_json'],'{}')
        self.assertEqual(d['rows']['InterfaceDefinition'][0]['dof_removed_json'],'["tx", "ty", "rx", "ry", "rz"]')

    def test_local_z_maps_to_world_axis_and_restores(self):
        d=s.build(measurement());a=s.pose(d,0);b=s.pose(d,10)
        self.assertAlmostEqual(b[0][3]-a[0][3],10)
        self.assertEqual(b[1][3],a[1][3]);self.assertEqual(b[2][3],a[2][3])
        for q in [-25,0,10,95]:self.assertLess(max(s.residual(d,s.pose(d,q),q).values()),1e-10)
        wrong=copy.deepcopy(a);wrong[1][3]+=10
        self.assertGreater(s.residual(d,wrong,10)['transverse_mm'],9)
        wrong=copy.deepcopy(a);wrong[0][0],wrong[0][1],wrong[0][2]=[0,1,0];wrong[2][0],wrong[2][1],wrong[2][2]=[0,0,-1]
        self.assertGreater(s.residual(d,wrong,0)['rotation_max'],.9)

    def test_invalid_frames_bounds_and_q_reject(self):
        for q in [True,float('nan'),float('inf'),-26,96]:
            with self.assertRaises(ValueError):s.pose(s.build(measurement()),q)
        for field,value in [('rail_bounds_mm',[[0,1],[0,1],[0,0]]),('relative_matrix',[0]*16)]:
            m=measurement();m[field]=value
            with self.assertRaises(ValueError):s.build(m)
        m=measurement();m['rail']['local_native']['to_source_world'][0][2]=2
        with self.assertRaises(ValueError):s.build(m)

    def test_revision_and_derived_data_tamper_rejected(self):
        d=s.build(measurement());edited=measurement();edited['rail']['local_native']['asset']['sha256']='b'*64
        self.assertNotEqual(d['revision'],s.build(edited)['revision'])
        for key,value in [('axial_containment_interval_mm',[-100,100]),('world_axis',[0,0,1]),('revision','0'*64)]:
            changed=copy.deepcopy(d);changed[key]=value
            with self.assertRaises(ValueError):s.pose(changed,0)

if __name__=='__main__':unittest.main()
