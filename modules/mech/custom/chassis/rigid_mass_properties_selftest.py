import copy,json,math,os,unittest
from pathlib import Path
from .rigid_mass_properties import aggregate,transform_body,tensor,multiply,transpose

def box(name='a',center=None):return dict(occurrence_ref=name,units={'volume':'mm3','centroid':'mm','inertia':'mm5'},inertia_basis='centroid',volume_mm3=24,centroid_mm=center or [0,0,0],inertia_centroid_mm5=[[50,0,0],[0,40,0],[0,0,26]],coordinates='world')
class MassTests(unittest.TestCase):
 def test_rotation_full_tensor_and_centroid(self):
  c=math.sqrt(.5);m=[c,-c,0,7,c,c,0,11,0,0,1,13,0,0,0,1];b=transform_body(box(),m);self.assertEqual(b['centroid_mm'],[7,11,13]);self.assertAlmostEqual(b['inertia_centroid_mm5'][0][0],45);self.assertAlmostEqual(b['inertia_centroid_mm5'][0][1],5);self.assertAlmostEqual(b['inertia_centroid_mm5'][1][0],5)
 def test_parallel_axis_common_density_and_translation(self):
  a,b=box('a',[-10,0,0]),box('b',[10,0,0]);r=aggregate([a,b]);self.assertEqual(r['volume_mm3'],48);self.assertEqual(r['inertia_centroid_mm5'],[[100,0,0],[0,4880,0],[0,0,4852]]);self.assertIsNone(r['mass_kg']);self.assertIsNone(r['density_kg_m3'])
  for body in [a,b]:body['centroid_mm']=[body['centroid_mm'][0]+100,20,-3]
  shifted=aggregate([a,b]);self.assertEqual(shifted['inertia_centroid_mm5'],r['inertia_centroid_mm5']);self.assertEqual(shifted['centroid_mm'],[100,20,-3]);explicit=aggregate([a,b],density_kg_m3=1);self.assertAlmostEqual(explicit['mass_kg'],48e-9);self.assertAlmostEqual(explicit['inertia_centroid_kg_m2'][1][1],4880e-15)
 def test_partitioned_analytic_box(self):
  # Two adjacent2x3x4 blocks reconstruct one4x3x4 block, no CAD Boolean.
  r=aggregate([box('left',[-1,0,0]),box('right',[1,0,0])]);self.assertEqual(r['volume_mm3'],48);self.assertEqual(r['inertia_centroid_mm5'],[[100,0,0],[0,128,0],[0,0,100]])
 def test_refusals(self):
  for mutate in [lambda b:b.update(units={}),lambda b:b.update(inertia_basis='origin'),lambda b:b.update(volume_mm3=True),lambda b:b.update(centroid_mm=[float('nan'),0,0]),lambda b:b.update(inertia_centroid_mm5=[[1,2,0],[0,1,0],[0,0,1]]),lambda b:b.update(inertia_centroid_mm5=[[-1,0,0],[0,1,0],[0,0,1]])]:
   b=box();mutate(b)
   with self.assertRaises(ValueError):aggregate([b])
  with self.assertRaises(ValueError):aggregate([box(),box()])
  for rho in [0,-1,True,float('inf')]:
   with self.assertRaises(ValueError):aggregate([box()],density_kg_m3=rho)
  huge=box();huge['volume_mm3']=1e12
  with self.assertRaises(ValueError):aggregate([huge],density_kg_m3=1e308)
  with self.assertRaises(ValueError):transform_body(box(),[2,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1])
 def test_physical_tensor_realizability_rotation_invariant(self):
  impossible=[[100,0,0],[0,1,0],[0,0,1]];a=.713;c=math.cos(a);s=math.sin(a);R=[[c,-s,0],[s,c,0],[0,0,1]]
  for I in [impossible,multiply(multiply(R,impossible),transpose(R))]:
   with self.assertRaisesRegex(ValueError,'realizable'):tensor(I)
  # Thin but genuinely3D box retains physically valid second moments.
  x,y,z=2.,3.,1e-6;v=x*y*z;I=[[v*(y*y+z*z)/12,0,0],[0,v*(x*x+z*z)/12,0],[0,0,v*(x*x+y*y)/12]]
  self.assertEqual(tensor(I),I);rotated=multiply(multiply(R,I),transpose(R));self.assertEqual(tensor(rotated),rotated)
 def test_native13_symbolic_and_compound(self):
  p=Path(os.environ['CHASSIS_ARTIFACT_ROOT'])/'early-frame-mass/NATIVE.json';native=json.loads(p.read_text());r=aggregate([b['world'] for b in native['bodies']]);self.assertEqual(r,native['aggregate']);self.assertEqual(r['body_count'],13);self.assertIsNone(r['mass_kg']);self.assertLess(native['aggregate_check']['tensor_max_mm5'],1)
if __name__=='__main__':unittest.main()
