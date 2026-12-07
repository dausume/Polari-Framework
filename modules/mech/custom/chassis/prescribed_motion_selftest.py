import copy
import unittest
from dataclasses import replace
from .prescribed_motion import PrescribedMotion
from .rail_carriage_interface_selftest import fixture
from . import rail_carriage_interface
from .checklist import digest


class MotionTests(unittest.TestCase):
    def setUp(self):
        d,o=fixture();self.interface=rail_carriage_interface.build(d,o)
        self.plan={'steps':[{'id':'review-pair'}]}
        self.motion=PrescribedMotion('test',self.interface['revision'],'review-pair',digest(self.plan),
                                     'carriage','rail',((0,0),(1,0),(3,20),(4,0)),(0,20))

    def test_roundtrip_time_law_and_endpoints(self):
        m=PrescribedMotion.from_record(self.motion.record());m.validate(self.interface,self.plan)
        self.assertEqual(m.displacement(.5),0)
        self.assertEqual(m.displacement(2),10)
        self.assertEqual(m.displacement(3),20)
        self.assertEqual(m.displacement(4),0)
        result=m.evaluate(self.interface,self.plan,2)
        self.assertEqual(result['moving_world_matrix'],rail_carriage_interface.pose(self.interface,10))
        self.assertFalse(result['solver_result'])

    def test_no_simulation_or_operating_limit_promotion(self):
        for key,value in [('object_type','Simulation'),('simulation_result_ref','pretend-solver'),
                          ('operating_limits_mm',[0,20]),('qualifies_physical_step_completion',True)]:
            data=copy.deepcopy(self.motion.record());data[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):PrescribedMotion.from_record(data)

    def test_pin_identity_range_and_time_refusals(self):
        for change in [dict(interface_revision='stale'),dict(plan_sha256='stale'),dict(moving_instance_ref='other'),
                       dict(workflow_step_ref='missing'),dict(waypoints=((0,0),(1,30))),
                       dict(waypoints=((0,0),(0,1))),dict(study_interval_mm=(-30,20)),dict(time_law='physics')]:
            with self.subTest(change=change),self.assertRaises(ValueError):replace(self.motion,**change).validate(self.interface,self.plan)
        for time in [-1,5,float('nan')]:
            with self.assertRaises(ValueError):self.motion.displacement(time)

    def test_approach_references_and_no_physical_effects(self):
        from .prescribed_motion import validate_approach
        a={'schema':'polari.assembly-approach.v1','motion_type':'PrescribedMotion',
           'plan_sha256':digest(self.plan),'workflow_step_ref':'review-pair',
           'motion_refs':['test'],'physical_step_completion_effects':{},'simulation_result_refs':[]}
        validate_approach(a,[self.motion],self.plan)
        for changes in [{'motion_refs':['missing']},{'motion_refs':['test','test']},
                        {'physical_step_completion_effects':{'installed':True}}, {'simulation_result_refs':['fake']}]:
            with self.assertRaises(ValueError):validate_approach(dict(a,**changes),[self.motion],self.plan)

if __name__=='__main__':unittest.main()
