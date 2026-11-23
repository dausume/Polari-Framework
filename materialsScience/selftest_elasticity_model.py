"""Exercise the existing object binding/execution path with real scikit-fem."""
import copy,json,unittest
from types import SimpleNamespace
from unittest.mock import patch
from materialsScience.engines import elasticity_model as adapter
from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
from materialsScience.scale_execution import ENGINE_REGISTRY
from materialsScience.model_execution import execute_model
from materialsScience.component_binding import validate_model
from materialsScience.selftest_engine_models import _StubManager


def configured():
    mgr=_StubManager()
    for row in SEED_ENGINE_MODEL_TEMPLATES:mgr.add('EngineModelTemplate',SimpleNamespace(**row))
    material=mgr.add('MaterialScaleDefinition',SimpleNamespace(name='elastic-fixture',parameters_json=json.dumps(dict(E=200e9,nu=.3))))
    model=mgr.add('FEMModelDefinition',SimpleNamespace(name='tension-fixture',physics_ref='fem-elasticity-2d',enabled=True,
        domain_json=json.dumps(dict(shape='rectangle',width=.02,height=.01,lengthUnit='m')),
        materials_json=json.dumps(dict(domain=dict(youngsModulus=dict(kind='objectRef',className='MaterialScaleDefinition',name=material.name,path='parameters_json.E'),poissonRatio=.3))),
        boundary_conditions_json=json.dumps(dict(tractions=[dict(edge='right',tx=5e6)],fixedEdges=[dict(edge='left',dof='x'),dict(edge='bottom',dof='y')])),
        source_terms_json='{}',mesh_json=json.dumps(dict(refine=2)),solver_json=json.dumps(dict(includeField=True)),last_result_json='{}',last_executed_at=''))
    return mgr,model,material


class ElasticityModelTests(unittest.TestCase):
    def test_real_object_execution_and_material_edit(self):
        mgr,model,material=configured()
        out=execute_model(mgr,model.name)
        self.assertTrue(out['ok'],out);self.assertTrue(out['persisted'])
        result=out['result'];self.assertAlmostEqual(result['meanStress']['sxx']/5e6,1,places=6)
        self.assertEqual(json.loads(model.last_result_json),result)
        self.assertEqual(out['resolved']['youngsModulus']['kind'],'objectRef')
        before=max(abs(v[0]) for v in result['tensorField']['displacement'])
        material.parameters_json=json.dumps(dict(E=100e9,nu=.3))
        new=execute_model(mgr,model.name);self.assertTrue(new['ok'],new)
        after=max(abs(v[0]) for v in new['result']['tensorField']['displacement'])
        self.assertAlmostEqual(after/before,2,places=6)
        self.assertNotEqual(result['provenance']['inputSha256'],new['result']['provenance']['inputSha256'])

    def test_registry_refuses_wrong_units_unknown_geometry_and_invalid_values(self):
        base=dict(width=.02,height=.01,lengthUnit='m',youngsModulus=200e9,poissonRatio=.3,tractions=[dict(edge='right',tx=5e6)],fixedEdges=[dict(edge='left',dof='xy')],refine=2)
        for change in [dict(lengthUnit='mm'),dict(holeRadius=.001),dict(width=float('nan')),dict(refine=2.5),dict(refine=6),dict(tractions=[]),dict(fixedEdges=[]),dict(includeField='false'),dict(assumption='3D'),dict(poissonRatio=.5)]:
            out=ENGINE_REGISTRY['fem.elasticity-2d'](dict(base,**change));self.assertFalse(out['ok'],change)

    def test_model_rejects_ignored_geometry_and_bc(self):
        for field,value in [('domain_json',dict(shape='mesh',width=.02,height=.01,lengthUnit='m')),('domain_json',dict(shape='rectangle',width=.02,height=.01,lengthUnit='m',holeRadius=.001)),('boundary_conditions_json',[dict(type='contact')]),('solver_json',dict(contact=True)),('source_terms_json',dict(bodyForce=1))]:
            mgr,model,_=configured();setattr(model,field,json.dumps(value))
            self.assertFalse(validate_model(mgr,model)['ok'])
            with patch.object(adapter.fem_engine,'solve_elasticity_2d',side_effect=AssertionError('must refuse before solve')):
                self.assertFalse(execute_model(mgr,model.name)['ok'])

    def test_missing_backend_and_nonfinite_result_refuse(self):
        base=dict(width=.02,height=.01,lengthUnit='m',youngsModulus=200e9,poissonRatio=.3,tractions=[dict(edge='right',tx=5e6)],fixedEdges=[dict(edge='left',dof='xy')])
        with patch.object(adapter.fem_engine,'elastic_capability',return_value=dict(available=False,suggestion='install existing backend')):
            self.assertFalse(adapter.run(base)['ok'])
        with patch.object(adapter.fem_engine,'solve_elasticity_2d',return_value=dict(ok=True,value=float('nan'))):
            self.assertFalse(adapter.run(base)['ok'])

if __name__=='__main__':unittest.main()
