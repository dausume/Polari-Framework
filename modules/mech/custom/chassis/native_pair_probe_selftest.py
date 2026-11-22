import json,subprocess,sys,tempfile,unittest
from pathlib import Path
try:
 import FreeCAD as A,Part
except ImportError:
 A=Part=None

@unittest.skipUnless(A is not None,'Run with the bundled FreeCAD Python')
class NativeProbeTests(unittest.TestCase):
 def cases(self):
  return [('overlap',Part.makeBox(10,10,10),Part.makeBox(10,10,10,A.Vector(5,5,5)),125),
   ('touch',Part.makeBox(10,10,10),Part.makeBox(10,10,10,A.Vector(10,0,0)),0),
   ('containment',Part.makeBox(10,10,10),Part.makeBox(2,2,2,A.Vector(3,3,3)),8),
   ('aabb_false_positive',Part.makeCylinder(1,5),Part.makeCylinder(1,5,A.Vector(1.8,1.8,0)),0)]
 def test_isolated_cases(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder)
   for name,left,right,expected in self.cases():
    left.exportBrep(str(p/'a.brep'));right.exportBrep(str(p/'b.brep'))
    run=subprocess.run([sys.executable,str(Path(__file__).with_name('native_pair_probe.py')),str(p/'a.brep'),str(p/'b.brep')],capture_output=True,text=True,timeout=10,check=True)
    result=json.loads(run.stdout.strip().splitlines()[-1]);self.assertTrue(result['valid']);self.assertAlmostEqual(result['volume_mm3'],expected,places=6)
 def test_server_cases_and_request_identity(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder);requests=[];expected={}
   for name,left,right,volume in self.cases():
    a=p/(name+'-a.brep');b=p/(name+'-b.brep');left.exportBrep(str(a));right.exportBrep(str(b))
    requests.append({'request_id':name,'left':str(a),'right':str(b)});expected[name]=volume
   result=subprocess.run([sys.executable,'-u',str(Path(__file__).with_name('native_pair_probe.py')),'--server'],input=''.join(json.dumps(r)+'\n' for r in requests),capture_output=True,text=True,timeout=10,check=True)
   responses=[json.loads(line) for line in result.stdout.splitlines()]
   self.assertEqual(len(responses),len(expected))
   for response in responses:
    self.assertTrue(response['result']['valid']);self.assertAlmostEqual(response['result']['volume_mm3'],expected[response['request_id']],places=6)

if __name__=='__main__':unittest.main()
