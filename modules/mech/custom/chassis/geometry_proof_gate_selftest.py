import unittest
from .geometry_proof_gate import assess
class GateTests(unittest.TestCase):
 def baseline(self):return dict(source_model_sha256='pin',occurrences=4,input_failures=[],kernel_errors=[],unresolved_interferences=[],geometry_gate='passed-within-scope')
 def test_nominal_geometry_never_qualifies_physical_assembly(self):
  r=assess(self.baseline(),'pin',4,True)
  self.assertTrue(r['may_advance_to_method_definition']);self.assertFalse(r['real_world_assembly_validated'])
 def test_missing_geometry_cannot_pass(self):self.assertFalse(assess(self.baseline(),'pin',4,False)['may_advance_to_method_definition'])
 def test_errors_and_intersections_cannot_pass(self):
  for key in ('input_failures','kernel_errors','unresolved_interferences'):
   a=self.baseline();a[key]=[{'unresolved':True}];self.assertFalse(assess(a,'pin',4,True)['may_advance_to_method_definition'])
 def test_missing_occurrences_and_failed_audit_cannot_pass(self):
  self.assertFalse(assess(self.baseline(),'pin',5,True)['may_advance_to_method_definition'])
  a=self.baseline();a['geometry_gate']='failed';self.assertFalse(assess(a,'pin',4,True)['may_advance_to_method_definition'])
 def test_empty_assembly_cannot_pass(self):
  a=self.baseline();a["occurrences"]=0;self.assertFalse(assess(a,"pin",0,True)["may_advance_to_method_definition"])
 def test_stale_audit_rejected(self):
  with self.assertRaises(ValueError):assess(self.baseline(),'new',4,True)
if __name__=='__main__':unittest.main()
