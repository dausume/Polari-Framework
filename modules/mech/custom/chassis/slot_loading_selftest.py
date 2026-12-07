"""Contract tests against the frozen local slot-study evidence, no CAD runtime."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from .slot_loading import build,validate_contract,sample_motion,ASSEMBLY,BEAM,NUT,_asset
from .corner_rows import resolve_part_refs
from .process import replay

ROOT=None


class SlotLoadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=build(ROOT)

    def test_two_planned_bodies_and_real_membership(self):
        c=self.base;rows=c['rows']
        self.assertEqual(len(rows['MechPartInstance']),2)
        members=json.loads(rows['CompositionNode'][0]['members_json'])
        self.assertEqual(sum(x['quantity'] for x in members),2)
        self.assertEqual({x['name'] for x in resolve_part_refs(c['recipe'],rows)},{BEAM,NUT})
        self.assertEqual(rows['MechAssembly'][0]['ground_instance'],'')
        self.assertFalse(rows.get('MechJoint'))
        self.assertTrue(all(v['family_ref']=='' for v in rows['MechPartVariant']))
        self.assertTrue(all(x['shape_ref']=='' for x in rows['PartComponentDefinition']))
        bad=copy.deepcopy(c);bad['rows']['CompositionNode'][0]['members_json']='[]'
        with self.assertRaises(ValueError):resolve_part_refs(bad['recipe'],bad['rows'])
        bad=copy.deepcopy(c);bad['rows']['MechPartInstance'][1]['assembly_ref']='other'
        with self.assertRaises(ValueError):resolve_part_refs(bad['recipe'],bad['rows'])
        self.assertFalse(c['hex_failed_comparison']['included_as_body'])

    def test_actual_constructor_fields(self):
        modules=Path(__file__).resolve().parents[3]
        for cls,records in self.base['rows'].items():
            file=next(modules.glob('*/objects/*/'+cls+'.py'))
            ctor=next(n for n in ast.walk(ast.parse(file.read_text())) if isinstance(n,ast.FunctionDef) and n.name=='__init__')
            allowed={a.arg for a in ctor.args.args}-{'self','manager'}
            for row in records:self.assertFalse(set(row)-allowed,(cls,set(row)-allowed))

    def test_process_replay_is_evidence_gated_and_planned_only(self):
        c=self.base;ids=list(c['evidence'])
        with self.assertRaises(ValueError):replay(c['recipe'])
        with self.assertRaises(ValueError):replay(c['recipe'],verified_evidence=ids[:-1])
        with self.assertRaises(ValueError):replay(c['recipe'],selected=['slide-square-nut'],verified_evidence=ids)
        result=replay(c['recipe'],verified_evidence=ids)
        self.assertEqual(result['final_facts']['nut_source_z_mm'],-97.)
        self.assertTrue(result['final_facts']['slot_loading_plan_complete'])
        self.assertTrue(all(not s['physical_completion_verified'] and s['motion'] is None for s in result['states']))
        self.assertTrue(all('motion' not in op for op in c['recipe']['operations']))
        bad=copy.deepcopy(c['recipe']);bad['initial_facts']['nut_roll_deg']=1
        with self.assertRaises(ValueError):replay(bad,verified_evidence=ids)

    def test_portable_hashed_assets_evidence_and_original_source_unchanged(self):
        c=self.base;ids=validate_contract(c,ROOT)
        self.assertEqual(set(ids),set(c['evidence']))
        for record in [x['asset'] for x in c['geometry_bindings']]+list(c['evidence'].values()):
            path=Path(record['path']);self.assertFalse(path.is_absolute());self.assertNotIn('..',path.parts)
            self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),record['sha256'])
        with self.assertRaises(ValueError):_asset(ROOT,'../STATE.md')
        with self.assertRaises(ValueError):_asset(ROOT,str(ROOT/'source/OCCURRENCES.json'))
        with self.assertRaises(ValueError):_asset(ROOT,'source/OCCURRENCES.json','0'*64)
        source=json.loads((ROOT/'assembly/ROWS.json').read_text())
        self.assertNotIn(NUT,[x['name'] for x in source['rows']['MechPartInstance']])
        self.assertEqual(len(source['rows']['MechPartInstance']),3)

    def test_exact_composition_preserves_world_beam_and_local_nut(self):
        c=self.base;ids=list(c['evidence']);bindings={b['instance_ref']:b for b in c['geometry_bindings']}
        self.assertEqual(bindings[BEAM]['asset']['coordinates'],'world')
        self.assertEqual(bindings[NUT]['asset']['coordinates'],'local')
        beam=next(x for x in c['rows']['MechPartInstance'] if x['name']==BEAM)
        self.assertEqual(json.loads(beam['placement_json'])['origin'],[0,0,0])
        source=c['animation_plan']['bounded_translation']['source_definition_to_world']['origin_mm']
        poses=[sample_motion(c,z,verified_evidence=ids) for z in [106.,100.,0.,-97.]]
        for z,p in zip([106.,100.,0.,-97.],poses):
            self.assertAlmostEqual(p['origin'][0],source[0]+z,10)
            self.assertAlmostEqual(p['origin'][1],source[1]-4.25,10)
            self.assertAlmostEqual(p['origin'][2],source[2],10)
            self.assertAlmostEqual(sum(x*x for x in p['rotation']),1,12)
            self.assertEqual(p['rotation'],poses[0]['rotation'])
            self.assertFalse(p['physical_completion_verified'])
        nut=next(x for x in c['rows']['MechPartInstance'] if x['name']==NUT)
        self.assertEqual(json.loads(nut['placement_json'])['origin'],poses[0]['origin'])
        self.assertAlmostEqual(c['qualification']['continuous_envelope_minimum_clearance_mm'],.099999,10)

    def test_motion_refuses_roll_extrapolation_missing_evidence_and_bad_numbers(self):
        c=self.base;ids=list(c['evidence'])
        for z in [-97.00001,106.00001,float('nan'),float('inf'),True]:
            with self.assertRaises(ValueError):sample_motion(c,z,verified_evidence=ids)
        for roll in [1,.001,float('nan'),True]:
            with self.assertRaises(ValueError):sample_motion(c,0,roll_degrees=roll,verified_evidence=ids)
        with self.assertRaises(ValueError):sample_motion(c,0)
        with self.assertRaises(ValueError):sample_motion(c,0,verified_evidence=ids,apply_source_pose_again=True)
        for q in [[1,0,0,0],[2,0,0,0],[float('nan'),0,0,1]]:
            bad=copy.deepcopy(c);bad['animation_plan']['bounded_translation']['nut_local_to_source_quaternion_wxyz']=q
            with self.assertRaises(ValueError):sample_motion(bad,0,verified_evidence=ids)
        bad=copy.deepcopy(c);bad['animation_plan']['bounded_translation']['source_definition_to_world']['quaternion_wxyz']=[2,0,0,0]
        with self.assertRaises(ValueError):sample_motion(bad,0,verified_evidence=ids)

    def test_tampering_or_double_transform_is_rejected(self):
        c=self.base;ids=list(c['evidence'])
        bad=copy.deepcopy(c);bad['geometry_bindings'][1]['asset']['coordinates']='world'
        with self.assertRaises(ValueError):sample_motion(bad,0,verified_evidence=ids)
        bad=copy.deepcopy(c);beam=next(x for x in bad['rows']['MechPartInstance'] if x['name']==BEAM)
        beam['placement_json']=json.dumps({'origin':[1,2,3],'rotation':[1,0,0,0]})
        with self.assertRaises(ValueError):sample_motion(bad,0,verified_evidence=ids)
        variants=[copy.deepcopy(c) for _ in range(5)]
        variants[0]['animation_plan']['bounded_translation']['end_source_z_mm']=-98
        variants[1]['geometry_bindings'][1]['asset']['sha256']='0'*64
        variants[2]['qualification']['continuous_envelope_minimum_clearance_mm']=1.
        variants[3]['rows']['MechPartVariant'][1]['family_ref']='invented-catalogue-family'
        variants[4]['rows']['MechPartInstance'][1]['quantity']=True
        bad=copy.deepcopy(c);bad['animation_plan']['bounded_translation']['required_evidence']=[]
        with self.assertRaises(ValueError):sample_motion(bad,0)
        for bad in variants:
            with self.assertRaises(ValueError):validate_contract(bad,ROOT)


if __name__=='__main__':
    ROOT=Path(sys.argv.pop(1)).resolve();unittest.main()
