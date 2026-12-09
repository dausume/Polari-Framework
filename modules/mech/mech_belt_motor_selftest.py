"""Synthetic rigid-belt analytical limits; not hardware validation."""
import json
import unittest
from types import SimpleNamespace
from mech import mech_belt_selftest as belt_tests
from mech.custom.belt_motor import belt_motor_simulation
from mech.mech_belt_seed import SEED_BELT_SOLUTIONS
from motors.stepper_selftest import fixture
from motors.custom.stepper_dynamics import TOPOLOGY
from polariNoCode import graph_builder as gb


class BeltMotorTests(unittest.TestCase):
    def setUp(self):
        f=belt_tests.EndlessBeltTests();f.setUp()
        self.manager=f.manager
        p,d=fixture()
        definition=dict(f.endless,driven=f.params['driven'])
        self.manager.objectTables.update({
            'MechBeltDriveDefinition':{'d':SimpleNamespace(name='drive',revision='test-only',
                motor_design_ref='motor',load_case_ref='load',**definition)},
            'MotorDesignDefinition':{'m':SimpleNamespace(name='motor',topology=TOPOLOGY,
                params_json=json.dumps(p),drive_json=json.dumps(d),provenance_id='synthetic-test-only')},
            'MechLoadCase':{'l':SimpleNamespace(name='load',loads_json='[]',rotary_dynamics_json=json.dumps({
                'inertia_kg_m2':.0002,'inertia_basis':'synthetic-test-only','loss_basis':'explicit ideal lossless',
                'static_friction_nm':0.,'kinetic_friction_nm':0.,'viscous_nm_s_per_rad':0.}))}})
        self.args=dict(definition='drive',coupling_model='ideal-rigid-lossless',duration_s=.003,dt_s=.00005,
            events_json=json.dumps([dict(time_s=0.,step=False,direction=1,enable=True)]),
            initial_state_json=json.dumps(dict(phase_a_current_a=0.,phase_b_current_a=1.,theta_rad=0.,omega_rad_s=0.)),
            output_load_torque_nm=0.)

    def solve(self,**kw):
        return belt_motor_simulation(self.manager,**dict(self.args,**kw))

    def test_inertia_reflection_and_acceleration(self):
        r=self.solve();self.assertTrue(r['ok'],r)
        self.assertAlmostEqual(r['geometry']['ratio'],1.25)
        expected_acceleration=.1/(.0001+.0002/1.25**2)/1.25
        self.assertAlmostEqual(r['output_samples'][0]['acceleration_rad_s2'],expected_acceleration)
        self.assertAlmostEqual(r['output_samples'][0]['shaft_torque_nm'],.0002*expected_acceleration)
        for motor,out in zip(r['motor']['samples'],r['output_samples']):
            self.assertAlmostEqual(out['theta_rad']*1.25,motor['theta_rad'])
        final=r['output_samples'][-1]
        # Output shaft work goes into its independent kinetic energy.
        work=sum((a['transmitted_power_w']+b['transmitted_power_w'])/2*(b['time_s']-a['time_s'])
                 for a,b in zip(r['output_samples'],r['output_samples'][1:]))
        self.assertAlmostEqual(work,.5*.0002*final['omega_rad_s']**2,delta=1e-7)
        self.assertEqual(r['eligibility'],'provisional')
        self.assertFalse(r['physical_completion_verified'])

    def test_refusals_and_snapshot(self):
        for kw in (dict(coupling_model=''),dict(output_load_torque_nm=None),dict(output_load_torque_nm=True)):
            self.assertFalse(self.solve(**kw)['ok'])
        before=self.solve()
        row=self.manager.objectTables['MechLoadCase']['l']
        data=json.loads(row.rotary_dynamics_json)
        data['viscous_nm_s_per_rad']=.002
        row.rotary_dynamics_json=json.dumps(data)
        after=self.solve()
        self.assertTrue(after['ok'],after)
        self.assertNotEqual(before['input_revision'],after['input_revision'])
        self.assertGreater(after['motor']['energy']['load_work_j'],0.)
        data['kinetic_friction_nm']=.1
        row.rotary_dynamics_json=json.dumps(data)
        self.assertFalse(self.solve()['ok'])


    def test_saved_coupled_run(self):
        import contextlib
        import io
        from unittest.mock import patch
        from objectTreeManagerDecorators import managerObject
        with contextlib.redirect_stdout(io.StringIO()), patch('polariApiServer.persist_debounce.schedule_persist') as persist:
            manager=managerObject(hasServer=False,hasDB=False)
            manager.objectTables.update(self.manager.objectTables)
            args=dict(self.args,run='test-coupled')
            result=belt_motor_simulation(manager,**args)
            self.assertTrue(result['ok'],result)
            persist.assert_called_once()
            saved=next(iter(manager.objectTables['MechMotionRun'].values()))
            payload=manager.getJSONdictForClass(passedInstances=[saved])[0]['data'][0]
            self.assertFalse(payload['ok'])
            self.assertEqual(payload['confirmation_json'],'{}')
            self.assertEqual(payload['drive_source'],'force-drive')
            self.assertEqual(json.loads(payload['report_json'])['input_revision'],payload['inputs_sha256'])
            self.assertTrue(belt_motor_simulation(manager,**args)['ok'])
            self.assertFalse(belt_motor_simulation(manager,**dict(args,output_load_torque_nm=.01))['ok'])
            saved.report_json='{}'
            self.assertFalse(belt_motor_simulation(manager,**args)['ok'])


    def test_pwm_coupling_uses_same_load_model(self):
        from motors.stepper_driver_selftest import pwm_drive
        row=self.manager.objectTables['MotorDesignDefinition']['m']
        row.drive_json=json.dumps(pwm_drive(json.loads(row.drive_json)))
        report=self.solve()
        self.assertTrue(report['ok'],report)
        self.assertEqual(report['motor']['driver_fidelity'],'pwm-current-regulated')
        self.assertAlmostEqual(report['reflected_load']['inertia_kg_m2'],.0002/1.25**2)
        self.assertLess(abs(report['motor']['energy']['balance_residual_j']),1e-8)

    def test_generic_solution(self):
        solution=next(s for s in SEED_BELT_SOLUTIONS if s['name']=='mech-run-belt-motor-simulation')
        r=gb.execute(json.loads(solution['definition']),manager=self.manager,params=self.args).final_return_value
        self.assertTrue(r['ok'],r)
        self.assertGreater(len(r['output_samples']),1)


if __name__=='__main__':
    unittest.main()
