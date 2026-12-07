import ast
import copy
import json
from pathlib import Path
import sys
import unittest
from .loose_study import build,ASSEMBLY,SCREW,UPRIGHT
from .corner_rows import resolve_part_refs
from .process import replay
ROOT=None
class LooseStudyTests(unittest.TestCase):
    def setUp(self):self.result=build(ROOT)
    def test_scope_and_identity(self):
        r=self.result;rows=r['rows']
        self.assertEqual(len(rows['MechPartInstance']),4)
        self.assertEqual(sum(m['quantity'] for m in json.loads(rows['CompositionNode'][0]['members_json'])),4)
        self.assertEqual(len(resolve_part_refs(r['recipe'],rows)),4)
        self.assertFalse(rows.get('MechJoint'))
        self.assertEqual(rows['MechAssembly'][0]['ground_instance'],'')
        for i in rows['MechPartInstance']:
            self.assertEqual(i['quantity_role'],'body')
            self.assertEqual(json.loads(i['placement_json'])['origin'],[0,0,0])
        original=json.loads((ROOT/'assembly/ROWS.json').read_text())
        self.assertEqual(len(original['rows']['MechPartInstance']),3)
        self.assertNotIn(SCREW,[i['name'] for i in original['rows']['MechPartInstance']])
    def test_recipe_evidence_and_order(self):
        r=self.result
        with self.assertRaises(ValueError):replay(r['recipe'])
        result=replay(r['recipe'],verified_evidence=list(r['evidence']))
        self.assertTrue(result['final_facts']['tool_inserted'])
        self.assertFalse(result['final_facts']['tight_seat_verified'])
        self.assertFalse(any(s['physical_completion_verified'] for s in result['states']))
        bad=copy.deepcopy(r['recipe']);bad['initial_facts']['rear_upright_present']=True
        with self.assertRaises(ValueError):replay(bad,verified_evidence=list(r['evidence']))
        with self.assertRaises(ValueError):replay(r['recipe'],selected=['tool-insert'],verified_evidence=list(r['evidence']))
        self.assertEqual(r['animation_plan']['E_slide']['start_offset_mm'],[0,-35,0])
        self.assertFalse(r['animation_plan']['rear_upright']['visible_before_slide'])
    def test_actual_schemas_and_features(self):
        from mech.objects.catalog._shared import FEATURE_KINDS,FEATURE_ROLES
        modules=Path(__file__).resolve().parents[3];rows=self.result['rows']
        for cls,rr in rows.items():
            file=next(modules.glob('*/objects/*/'+cls+'.py'))
            ctor=next(n for n in ast.walk(ast.parse(file.read_text())) if isinstance(n,ast.FunctionDef) and n.name=='__init__')
            fields={a.arg for a in ctor.args.args}-{'self','manager'}
            for row in rr:self.assertFalse(set(row)-fields)
        variants={v['name'] for v in rows['MechPartVariant']}
        for f in rows['MechFeature']:
            self.assertIn(f['kind'],FEATURE_KINDS);self.assertIn(f['role'],FEATURE_ROLES)
            self.assertIn(f['variant_ref'],variants);self.assertEqual(f['basis'],'knob')
        self.assertEqual({f['role'] for f in rows['MechFeature']},{'male','female'})
    def test_portable_paths(self):
        import hashlib
        r=self.result
        for b in r['geometry_bindings']:
            self.assertNotIn('mesh_absolute_path',b)
            a=b['asset'];path=Path(a['path'])
            self.assertFalse(path.is_absolute());self.assertNotIn('..',path.parts)
            self.assertEqual(a['units'],'mm');self.assertEqual(a['coordinates'],'world')
            self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),a['sha256'])
            self.assertEqual(b['mesh']['path'],a['path'])
        for e in r['evidence'].values():
            path=Path(e['path']);self.assertFalse(path.is_absolute());self.assertNotIn('..',path.parts)
            self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),e['sha256'])
        for f in r['rows']['MechFeature']:
            dims=json.loads(f['dims_json'])
            self.assertEqual(dims['wb_local_positive_z_world'],[1,0,0])
            self.assertIn('changes sign',dims['rh_phase_convention'])

    def test_evidence_limitations_preserved(self):
        r=self.result
        self.assertIn('distance0',r['geometry_status']['head'])
        self.assertIn('inconclusive',r['geometry_status']['shaft'])
        tool=r['animation_plan']['tools_separate'][0]
        self.assertEqual(tool['roll_degrees'],30)
        self.assertFalse(tool['rotate_or_tighten'])
        self.assertIsNone(tool['part_quantity'])
        self.assertAlmostEqual(tool['socket_insertion_depth_mm'],.99)

if __name__=='__main__':
    ROOT=Path(sys.argv.pop(1));unittest.main()
