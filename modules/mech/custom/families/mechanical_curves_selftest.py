import copy
import math
import unittest
from .mechanical_curves import build,evaluate,definition
from .rotating_profiles import build as bearing


class MechanicalMathTests(unittest.TestCase):
    def test_helix_uses_existing_matrix_engine_and_parameters(self):
        p=definition()['default_parameters'];b=build(p);points=evaluate(b,[0,.25,1,10])
        self.assertAlmostEqual(points[0][0],2);self.assertAlmostEqual(points[-1][0],22)
        for x,y,z in points:self.assertAlmostEqual(math.hypot(y,z),2.5)
        self.assertAlmostEqual(points[1][2],-2.5)
        p=dict(p,handedness='RH',pitch_mm=3)
        changed=evaluate(build(p),[.25,10]);self.assertAlmostEqual(changed[0][2],2.5);self.assertAlmostEqual(changed[-1][0],32)
        self.assertEqual(b['coverage'],'curve-only');self.assertFalse(b['source_equivalent'])

    def test_bad_domains_and_code_injection_refused(self):
        p=definition()['default_parameters']
        for v in [True,float('nan'),float('inf'),-1,0]:
            with self.assertRaises(ValueError):build(dict(p,radius_mm=v))
        b=build(p)
        for samples in [[],[-1],[11],[True]]:
            with self.assertRaises(ValueError):evaluate(b,samples)
        b['rows']['MatrixEquationDefinition'][0]['operation_json']='malicious caller replacement'
        self.assertAlmostEqual(evaluate(b,[0])[0][0],2)

    def test_bearing_envelope_limits_and_scaling(self):
        p=dict(inner_diameter_mm=3,outer_diameter_mm=10,width_mm=4,flange_diameter_mm=11.7,flange_thickness_mm=1,units='mm')
        b=bearing(p);v=b['math_bundle']['spec']['volume_mm3']
        self.assertAlmostEqual(v,314.85826972440304)
        self.assertFalse(b['source_equivalent']);self.assertEqual(b['coverage'],'envelope-only')
        self.assertGreater(bearing(dict(p,width_mm=5))['math_bundle']['spec']['volume_mm3'],v)
        with self.assertRaises(ValueError):bearing(dict(p,inner_diameter_mm=12))


if __name__=='__main__':unittest.main()
