import copy
import math
from pathlib import Path
import sys
import unittest

from chassis_contracts import access_timeline
from mech.custom.chassis.process import replay,screw_motion
from mech.custom.threads.metric_basic import thread_spec


class Playback(unittest.TestCase):
    def recipe(self):
        return dict(schema='polari.assembly-process.v1',assembly_ref='test',part_refs=['beam'],
            initial_facts={'present':True},operations=[dict(id='inspect',kind='inspect',requires=[],
            part_refs=['beam'],preconditions={'present':True},effects={'inspected':True},
            evidence=[{'test':'fixture'}],required_evidence=['clearance-report'])])

    def test_gate_is_not_bypassed_by_display(self):
        with self.assertRaisesRegex(ValueError,'physical evidence missing'):replay(self.recipe())
        result=replay(self.recipe(),verified_evidence=['clearance-report'])
        self.assertFalse(result['states'][0]['physical_completion_verified'])

    def test_precondition_and_order(self):
        r=self.recipe();r['initial_facts']['present']=False
        with self.assertRaisesRegex(ValueError,'precondition failed'):replay(r,verified_evidence=['clearance-report'])
        r=self.recipe();r['operations'][0]['requires']=['later']
        with self.assertRaisesRegex(ValueError,'prerequisite'):replay(r)

    def test_rh_lh_and_travel_bound_from_canonical_math(self):
        for hand,sign in [('RH',1),('LH',-1)]:
            def spec(gender):return thread_spec('M3',pitch_mm=.5,length_mm=3,gender=gender,handedness=hand,units='mm')
            pair=dict(external=spec('external'),internal=spec('internal'),axis_frame_ref='axis',zero_pose_ref='zero',travel_interval_mm=[-1,1])
            self.assertAlmostEqual(screw_motion(pair,2*math.pi)['travel_mm'],sign*.5)
            with self.assertRaisesRegex(ValueError,'travel exceeds'):screw_motion(pair,6*math.pi)
            pair['internal']['pitch_mm']=.4
            with self.assertRaises(ValueError):screw_motion(pair,1)

    def test_shaft_stays_in_swept_volume(self):
        scene={'assembly_ref':'test','objects':[],'process':{'pending_operations':[]}}
        datum={'datum_contact_boundary_mm':[100,70,240]}
        access={'tool':{'near_x_mm':100.1,'far_x_mm':165}}
        t=access_timeline(scene,{},datum,access)
        self.assertEqual(len(t['frames']),144)
        for f in t['frames']:
            self.assertGreaterEqual(f['tip_mm'][0],100.1-1e-8)
            self.assertLessEqual(f['tip_mm'][0]+f['shaft_length_mm'],165+1e-8)
            self.assertFalse(f['screw_present'])


if __name__=='__main__':unittest.main()
