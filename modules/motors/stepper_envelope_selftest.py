"""Synthetic discrete-envelope coverage, exact lookup, gates and persistence."""
import contextlib
import copy
import inspect
import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from motors import stepper_selftest as fixtures
from motors.custom.stepper_envelope import (prepare_stepper_envelope,execute_stepper_envelope,
    lookup_stepper_envelope,_digest,_revision,ENVELOPE_REVISION,_events,_evaluate)
from motors.custom.stepper_dynamics import MODEL_REVISION,TOPOLOGY
from motors.motor_basis import MotorVerificationRun
from motors.stepper_seed import SEED_STEPPER_ANALYSES,SEED_STEPPER_SOLUTIONS
from polariNoCode import graph_builder as gb


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.StepperTests();f.setUp()
        self.motor=SimpleNamespace(name='fixture-motor',topology=TOPOLOGY,params_json=json.dumps(f.p),
            drive_json=json.dumps(f.d),provenance_id='synthetic-only')
        self.cases=[dict(name='hold',step_rate_hz=0.,load=f.load,initial_state=f.initial),
            dict(name='overload',step_rate_hz=0.,load=dict(f.load,opposing_torque_nm=.3),initial_state=f.initial)]
        self.protocol=dict(duration_s=.03,dt_s=.000025,window_s=.01,start_delay_s=.0001,pulse_high_fraction=.5,budget=2)
        self.policy=dict(speed_error_max_rad_s=.05,tracking_error_max_rad=.02,phase_current_max_a=1.1,
            energy_residual_max_j=1e-8,provenance='synthetic-test-policy-only')
        self.manager=SimpleNamespace(objectTables={'MotorDesignDefinition':{'motor':self.motor},
            'AnalysisDefinition':{s['name']:SimpleNamespace(**s) for s in SEED_STEPPER_ANALYSES}})

    def snapshot(self):
        return dict(design=self.motor.name,topology=TOPOLOGY,provenance_id='synthetic-only',
            params=json.loads(self.motor.params_json),drive=json.loads(self.motor.drive_json),
            cases=copy.deepcopy(self.cases),protocol=dict(self.protocol),policy=dict(self.policy),
            model_revision=MODEL_REVISION,envelope_revision=ENVELOPE_REVISION,implementation_revision=_revision())

    def saved(self):
        snapshot=self.snapshot();results=dict(case_results=[],stop_reason='not_started')
        row=MotorVerificationRun(name='envelope',design_ref=self.motor.name,kind='sim-operating-envelope',
            input_revision=_digest(snapshot),model_revision=MODEL_REVISION,inputs_json=json.dumps(snapshot),
            result_json=json.dumps(results),result_revision=_digest(results))
        self.manager.objectTables['MotorVerificationRun']={'run':row}
        return row

    def test_resume_isolated_from_live_rows_and_exact_lookup(self):
        row=self.saved()
        first=execute_stepper_envelope(self.manager,run=row.name)
        self.assertTrue(first['ok'],first)
        self.assertEqual(first['case_results'][0]['status'],'passed')
        self.assertEqual(first['evaluated_count'],1)
        self.manager.objectTables['MotorDesignDefinition'].clear()
        fields={k:getattr(row,k) for k in inspect.signature(MotorVerificationRun.__init__).parameters if k not in ('self','manager')}
        restored=MotorVerificationRun(**fields)
        self.manager.objectTables['MotorVerificationRun']['run']=restored
        final=execute_stepper_envelope(self.manager,run=row.name)
        self.assertTrue(final['ok'],final)
        self.assertEqual(final['case_results'][1]['status'],'failed')
        self.assertTrue(final['exhaustive'])
        self.assertFalse(final['hardware_validated'])
        original=restored.result_json
        self.assertEqual(execute_stepper_envelope(self.manager,run=row.name)['evaluated_count'],2)
        self.assertEqual(restored.result_json,original)
        args=dict(run=row.name,input_revision=row.input_revision,case_json=json.dumps(self.cases[0]))
        found=lookup_stepper_envelope(self.manager,**args)
        self.assertTrue(found['ok'],found)
        self.assertFalse(lookup_stepper_envelope(self.manager,**dict(args,input_revision='wrong'))['ok'])
        changed=copy.deepcopy(self.cases[0]);changed['load']['inertia_kg_m2']=.001
        self.assertFalse(lookup_stepper_envelope(self.manager,**dict(args,case_json=json.dumps(changed)))['ok'])

    def test_budget_integrity_and_numerical_refusal(self):
        self.protocol['budget']=1
        row=self.saved()
        report=execute_stepper_envelope(self.manager,run=row.name,batch_size=10)
        self.assertEqual(report['stop_reason'],'budget_exhausted')
        self.assertEqual(report['domain_size'],2)
        self.assertFalse(report['exhaustive'])
        row.result_json='{}'
        self.assertFalse(execute_stepper_envelope(self.manager,run=row.name)['ok'])
        self.protocol['dt_s']=.01
        row=self.saved()
        report=execute_stepper_envelope(self.manager,run=row.name)
        self.assertEqual(report['case_results'][0]['status'],'refused')
        self.assertNotIn('metrics',report['case_results'][0])
        row=self.saved();snapshot=json.loads(row.inputs_json);snapshot['implementation_revision']='old-code'
        row.inputs_json=json.dumps(snapshot);row.input_revision=_digest(snapshot)
        self.assertFalse(execute_stepper_envelope(self.manager,run=row.name)['ok'])

    def test_constant_rate_direction_and_policy(self):
        case=copy.deepcopy(self.cases[0]);case['step_rate_hz']=-1000.
        events=_events(case,self.protocol)
        self.assertEqual(events[0]['direction'],-1)
        self.assertEqual(events[1]['time_s'],self.protocol['start_delay_s'])
        self.assertTrue(all(a['time_s']<b['time_s'] for a,b in zip(events,events[1:])))
        report=_evaluate(self.snapshot(),case)
        self.assertEqual(report['status'],'failed')
        self.assertLess(report['metrics']['target_speed_rad_s'],0.)
        self.assertGreater(report['steps_commanded'],0)
        # Loss of a complete electrical cycle cannot be offset by loose limits.
        snapshot=self.snapshot()
        for key in set(snapshot['policy'])-{'provenance'}:snapshot['policy'][key]=1e6
        report=_evaluate(snapshot,self.cases[1])
        self.assertEqual(report['status'],'failed')
        self.assertFalse(report['checks'][-1]['ok'])

    def test_generic_prepare_tree_serialization_and_refusals(self):
        from objectTreeManagerDecorators import managerObject
        with contextlib.redirect_stdout(io.StringIO()),patch('polariApiServer.persist_debounce.schedule_persist') as persist:
            manager=managerObject(hasServer=False,hasDB=False)
            manager.objectTables.update(self.manager.objectTables)
            args=dict(design=self.motor.name,cases_json=json.dumps(self.cases),protocol_json=json.dumps(self.protocol),
                policy_json=json.dumps(self.policy),run='saved-envelope')
            solution=next(s for s in SEED_STEPPER_SOLUTIONS if s['name']=='motors-run-prepare-stepper-envelope')
            prepared=gb.execute(json.loads(solution['definition']),manager=manager,params=args).final_return_value
            self.assertTrue(prepared['ok'],prepared)
            persist.assert_called_once()
            self.assertFalse(prepare_stepper_envelope(manager,**args)['created'])
            solution=next(s for s in SEED_STEPPER_SOLUTIONS if s['name']=='motors-run-execute-stepper-envelope')
            result=gb.execute(json.loads(solution['definition']),manager=manager,
                params=dict(run=args['run'],batch_size=2)).final_return_value
            self.assertTrue(result['ok'],result)
            row=next(iter(manager.objectTables['MotorVerificationRun'].values()))
            payload=manager.getJSONdictForClass(passedInstances=[row])[0]['data'][0]
            self.assertEqual(payload['kind'],'sim-operating-envelope')
            self.assertEqual(_digest(json.loads(payload['result_json'])),payload['result_revision'])
            self.assertFalse(prepare_stepper_envelope(manager,**dict(args,policy_json='{}'))['ok'])
            self.assertFalse(prepare_stepper_envelope(manager,**dict(args,cases_json=json.dumps(self.cases*2)))['ok'])
            changed=dict(self.policy,speed_error_max_rad_s=.1)
            self.assertFalse(prepare_stepper_envelope(manager,**dict(args,policy_json=json.dumps(changed)))['ok'])


if __name__=='__main__':
    unittest.main()
