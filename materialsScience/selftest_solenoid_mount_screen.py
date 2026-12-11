import copy
import json
import unittest
from materialsScience.solenoid_mount_screen import screen, upper_limit_check
from mech.mech_catalog_seed import SEED_PART_FAMILIES

class MountScreenTest(unittest.TestCase):
    def setUp(self):
        self.plan={'name':'synthetic','build':{'compose':{'parts':[{'id':'housing','rect':{'r0':.01756,'r1':.017814421124471,'z0':0,'z1':.04708}}], 'design':{'plunger_r_m':.003,'stroke_m':.006}}}}
    def test_candidate_is_not_direct_fit(self):
        d=screen(self.plan,SEED_PART_FAMILIES);r={x['frame']:x for x in d['candidates']}
        self.assertEqual(r['NEMA17']['adapter_status'],'candidate')
        self.assertFalse(r['NEMA17']['body_passes_plate_bore_nominal'])
        self.assertTrue(r['NEMA23']['body_passes_plate_bore_nominal'])
        self.assertFalse(r['NEMA14']['centered_face_envelope_fits_nominal'])
        self.assertTrue(all(x['direct_mount'].startswith('unavailable') for x in r.values()))
        self.assertFalse(d['certified'])
    def test_oversize_refused(self):
        self.plan['build']['compose']['parts'][0]['rect']['r1']=1
        self.assertTrue(all(x['adapter_status']!='candidate' for x in screen(self.plan,SEED_PART_FAMILIES)['candidates']))
    def test_unknown_never_green(self):
        for a,b,applies in [(None,4,True),(3,None,True),(3,4,False),(5,4,False)]:
            self.assertEqual(upper_limit_check(a,b,applies)['status'],'unknown')
        self.assertEqual(upper_limit_check(5,4,True)['status'],'fail')
        self.assertEqual(upper_limit_check(3,4,True)['status'],'pass')
        with self.assertRaises(ValueError):upper_limit_check(float('nan'),4,True)

if __name__=='__main__':unittest.main()
