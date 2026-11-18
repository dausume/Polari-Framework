import math
import unittest
from .annular_spacer import shape_rows, specification, manager_from_rows


def args():return dict(inner_diameter_mm=3,outer_diameter_mm=6,thickness_mm=.5,units='mm')


class SpacerTests(unittest.TestCase):
    def test_independent_material_and_void_membership(self):
        from mathshapes.custom.shape_anchor import evaluate_offset
        from matrices.matrix_equation_executor import evaluate_equation
        bundle=shape_rows(name='shim',**args());manager=manager_from_rows(bundle['rows'])
        row=manager.objectTables['MatrixEquationDefinition'][bundle['field_ref']]
        for angle in (0,.37,1.1,2.8):
            for radius in (0,1.49,1.51,2,2.99,3.01):
                for z in (-.01,.01,.25,.49,.51):
                    p=[radius*math.cos(angle)/10,radius*math.sin(angle)/10,z/10]
                    expected=1.5<radius<3 and 0<z<.5
                    result=evaluate_offset(manager,bundle['offset_ref'],*p)
                    self.assertTrue(result['ok']);self.assertEqual(result['insideResult'],expected)
                    matrix=float(evaluate_equation(row,{'p':p+[1]},manager=manager))
                    self.assertAlmostEqual(matrix,result['result'],places=11)

    def test_analytic_properties_and_scaling(self):
        s=specification(**args())
        self.assertAlmostEqual(s['volume_mm3'],math.pi*6.75*.5)
        self.assertAlmostEqual(s['volume_inertia_about_centroid_mm5'][2],s['volume_mm3']*(9+2.25)/2)
        scaled=specification(inner_diameter_mm=6,outer_diameter_mm=12,thickness_mm=1,units='mm')
        self.assertAlmostEqual(scaled['volume_mm3'],s['volume_mm3']*8)
        for a,b in zip(scaled['volume_inertia_about_centroid_mm5'],s['volume_inertia_about_centroid_mm5']):self.assertAlmostEqual(a,b*32)
        self.assertIsNone(s['mass_kg'])

    def test_invalid_dimensions_and_units(self):
        for bad in ({'units':'cm'},{'inner_diameter_mm':6},{'inner_diameter_mm':0},{'thickness_mm':True},{'outer_diameter_mm':float('inf')},{'outer_diameter_mm':1e308},{'thickness_mm':-.1}):
            with self.assertRaises(ValueError):shape_rows(name='bad',**dict(args(),**bad))
        with self.assertRaises(ValueError):shape_rows(name='',**args())


if __name__=='__main__':unittest.main()
