import math,unittest
from .hex_driver import specification,shape_rows,socket_margin_mm
from ..threads.metric_basic import manager_from_rows
class HexDriverTests(unittest.TestCase):
 def test_actual_matrix_faces_vertices_and_caps(self):
  from matrices.matrix_equation_executor import evaluate_equation
  for phase in [0,.27]:
   b=shape_rows(name='hex',af_mm=1.98,length_mm=25,phase_rad=phase,units='mm');m=manager_from_rows(b['rows']);eq=m.objectTables['MatrixEquationDefinition'][b['field_ref']]
   for k in range(6):
    for angle,r in [(phase+k*math.pi/3,.99),(phase+(k+.5)*math.pi/3,.99/math.cos(math.pi/6))]:
     for delta in [-.001,.001]:
      p=[(r+delta)*math.cos(angle)/10,(r+delta)*math.sin(angle)/10,1,1]
      self.assertEqual(float(evaluate_equation(eq,{'p':p},manager=m))<=0,delta<0)
   for z,inside in [(-.001,False),(.001,True),(24.999,True),(25.001,False)]:
    self.assertEqual(float(evaluate_equation(eq,{'p':[0,0,z/10,1]},manager=m))<=0,inside)
 def test_phase_sensitivity(self):
  for af in [1.9,1.98,2.0]:
   s=specification(af_mm=af,length_mm=25,phase_rad=0,units='mm');self.assertAlmostEqual(socket_margin_mm(s,socket_af_mm=2),(2-af)/2)
   s['phase_rad']=math.pi/6;self.assertAlmostEqual(socket_margin_mm(s,socket_af_mm=2),1-af/math.sqrt(3));self.assertLess(socket_margin_mm(s,socket_af_mm=2),0)
 def test_refusals(self):
  for changes in [dict(af_mm=0),dict(length_mm=-1),dict(phase_rad=float('nan')),dict(units='cm'),dict(af_mm=1e308)]:
   args=dict(af_mm=2,length_mm=25,phase_rad=0,units='mm');args.update(changes)
   with self.assertRaises(ValueError):specification(**args)
if __name__=='__main__':unittest.main()
