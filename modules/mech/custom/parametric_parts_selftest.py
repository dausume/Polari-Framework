"""Offline contract and adverse controls. Run with framework/modules on PYTHONPATH."""
import copy
import io
import json
import unittest
from types import SimpleNamespace
from .parametric_parts import family_schemas, normalize, compile_recipe, preview, revision
from .threads.metric_basic import manager_from_rows
from mathshapes.custom.shape_analysis import evaluate_point


class CompactPartsTests(unittest.TestCase):
    def setUp(self):
        self.spacer=family_schemas()[0]['default']
        self.plate=family_schemas()[1]['default']
        self.plate['features']=[dict(id='mount-A',kind='through-hole',x_mm=0,y_mm=0,diameter_mm=3)]

    def test_hole_move_changes_field_and_keeps_identity(self):
        before=compile_recipe(self.plate)
        self.plate['features'][0]['x_mm']=5
        after=compile_recipe(self.plate)
        self.assertNotEqual(before['revision'],after['revision'])
        for compiled, expected in [(before,False),(after,True)]:
            point=evaluate_point(manager_from_rows(compiled['rows']),compiled['shape_ref'],0,0,.3)
            self.assertEqual(point['inside'],expected)
        self.assertEqual(before['interfaces'][-1]['id'],after['interfaces'][-1]['id'])
        self.assertEqual(after['interfaces'][-1]['origin_mm'],[5,0,0])

    def test_feature_names_cannot_shadow_geometry(self):
        self.plate['features'][0]['id']='blank'
        c=compile_recipe(self.plate)
        names=[r['name'] for r in c['rows']['MathShapeDefinition']]
        self.assertEqual(len(names),len(set(names)))
        manager=manager_from_rows(c['rows'])
        self.assertTrue(evaluate_point(manager,c['shape_ref'],1,0,.3)['inside'])
        self.assertFalse(evaluate_point(manager,c['shape_ref'],0,0,.3)['inside'])

    def test_canonical_identity_and_serialization(self):
        recipe=copy.deepcopy(self.plate)
        recipe['features'].append(dict(id='mount-B',kind='through-hole',x_mm=10,y_mm=0,diameter_mm=3))
        before=revision(recipe);recipe['features'].reverse()
        self.assertEqual(before,revision(json.loads(json.dumps(recipe))))
        recipe['parameters']['width_mm']=40.0
        self.assertEqual(before,revision(recipe))
        normalize(recipe)

    def test_adverse_inputs_refused(self):
        cases=[]
        for value in [True,False,'3',None,float('nan'),float('inf'),0,-1,1e-100,0.001,10001]:
            r=copy.deepcopy(self.spacer);r['parameters']['thickness_mm']=value;cases.append(r)
        for change in [dict(units='cm'),dict(schema='v2'),dict(family='arbitrary-import'),dict(material='steel')]:
            r=copy.deepcopy(self.spacer);r.update(change);cases.append(r)
        r=copy.deepcopy(self.spacer);r['parameters']['inner_diameter_mm']=8;cases.append(r)
        r=copy.deepcopy(self.plate);r['features']*=2;cases.append(r)
        r=copy.deepcopy(self.plate);r['features'][0]['x_mm']=20;cases.append(r)
        r=copy.deepcopy(self.plate);r['features'][0]['id']='bottom';cases.append(r)
        for r in cases:
            with self.subTest(recipe=r),self.assertRaises(ValueError):normalize(r)

    def test_preview_uses_existing_sampler(self):
        result=preview(self.spacer,16)
        self.assertTrue(result['ok']);self.assertTrue(result['mesh']['points'])
        self.assertEqual(result['verification']['status'],'not-checked')
        self.assertEqual(result['shape_units'],'cm')
        for n in [True,4,100,24.5]:
            with self.assertRaises(ValueError):preview(self.spacer,n)

    def test_existing_family_revision_compatibility(self):
        # Pinned before adding the rod/tube families. Extending the registry
        # must not invalidate previously stored spacer/plate definitions.
        expected={
            'annular-spacer':'12789c4c2d6025c43a6876643b548b88d448ba07ba22c05bdb08dfbe1963b2ef',
            'drilled-plate':'04fb685d08570b77271f1dde02f864fcd83096a95119dd391a5db20a3c5c1f73',
        }
        for family in family_schemas():
            if family['id'] in expected:
                self.assertEqual(revision(family['default']),expected[family['id']])

    def test_rod_and_tube_geometry_and_semantics(self):
        families={s['id']:s['default'] for s in family_schemas()}
        rod=compile_recipe(families['solid-round-rod'])
        tube=compile_recipe(families['rectangular-tube'])
        for compiled, inside, outside in [
            (rod,[0,0,5],[.5,0,5]),
            (tube,[.95,0,5],[0,0,5]),
        ]:
            manager=manager_from_rows(compiled['rows'])
            self.assertTrue(evaluate_point(manager,compiled['shape_ref'],*inside)['inside'])
            self.assertFalse(evaluate_point(manager,compiled['shape_ref'],*outside)['inside'])
            self.assertFalse(evaluate_point(manager,compiled['shape_ref'],0,0,11)['inside'])
            self.assertEqual(compiled['interfaces'][1]['origin_mm'],[0,0,100])
            result=preview(compiled['recipe'],8)
            self.assertTrue(result['mesh']['points'])
        self.assertEqual(rod['interfaces'][-1]['kind'],'axial')
        self.assertEqual(rod['interfaces'][-1]['diameter_mm'],8)
        self.assertEqual(len(tube['interfaces']),6)
        self.assertEqual(tube['interfaces'][2]['origin_mm'],[9,0,0])
        self.assertEqual(tube['interfaces'][2]['axis'],[-1,0,0])
        changed=copy.deepcopy(families['solid-round-rod']);changed['parameters']['length_mm']=120
        self.assertNotEqual(revision(changed),rod['revision'])
        changed=copy.deepcopy(families['rectangular-tube']);changed['parameters']['wall_mm']=2
        self.assertNotEqual(revision(changed),tube['revision'])
        changed=compile_recipe(changed)
        self.assertTrue(evaluate_point(manager_from_rows(changed['rows']),changed['shape_ref'],.85,0,5)['inside'])
        self.assertFalse(evaluate_point(manager_from_rows(tube['rows']),tube['shape_ref'],.85,0,5)['inside'])

    def test_rod_and_tube_invalid_geometry(self):
        families={s['id']:s['default'] for s in family_schemas()}
        cases=[]
        for family in ['solid-round-rod','rectangular-tube']:
            for value in [False,0,.001,float('nan'),10001]:
                r=copy.deepcopy(families[family]);r['parameters']['length_mm']=value;cases.append(r)
            r=copy.deepcopy(families[family]);r['features']=self.plate['features'];cases.append(r)
        for wall in [0.001,5,6,4.999]:
            r=copy.deepcopy(families['rectangular-tube']);r['parameters']['wall_mm']=wall;cases.append(r)
        r=copy.deepcopy(families['solid-round-rod']);r['parameters']['diameter_mm']=-1;cases.append(r)
        for r in cases:
            with self.subTest(recipe=r),self.assertRaises(ValueError):normalize(r)

    def test_manifest_admits_real_routes(self):
        import importlib
        from pathlib import Path
        import falcon
        from falcon import testing
        manifest=json.loads((Path(__file__).parents[1]/'polari-app.json').read_text())
        module,method=manifest['endpoints'].split(':')
        app=falcon.App()
        getattr(importlib.import_module(module),method)(SimpleNamespace(manager=None,falconServer=app))
        client=testing.TestClient(app)
        families=client.simulate_get('/api/mech/parametric/families')
        self.assertEqual(families.status_code,200)
        self.assertEqual({f['id'] for f in families.json['families']},
                         {'annular-spacer','drilled-plate','solid-round-rod','rectangular-tube','voron-deck-panel','voron-mgn7-rail',
                          # pfp-1b: 6 earlier families + panel + shelf-bracket = 8; bracket corner: + corner-bracket = 9;
                          # flat-printable slot: + tslot-nut-sloped = 10; mpm-4: + angle-section = 11
                          'panel','shelf-bracket','corner-bracket','tslot-nut-sloped','angle-section'})
        result=client.simulate_post('/api/mech/parametric/preview',json={'recipe':self.spacer,'resolution':8})
        self.assertEqual(result.status_code,200)
        self.assertTrue(result.json['ok'])

    def test_api_routes_and_bad_payloads(self):
        from mech.parametric_api import ParametricPartsAPI
        # Test handlers without registering a tree object or mutating a manager.
        api=object.__new__(ParametricPartsAPI)
        for body in [b'null',b'[]',b'{',b'{}',b'x'*65537]:
            response=SimpleNamespace()
            api.on_post_preview(SimpleNamespace(bounded_stream=io.BytesIO(body)),response)
            self.assertEqual(response.status,'400 Bad Request')
        response=SimpleNamespace()
        body=json.dumps(dict(recipe=self.spacer,resolution=8)).encode()
        api.on_post_preview(SimpleNamespace(bounded_stream=io.BytesIO(body)),response)
        self.assertTrue(response.media['ok'])


if __name__=='__main__':unittest.main()
