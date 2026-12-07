"""Provider seam and HTTP generation controls; no worker/runtime changes."""
import base64
import copy
import hashlib
import io
import json
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch
import falcon
from falcon import testing
from mech.mech_endpoints import construct_mech_endpoints
from .parametric_parts import family_schemas,canonical_json
from .cad_generation import generation_plan,generate


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.recipe=family_schemas()[0]['default']
        app=falcon.App();construct_mech_endpoints(SimpleNamespace(manager=None,falconServer=app))
        self.client=testing.TestClient(app)

    def test_plans_reuse_compiled_cm_rows(self):
        for family in family_schemas():
            plan=generation_plan(family['default'])
            if family['id']=='voron-mgn7-rail':
                self.assertEqual(plan['schema'],'polari.native-rail-plan.v1')
                self.assertEqual(plan['units'],'mm')
                self.assertEqual(len(plan['interfaces']),10)
                continue
            if family['id']=='voron-deck-panel':
                self.assertEqual(plan['schema'],'polari.native-profile-plan.v1')
                self.assertEqual(plan['units'],'mm')
                self.assertEqual(plan['analytic_profile']['extrusion']['length_mm'],3)
                continue
            self.assertEqual(plan['units'],'cm')
            self.assertEqual(plan['nodes'][-1]['id'],plan['root'])
            self.assertEqual(len(plan['nodes']),len({n['id'] for n in plan['nodes']}))
        cylinder=generation_plan(self.recipe)['nodes'][0]
        self.assertEqual(cylinder['parameters']['radius'],.35)

    def test_missing_worker_and_invalid_recipe(self):
        with patch('mathshapes.cad_remote.remote_post',return_value={'ok':False,'error':'no worker'}) as remote:
            response=self.client.simulate_post('/api/mech/parametric/generate',json={'recipe':self.recipe})
            self.assertEqual(response.status_code,503);self.assertEqual(response.json['error'],'no worker')
            self.assertEqual(remote.call_args.args[0],'/cad/generate')
            remote.reset_mock()
            self.recipe['units']='inch'
            response=self.client.simulate_post('/api/mech/parametric/generate',json={'recipe':self.recipe})
            self.assertEqual(response.status_code,400);remote.assert_not_called()

    def test_artifact_identity_and_integrity(self):
        plan=generation_plan(self.recipe)
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as z:z.writestr('Document.xml','<Document/>')
        raw=buffer.getvalue()
        reply=dict(ok=True,format='fcstd',filename='compact-'+plan['geometry_revision']+'.FCStd',
                   contentType='application/octet-stream',contentBase64=base64.b64encode(raw).decode(),
                   sha256=hashlib.sha256(raw).hexdigest(),geometry_revision=plan['geometry_revision'],
                   plan_sha256=hashlib.sha256(canonical_json(plan).encode()).hexdigest(),
                   verification=dict(status='roundtrip-passed',source_equivalence_checked=False,physical_qualification=False))
        # Transport acceptance fixture only, not a native CAD proof.
        with patch('mathshapes.cad_remote.remote_post',return_value=reply):
            self.assertTrue(generate(self.recipe)['ok'])
        for change in [{'geometry_revision':'0'*64},{'sha256':'0'*64},{'plan_sha256':'0'*64},{'contentBase64':'not base64'},
                       {'verification':{'status':'passed'}},{'contentBase64':base64.b64encode(b'BREP').decode(),'sha256':hashlib.sha256(b'BREP').hexdigest()}]:
            bad=copy.deepcopy(reply);bad.update(change)
            with self.subTest(change=change),patch('mathshapes.cad_remote.remote_post',return_value=bad):
                response=self.client.simulate_post('/api/mech/parametric/generate',json={'recipe':self.recipe})
                self.assertEqual(response.status_code,502);self.assertFalse(response.json['ok'])


if __name__=='__main__':unittest.main()
