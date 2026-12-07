import copy,os,tempfile,unittest
from pathlib import Path
from .axial_stack import plan,idler_scenarios,verify_observed
class AxialStackTests(unittest.TestCase):
 def test_scenarios_and_outward_rotations(self):
  a,b=idler_scenarios();self.assertNotEqual(a['scenario_id'],b['scenario_id']);self.assertEqual(a['total_thickness_mm'],9);self.assertEqual(b['total_thickness_mm'],9.5)
  upper=a['layers'][2];self.assertEqual(upper['interval_mm'],[4.5,8.5]);m=upper['envelope_to_stack_rowmajor'];self.assertEqual([m[0],m[5],m[10]],[1,-1,-1]);self.assertEqual(m[11],8.5)
  self.assertEqual(sorted([m[11],m[10]*4+m[11]]),upper['interval_mm']);self.assertFalse(a['fit_approved']);self.assertIsNone(b['installed_BOM_quantity'])
 def test_edit_propagates_without_mutation(self):
  a,_=idler_scenarios();layers=copy.deepcopy(a['layers']);layers[0]['thickness_mm']=.75;before=copy.deepcopy(layers)
  b=plan(scenario_id='edited',layers=layers,units='mm',bottom_datum_mm=2)
  self.assertEqual(layers,before);self.assertEqual(b['total_thickness_mm'],9.25)
  for old,new in zip(a['layers'][1:],b['layers'][1:]):self.assertEqual([x+2.25 for x in old['interval_mm']],new['interval_mm'])
 def test_refusals(self):
  base=[dict(id='one',thickness_mm=1,orientation='forward')]
  for kwargs in [dict(units='cm'),dict(bottom_datum_mm=float('nan')),dict(layers=base*2),dict(layers=[dict(base[0],thickness_mm=0)]),dict(layers=[dict(base[0],thickness_mm=True)]),dict(layers=[dict(base[0],thickness_mm=float('inf'))]),dict(layers=[dict(base[0],orientation='guessed')]),dict(layers=[dict(base[0],metadata=float('nan'))])]:
   with self.assertRaises(ValueError):plan(**dict(dict(scenario_id='test',layers=base,units='mm',bottom_datum_mm=0),**kwargs))
 def test_negative_datum_translation_invariance_and_overflow(self):
  a,_=idler_scenarios();b=plan(scenario_id='negative-datum',layers=a['layers'],units='mm',bottom_datum_mm=-12.25)
  self.assertEqual(b['total_thickness_mm'],a['total_thickness_mm'])
  for old,new in zip(a['layers'],b['layers']):
   self.assertEqual([v-12.25 for v in old['interval_mm']],new['interval_mm'])
   self.assertEqual(new['envelope_to_stack_rowmajor'][11],old['envelope_to_stack_rowmajor'][11]-12.25)
   self.assertEqual(new['envelope_to_stack_rowmajor'][10],old['envelope_to_stack_rowmajor'][10])
  for datum in [float('nan'),float('inf'),-float('inf')]:
   with self.assertRaises(ValueError):plan(scenario_id='bad',layers=a['layers'],units='mm',bottom_datum_mm=datum)
  with self.assertRaises(ValueError):plan(scenario_id='overflow',layers=[dict(id='huge',thickness_mm=1e308,orientation='forward')],units='mm',bottom_datum_mm=1e308)
  with self.assertRaises(ValueError):plan(scenario_id='negative-thickness',layers=[dict(id='negative',thickness_mm=-1,orientation='forward')],units='mm',bottom_datum_mm=0)
 def test_actual_source_intervals_and_hash_refusal(self):
  root=Path(os.environ['IDLER_REVIEW_ROOT']);m=root/'NATIVE-MEASUREMENTS.json';i=root/'STACK-INVENTORY.json';r=verify_observed(native_measurements_path=m,stack_inventory_path=i)
  self.assertTrue(r['passed']);self.assertEqual(len(r['source_object_checks']),6);self.assertEqual(r['physical_bearings'],2);self.assertEqual(r['bearing_ring_solids'],4)
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad';p.write_bytes(m.read_bytes()+b'\n')
   with self.assertRaisesRegex(ValueError,'hash mismatch'):verify_observed(native_measurements_path=p,stack_inventory_path=i)
if __name__=='__main__':unittest.main()
