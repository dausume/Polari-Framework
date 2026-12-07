import math,unittest
from .flanged_bearing import specification,shape_rows
from ..threads.metric_basic import manager_from_rows
D=dict(inner_diameter_mm=3,outer_diameter_mm=10,width_mm=4,flange_diameter_mm=11.7,flange_thickness_mm=1,units='mm')
class FlangedEnvelopeTests(unittest.TestCase):
 def test_disjoint_volume_and_centroid(self):
  s=specification(**D);v1=math.pi*(25-2.25)*4;v2=math.pi*((11.7/2)**2-25)
  self.assertAlmostEqual(s['volume_mm3'],v1+v2);self.assertAlmostEqual(s['centroid_mm'][2],(2*v1+.5*v2)/(v1+v2));self.assertFalse(s['bearing_mass_equivalent']);self.assertIsNone(s['mass_kg'])
 def test_actual_matrix_flanges_bore_and_caps(self):
  from mathshapes.custom.shape_anchor import evaluate_offset
  from matrices.matrix_equation_executor import evaluate_equation
  b=shape_rows(name='flanged-test',**D);m=manager_from_rows(b['rows']);eq=m.objectTables['MatrixEquationDefinition'][b['field_ref']]
  for p,inside in [([5.7,0,.5],True),([5.7,0,1.1],False),([4.9,0,3.9],True),([1.4,0,.5],False),([1.6,0,2],True),([3,0,-.01],False),([3,0,4.01],False),([5.9,0,.5],False)]:
   q=[x/10 for x in p];r=evaluate_offset(m,b['offset_ref'],*q);self.assertTrue(r['ok']);self.assertEqual(r['insideResult'],inside);self.assertAlmostEqual(float(evaluate_equation(eq,{'p':q+[1]},manager=m)),r['result'])
  self.assertEqual(b['shape_units'],'cm');self.assertEqual(b['mm_per_shape_unit'],10)
 def test_invalid_dimensions(self):
  for change in [dict(flange_diameter_mm=10),dict(flange_thickness_mm=5),dict(inner_diameter_mm=True),dict(width_mm=float('nan')),dict(flange_diameter_mm=1e200),dict(units='cm')]:
   with self.assertRaises(ValueError):specification(**dict(D,**change))
if __name__=='__main__':unittest.main()
