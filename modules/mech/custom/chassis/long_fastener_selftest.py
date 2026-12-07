import copy,importlib,inspect,json,tempfile,unittest
from pathlib import Path
from .long_fastener import candidate_rows,receiver_interval_check,VARIANT,FAMILY
TABLE=Path(__file__).resolve().parents[1]/'upstream/fasteners-wb-fddd07a/FsData/iso7380def.csv'
class LongFastenerTests(unittest.TestCase):
 def test_range_exception_and_no_install(self):
  b=candidate_rows(source_table_path=TABLE);f=b['rows']['MechPartFamily'][0];v=b['rows']['MechPartVariant'][0]
  self.assertEqual(f['standard'],'');self.assertEqual(v['family_ref'],FAMILY);self.assertNotEqual(FAMILY,'iso7380-1')
  self.assertEqual(json.loads(f['length_rule_json'])['per_size']['M3'],[35,35]);self.assertEqual(json.loads(f['material_default_ids_json']),[])
  self.assertFalse(b['qualification']['pinned_standard_range_contains_length']);self.assertFalse(b['installed_instances']);self.assertFalse(b['quantity_rows'])
 def test_tip_thread_location_and_grip_refusal(self):
  b=candidate_rows(source_table_path=TABLE);t=b['rows']['MechFeature'][0]
  self.assertEqual(json.loads(t['origin_json']),[0,0,-17]);self.assertEqual(t['extent_mm'],18);self.assertEqual(json.loads(t['axis_json']),[0,0,-1]);self.assertEqual(t['basis'],'knob')
  for near,far,ok,overlap in [(4,6,False,0),(16,19,False,2),(20,23,True,3),(34,36,False,1)]:
   r=receiver_interval_check(receiver_near_mm=near,receiver_far_mm=far,units='mm');self.assertEqual(r['receiver_entirely_in_assumed_thread'],ok);self.assertEqual(r['nominal_threaded_overlap_mm'],overlap);self.assertFalse(r['fit_approved'])
 def test_constructor_fields(self):
  for name,rows in candidate_rows(source_table_path=TABLE)['rows'].items():
   cls=getattr(importlib.import_module('mech.objects.catalog.'+name),name);fields=set(inspect.signature(cls.__init__).parameters)
   for row in rows:self.assertFalse(set(row)-fields);self.assertIsNone(cls(**row).manager)
 def test_refusals_and_no_seed_mutation(self):
  from mech.mech_catalog_seed import SEED_PART_VARIANTS
  old=copy.deepcopy(SEED_PART_VARIANTS);b=candidate_rows(source_table_path=TABLE)
  with self.assertRaisesRegex(ValueError,'collision'):candidate_rows(source_table_path=TABLE,existing_rows=b['rows'])
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad';p.write_bytes(TABLE.read_bytes()+b'\n')
   with self.assertRaisesRegex(ValueError,'hash mismatch'):candidate_rows(source_table_path=p)
  for args in [(0,1,'cm'),(True,2,'mm'),(float('nan'),2,'mm'),(2,1,'mm')]:
   with self.assertRaises(ValueError):receiver_interval_check(receiver_near_mm=args[0],receiver_far_mm=args[1],units=args[2])
  self.assertEqual(SEED_PART_VARIANTS,old)
if __name__=='__main__':unittest.main()
