"""Reference integration checks; takes path to the verified extracted inventory."""
import copy
import inspect
import json
import math
from pathlib import Path
import sys
import unittest
from mech.custom.voron.specimen import build,run,ASSEMBLY

INVENTORY_PATH=Path(sys.argv.pop(1))
INVENTORY=json.loads(INVENTORY_PATH.read_text())
EVIDENCE_PATH=(Path(sys.argv.pop(1)) if len(sys.argv)>1 and not sys.argv[1].startswith('-')
               else INVENTORY_PATH.with_name('TOOL_APPROACH.json'))
EVIDENCE=json.loads(EVIDENCE_PATH.read_text()) if EVIDENCE_PATH.exists() else None

class SpecimenChecks(unittest.TestCase):
 def test_units_and_inertia(self):
  s=build(INVENTORY);d=s['dynamics']
  self.assertAlmostEqual(d['inertia_kg_m2'],2.7987562232617947e-8,places=19)
  self.assertAlmostEqual(build(INVENTORY,15700)['dynamics']['inertia_kg_m2'],2*d['inertia_kg_m2'],places=19)
 def test_no_code_dynamics_and_dof(self):
  s=build(INVENTORY);r=run(s);q=r['states'][-1]
  self.assertAlmostEqual(q['q'],0.5e-7/s['dynamics']['inertia_kg_m2'],places=11)
  self.assertEqual(r['reduced_dof']['assembly_mobility'],1)
  self.assertEqual(r['named_analysis']['units']['q'],'rad')
 def test_source_mismatch_refused(self):
  for key,value in [('source_sha256','wrong'),('length_unit','m')]:
   d=copy.deepcopy(INVENTORY);d[key]=value
   with self.assertRaises(ValueError):build(d)
 def test_rows_match_actual_class_fields(self):
  from mech.mech_assembly_basis import MechAssembly,MechPartInstance,MechJoint
  from mech.mech_motion_basis import MechLoadCase,MechMotionCase
  from composition.objects.node.CompositionNode import CompositionNode
  from composition.objects.component.PartComponentDefinition import PartComponentDefinition
  from composition.objects.interface.InterfaceDefinition import InterfaceDefinition
  classes={c.__name__:c for c in [MechAssembly,MechPartInstance,MechJoint,MechLoadCase,MechMotionCase,CompositionNode,PartComponentDefinition,InterfaceDefinition]}
  # Decorated initializers preserve inspect.signature via __wrapped__.
  for name,rows in build(INVENTORY)['rows'].items():
   params=inspect.signature(classes[name].__init__).parameters
   for row in rows:self.assertFalse(set(row)-set(params), (name,set(row)-set(params)))
 def test_procedure_is_ordered_and_incomplete(self):
  assembly=next(r for r in build(INVENTORY)['rows']['MechAssembly'] if r['name']==ASSEMBLY)
  p=json.loads(assembly['parameters_json']);seen=set()
  for step in p['assembly_steps']:
   self.assertTrue(set(step['requires'])<=seen);seen.add(step['name'])
   self.assertIn(step['status'],('planned','blocked'))
   self.assertTrue(step['tool']['basis'])
  self.assertTrue(any(s['completion'].get('torque_basis')=='undetermined' for s in p['assembly_steps']))
  self.assertEqual(p['physical_occurrences'],11);self.assertEqual(len(p['geometry']),13)

@unittest.skipIf(EVIDENCE is None, 'optional TOOL_APPROACH.json not supplied')
class ToolEvidenceChecks(unittest.TestCase):
 def metadata(self, evidence=EVIDENCE):
  assembly=next(r for r in build(INVENTORY,tool_evidence=evidence)['rows']['MechAssembly'] if r['name']==ASSEMBLY)
  return json.loads(assembly['parameters_json'])
 def test_optional_binding_and_distinct_approach(self):
  self.assertNotIn('tool_evidence',self.metadata(None))
  p=self.metadata();steps=p['assembly_steps'];by_name={s['name']:s for s in steps}
  approach=by_name['pivot-driver-approach']
  self.assertEqual(approach['preconditions']['absent_occurrences'],['Part__Feature002'])
  self.assertEqual(by_name['cam-and-check']['requires'],['pivot-driver-approach'])
  self.assertEqual(approach['requires'],['close-housing'])
  self.assertEqual(approach['status'],'blocked')
  self.assertEqual(approach['completion']['socket_engagement'],'unverified')
  self.assertEqual(by_name['insert-pivot']['tool']['kind'],'hand placement')
  self.assertLess(steps.index(approach),steps.index(by_name['cam-and-check']))
 def test_canonical_hash_binds_evidence(self):
  import hashlib
  from mech.custom.voron.specimen import j
  p=self.metadata()
  self.assertEqual(p['source_tool_evidence_sha256'],hashlib.sha256(j(EVIDENCE).encode()).hexdigest())
  e=copy.deepcopy(EVIDENCE);e['review_note']='Additional review; geometry unchanged'
  self.assertNotEqual(self.metadata(e)['source_tool_evidence_sha256'],p['source_tool_evidence_sha256'])
 def test_wrong_source_and_target_refused(self):
  for key,value in [('source_step_sha256','wrong'),('target',{'occurrence':'Part__Feature011'})]:
   e=copy.deepcopy(EVIDENCE);e[key]=value
   with self.assertRaises(ValueError):self.metadata(e)
 def test_blocked_path_cannot_be_called_clear(self):
  e=copy.deepcopy(EVIDENCE);e['results'][0]['clear']=True
  with self.assertRaisesRegex(ValueError,'clear flag'):self.metadata(e)
 def test_cam_removed_must_actually_clear(self):
  e=copy.deepcopy(EVIDENCE);r=e['results'][0]['cam_removed'];r['clear']=False
  r['swept_intersections'][0]['intersection_volume_mm3']=1.
  r['swept_intersections'][0]['interferes']=True
  with self.assertRaisesRegex(ValueError,'cam-absent approach is blocked'):self.metadata(e)
 def test_negative_control_and_inventory_required(self):
  e=copy.deepcopy(EVIDENCE);r=e['results'][1];r['clear']=True
  for c in r['swept_intersections']:c['intersection_volume_mm3']=0.;c['interferes']=False
  with self.assertRaisesRegex(ValueError,'negative control'):self.metadata(e)
  e=copy.deepcopy(EVIDENCE);e['results'][0]['swept_intersections'].pop()
  with self.assertRaisesRegex(ValueError,'incomplete collision inventory'):self.metadata(e)

if __name__=='__main__':unittest.main()
