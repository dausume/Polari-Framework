"""Synthetic exact envelope-to-belt matching; no hardware-qualified candidates."""
import copy
import json
import unittest
from types import SimpleNamespace
from mech import mech_belt_search_selftest as search_tests
from mech.custom.belt_search import _prepare,_digest,execute_belt_search
from mech.mech_belt_basis import MechBeltSearchRun
from motors import stepper_selftest as motor_fixtures
from motors.custom.stepper_envelope import _revision,ENVELOPE_REVISION,_evaluate
from motors.custom.stepper_dynamics import MODEL_REVISION,TOPOLOGY
from motors.motor_basis import MotorVerificationRun


class BeltDutyTests(unittest.TestCase):
    def setUp(self):
        search_tests.SearchPreparationTests.setUp(self)
        f=motor_fixtures.StepperTests();f.setUp()
        self.manager.objectTables['MotorDesignDefinition']={'m':SimpleNamespace(name='test-motor',topology=TOPOLOGY,
            params_json=json.dumps(f.p),drive_json=json.dumps(f.d),provenance_id='synthetic-only')}
        self.manager.objectTables['MechLoadCase']={'l':SimpleNamespace(name='load',loads_json='[]',rotary_dynamics_json=json.dumps({
            'inertia_kg_m2':.0002,'inertia_basis':'synthetic','loss_basis':'ideal',
            'viscous_nm_s_per_rad':0.,'static_friction_nm':0.,'kinetic_friction_nm':0.}))}
        drive=self.manager.objectTables['MechBeltDriveDefinition']['drive']
        drive.motor_design_ref='test-motor';drive.load_case_ref='load'
        self.envelope=dict(design='test-motor',topology=TOPOLOGY,provenance_id='synthetic-only',params=f.p,drive=f.d,
            cases=[dict(name='ratio-1',step_rate_hz=0.,initial_state=f.initial,load=dict(f.load,inertia_kg_m2=.0002)),
                   dict(name='ratio-1.25',step_rate_hz=0.,initial_state=f.initial,load=dict(f.load,inertia_kg_m2=.0002/1.25**2))],
            protocol=dict(duration_s=.003,dt_s=.000025,window_s=.001,start_delay_s=.0001,pulse_high_fraction=.5,budget=2),
            policy=dict(speed_error_max_rad_s=.05,tracking_error_max_rad=.02,phase_current_max_a=1.1,
                energy_residual_max_j=1e-8,provenance='synthetic-only'),
            model_revision=MODEL_REVISION,envelope_revision=ENVELOPE_REVISION,implementation_revision=_revision())
        self.duty=dict(name='test-duty',kind='finite-envelope-case',coupling_model='ideal-rigid-lossless',
            envelope_ref='envelope',envelope_input_revision='',load_case_ref='load',
            target_output_speed_rad_s=0.,output_load_torque_nm=0.,initial_state=f.initial)
        self.spec.budget=2
        self.term.name='speed-error';self.term.unit='rad/s';self.term.is_positive=False
        self.term.normalization_json='{"method":"min-max","min":0,"max":1}'
        self.concept.term_weights_json='[{"term":"speed-error","weight":1}]'
        self.spec.metric_bindings_json='{"speed-error":{"metric":"output_speed_error_rad_s","transform":"identity"}}'

    def saved(self,count=2):
        results=dict(case_results=[_evaluate(self.envelope,c) for c in self.envelope['cases'][:count]],stop_reason='batch_complete')
        row=MotorVerificationRun(name='envelope',design_ref='test-motor',kind='sim-operating-envelope',
            model_revision=MODEL_REVISION,inputs_json=json.dumps(self.envelope),input_revision=_digest(self.envelope),
            result_json=json.dumps(results),result_revision=_digest(results))
        self.manager.objectTables['MotorVerificationRun']={'e':row}
        self.duty['envelope_input_revision']=row.input_revision
        self.spec.duty_cases_json=json.dumps([self.duty])
        snapshot=_prepare(self.manager,'test-search')
        run=MechBeltSearchRun(name='search',snapshot_json=json.dumps(snapshot),input_revision=_digest(snapshot),domain_size=2)
        self.manager.objectTables['MechBeltSearchRun']={'s':run}
        return run

    def test_exact_reflection_and_frozen_source_isolation(self):
        row=self.saved()
        self.manager.objectTables['MotorDesignDefinition'].clear()
        self.manager.objectTables['MotorVerificationRun'].clear()
        self.manager.objectTables['MechLoadCase'].clear()
        result=execute_belt_search(self.manager,run='search',batch_size=2)
        self.assertTrue(result['ok'],result)
        self.assertEqual(result['provisional_ranking'],[0,1])
        self.assertEqual(result['qualified_candidates'],[])
        candidates=json.loads(row.results_json)
        self.assertEqual([c['checks'][1]['status'] for c in candidates],['pass','pass'])
        self.assertAlmostEqual(candidates[1]['checks'][1]['case']['load']['inertia_kg_m2'],.000128)
        self.assertEqual(candidates[0]['score'],1.)

    def test_missing_or_unevaluated_cases_penalize_score_not_fake_evidence(self):
        row=self.saved(count=1)
        result=execute_belt_search(self.manager,run='search',batch_size=2)
        self.assertTrue(result['ok'],result)
        candidates=json.loads(row.results_json)
        self.assertEqual(candidates[1]['checks'][1]['status'],'unassessed')
        self.assertEqual(candidates[1]['score_breakdown']['termsMissing'],['speed-error'])
        self.assertEqual(candidates[1]['score'],0.)
        self.assertEqual(candidates[1]['eligibility'],'provisional')
        self.assertEqual(candidates[0]['score'],1.)
        self.envelope['cases'][1]['load']['inertia_kg_m2']*=1.01
        row=self.saved()
        execute_belt_search(self.manager,run='search',batch_size=2)
        self.assertEqual(json.loads(row.results_json)[1]['checks'][1]['status'],'unassessed')

    def test_failed_motor_gate_cannot_be_outscored(self):
        self.envelope['policy']['phase_current_max_a']=.01
        row=self.saved()
        report=execute_belt_search(self.manager,run='search',batch_size=2)
        self.assertTrue(report['ok'],report)
        self.assertEqual(report['failed_candidates'],[0,1])
        self.assertIsNone(report['best_evaluated_candidate'])
        self.assertEqual(json.loads(row.results_json)[0]['score'],1.)


    def test_nonzero_speed_and_torque_reflection(self):
        import math
        self.duty['target_output_speed_rad_s']=1000*math.pi/(2*10*4)
        self.duty['output_load_torque_nm']=.02
        self.envelope['cases'][0]['step_rate_hz']=1000.
        self.envelope['cases'][1]['step_rate_hz']=1250.
        self.envelope['cases'][0]['load']['opposing_torque_nm']=.02
        self.envelope['cases'][1]['load']['opposing_torque_nm']=.02/1.25
        row=self.saved()
        report=execute_belt_search(self.manager,run='search',batch_size=2)
        self.assertTrue(report['ok'],report)
        candidates=json.loads(row.results_json)
        gate=candidates[1]['checks'][1]
        self.assertEqual(gate['case']['step_rate_hz'],1250.)
        self.assertAlmostEqual(gate['case']['load']['opposing_torque_nm'],.016)
        value=candidates[1]['scoring_rows']['ContextualizedValue'][0]['pre_normalized_value']
        self.assertAlmostEqual(value,abs(gate['case_result']['metrics']['mean_speed_rad_s']/1.25-self.duty['target_output_speed_rad_s']))
        self.duty['initial_state']=dict(self.duty['initial_state'],theta_rad=.001)
        row=self.saved()
        execute_belt_search(self.manager,run='search',batch_size=2)
        self.assertEqual(json.loads(row.results_json)[1]['checks'][1]['status'],'unassessed')

    def test_refuse_model_mismatch_multiple_duties_and_units(self):
        row=self.saved()
        motor=self.manager.objectTables['MotorDesignDefinition']['m']
        params=json.loads(motor.params_json);params['resistance_ohm']=3.
        motor.params_json=json.dumps(params)
        with self.assertRaises(ValueError):_prepare(self.manager,'test-search')
        motor.params_json=json.dumps(self.envelope['params'])
        self.spec.duty_cases_json=json.dumps([self.duty,self.duty])
        snapshot=_prepare(self.manager,'test-search')
        row.snapshot_json=json.dumps(snapshot);row.input_revision=_digest(snapshot)
        self.assertFalse(execute_belt_search(self.manager,run='search')['ok'])
        self.spec.duty_cases_json=json.dumps([self.duty])
        self.term.unit='rpm'
        snapshot=_prepare(self.manager,'test-search')
        row.snapshot_json=json.dumps(snapshot);row.input_revision=_digest(snapshot)
        self.assertFalse(execute_belt_search(self.manager,run='search')['ok'])


if __name__=='__main__':
    unittest.main()
