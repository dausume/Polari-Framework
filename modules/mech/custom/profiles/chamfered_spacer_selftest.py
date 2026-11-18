import math,unittest,os,json,hashlib
from pathlib import Path
from .chamfered_spacer import specification,shape_rows,radial_section
from .annular_spacer import specification as annulus
from ..threads.metric_basic import manager_from_rows
D=dict(inner_diameter_mm=3.4,outer_diameter_mm=7,length_mm=9,chamfer_mm=.4,units='mm')
class ChamferedSpacerTests(unittest.TestCase):
 def test_volume_and_zero_chamfer(self):
  for inner,target in [(3.4,259.42015496),(3.6,249.42360714)]:
   s=specification(**dict(D,inner_diameter_mm=inner));self.assertAlmostEqual(s['volume_mm3'],target,places=7)
   # Independent trapezoid integration of separate inner/outer squared radii.
   n=9000;dz=9/n;areas=[]
   for i in range(n+1):
    ri,ro=radial_section(s,i*dz);areas.append(math.pi*(ro*ro-ri*ri))
   self.assertAlmostEqual((sum(areas)-.5*(areas[0]+areas[-1]))*dz,s['volume_mm3'],places=7)
  s=specification(**dict(D,chamfer_mm=0));a=annulus(inner_diameter_mm=3.4,outer_diameter_mm=7,thickness_mm=9,units='mm');self.assertAlmostEqual(s['volume_mm3'],a['volume_mm3'])
 def test_actual_matrix_radial_sections_and_caps(self):
  from mathshapes.custom.shape_anchor import evaluate_offset
  from matrices.matrix_equation_executor import evaluate_equation
  count=0
  for inner in [3.4,3.6]:
   b=shape_rows(name='spacer'+str(inner),**dict(D,inner_diameter_mm=inner));m=manager_from_rows(b['rows']);eq=m.objectTables['MatrixEquationDefinition'][b['field_ref']]
   for z in [.01,.1,.3,.4,1,4.5,8,8.6,8.7,8.9,8.99]:
    ri,ro=radial_section(b['spec'],z)
    for r,inside in [(ri-.001,False),(ri+.001,True),(ro-.001,True),(ro+.001,False)]:
     for theta in [0,.73]:
      p=[r*math.cos(theta)/10,r*math.sin(theta)/10,z/10];v=evaluate_offset(m,b['offset_ref'],*p);self.assertTrue(v['ok']);self.assertEqual(v['insideResult'],inside);self.assertAlmostEqual(float(evaluate_equation(eq,{'p':p+[1]},manager=m)),v['result']);count+=1
   for z in [-.01,9.01]:self.assertFalse(evaluate_offset(m,b['offset_ref'],.25,0,z/10)['insideResult'])
  self.assertEqual(count,176)
 def test_independent_native_sections(self):
  from matrices.matrix_equation_executor import evaluate_equation
  path=Path(os.environ['SPACER_PROFILE_AUDIT']);self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),'6566b5a1cc2bb5634e9770e9417acb75ee2258223e81b013d1c3bda830007838')
  count=0
  for record in json.loads(path.read_text()):
   inner={2452888:3.4,2452915:3.6}[record['pd']];b=shape_rows(name='native'+str(record['pd']),**dict(D,inner_diameter_mm=inner));m=manager_from_rows(b['rows']);eq=m.objectTables['MatrixEquationDefinition'][b['field_ref']]
   self.assertAlmostEqual(b['spec']['volume_mm3'],record['volume_mm3'],places=7)
   for section in record['sections']:
    z=section['axis_distance_from_selected_end_mm'];self.assertEqual(len(section['radial_material_intervals_mm']),1);ri,ro=section['radial_material_intervals_mm'][0]
    for a,c in zip(radial_section(b['spec'],z),[ri,ro]):self.assertAlmostEqual(a,c,places=8)
    for r,inside in [(ri-.001,False),(ri+.001,True),(ro-.001,True),(ro+.001,False)]:
     value=float(evaluate_equation(eq,{'p':[r/10,0,z/10,1]},manager=m));self.assertEqual(value<=0,inside);count+=1
  self.assertEqual(count,96)
 def test_refusals(self):
  for change in [dict(chamfer_mm=-.1),dict(chamfer_mm=.9),dict(chamfer_mm=4.5),dict(chamfer_mm=True),dict(chamfer_mm=float('nan')),dict(outer_diameter_mm=1e200),dict(length_mm=0),dict(units='cm')]:
   with self.assertRaises(ValueError):specification(**dict(D,**change))
if __name__=='__main__':unittest.main()
