"""Run with python -m mech.custom.profiles.corner_fixture_selftest."""
import ast
import copy
import json
from pathlib import Path
import unittest
from .corner_fixture import fixture_rows,fixture_report,NAME

class CornerTests(unittest.TestCase):
    def test_world_frames_and_nominal_dof(self):
        r=fixture_report()
        self.assertLess(r['reference_separation_mm'],1e-12)
        self.assertAlmostEqual(r['normal_dot'],-1)
        self.assertEqual(r['contact_reference_frames'][0]['origin_mm'],[7.5,0,100])
        self.assertEqual(r['dof_report']['assembly_mobility'],0)
        self.assertTrue(r['dof_report']['ok'])
        self.assertEqual(r['dof_report']['under_constrained'],[])
        self.assertTrue(all(x['free_count']==0 for x in r['dof_report']['instances'].values()))
        self.assertEqual(r['rows']['InterfaceDefinition'][0]['retention_scheme'],'none')
        self.assertEqual(len(json.loads(r['rows']['InterfaceDefinition'][0]['dof_removed_json'])),6)
        self.assertEqual(r['rows']['MechJoint'][0]['fastener_refs_json'],'[]')

    def test_geometry_negative_is_not_hidden_by_count(self):
        rows=fixture_rows();p=json.loads(rows['MechPartInstance'][1]['placement_json'])
        p['origin'][0]+=1;rows['MechPartInstance'][1]['placement_json']=json.dumps(p)
        r=fixture_report(rows)
        self.assertAlmostEqual(r['reference_separation_mm'],1)
        self.assertEqual(r['dof_report']['assembly_mobility'],0)
        # The count alone cannot detect this deliberately displaced reference.

    def test_removed_constraint_restores_free_body(self):
        rows=fixture_rows();rows['MechJoint']=[]
        from mech.custom.analyses import assembly_dof
        from .corner_fixture import manager_from_rows
        r=assembly_dof(manager_from_rows(rows),assembly=NAME)
        self.assertEqual(r['instances'][NAME+'-B']['free_count'],6)
        self.assertEqual(r['under_constrained'][0]['instance'],NAME+'-B')

    def test_constructor_fields_and_composition_links(self):
        rows=fixture_rows();modules=Path(__file__).resolve().parents[3]
        for cls,values in rows.items():
            matches=list(modules.glob('*/objects/*/'+cls+'.py'));self.assertEqual(len(matches),1,cls)
            tree=ast.parse(matches[0].read_text())
            ctor=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__init__')
            fields={a.arg for a in ctor.args.args}-{'self','manager'}
            for row in values:self.assertFalse(set(row)-fields,(cls,set(row)-fields))
        members=json.loads(rows['CompositionNode'][0]['members_json'])
        self.assertEqual({m['ref'] for m in members},{i['component_ref'] for i in rows['MechPartInstance']})
        self.assertEqual(sum(m['quantity'] for m in members),2)
        variants={v['name']:v for v in rows['MechPartVariant']}
        self.assertEqual([variants[i['variant_ref']]['length_mm'] for i in rows['MechPartInstance']],[200,100])
        for v in variants.values():
            self.assertEqual(set(json.loads(v['interfaces_json'])),{f['name'] for f in rows['MechFeature'] if f['variant_ref']==v['name']})

if __name__=='__main__':unittest.main()
