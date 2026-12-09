"""Synthetic electrical limits, load response, convergence and generic persistence."""
import contextlib
import io
import json
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from motors.custom.stepper_dynamics import simulate, stepper_simulation, TOPOLOGY
from motors.motor_basis import MotorDesignDefinition
from motors.stepper_seed import GRAPH, SEED_STEPPER_ANALYSES
from polariNoCode import graph_builder as gb


def fixture():
    return dict(resistance_ohm=2., inductance_h=.01, torque_constant_nm_a=.1,
        rotor_inertia_kg_m2=.0001, viscous_nm_s_rad=.001, detent_torque_nm=0.,
        electrical_cycles_per_rev=10, evidence={'status':'synthetic-test-only'}), dict(
        kind='averaged-current-regulated', disable_mode='short', supply_voltage_v=12.,
        current_limit_a=1., regulation_time_s=.001, microsteps=4, initial_phase_rad=0.,
        evidence={'status':'synthetic-test-only'})


class StepperTests(unittest.TestCase):
    def setUp(self):
        self.p, self.d = fixture()
        self.initial = dict(phase_a_current_a=0., phase_b_current_a=0., theta_rad=0., omega_rad_s=0.)
        self.load = dict(inertia_kg_m2=0., opposing_torque_nm=0., viscous_nm_s_rad=0., basis='explicit synthetic ideal unloaded fixture')
        self.events = [dict(time_s=0., step=False, direction=1, enable=True)]

    def solve(self, duration=.03, dt=.00005):
        return simulate(self.p,self.d,self.events,duration,dt,self.initial,self.load)

    def test_locked_alignment_rl_and_voltage_saturation(self):
        self.d.update(supply_voltage_v=1.,current_limit_a=100.)
        result=self.solve(duration=.001,dt=.000025)
        expected=.5*(1-math.exp(-2*.001/.01))
        self.assertAlmostEqual(result['samples'][-1]['phase_current_a'][0],expected,places=10)
        self.assertEqual(result['samples'][-1]['theta_rad'],0.)
        self.assertTrue(result['voltage_saturation_observed'])
        self.assertLess(abs(result['energy']['balance_residual_j']),1e-10)

    def test_disabled_current_decay(self):
        self.events[0]['enable']=False
        self.initial['phase_a_current_a']=1.
        result=self.solve(duration=.01)
        self.assertAlmostEqual(result['samples'][-1]['phase_current_a'][0],math.exp(-2),places=8)
        self.assertEqual(result['energy']['electrical_work_j'],0.)
        self.assertGreater(result['energy']['copper_loss_j'],0.)
        self.assertEqual(result['samples'][-1]['theta_rad'],0.)

    def test_signals_do_not_prescribe_rotor(self):
        self.events += [dict(time_s=.00317,step=True),dict(time_s=.004,step=False),
                        dict(time_s=.006,step=True,direction=-1),
                        dict(time_s=.007,step=False),dict(time_s=.008,step=True,enable=False)]
        result=self.solve()
        self.assertEqual(result['steps_commanded'],2)
        self.assertEqual(result['commanded_microstep_offset'],0)
        at_step=next(s for s in result['samples'] if s['time_s']==.00317)
        self.assertEqual(at_step['theta_rad'],0.)
        self.assertAlmostEqual(at_step['commanded_theta_rad'],math.pi/80)
        self.assertGreater(result['max_tracking_error_rad'],0)
        self.assertFalse(result['hardware_validated'])

    def test_overload_energy_and_time_convergence(self):
        self.load['opposing_torque_nm']=.3
        a=self.solve(dt=.00005)
        b=self.solve(dt=.000025)
        c=self.solve(dt=.0000125)
        self.assertTrue(c['electrical_cycle_slip_observed'])
        self.assertLess(c['samples'][-1]['theta_rad'],0.)
        self.assertLess(abs(c['energy']['balance_residual_j']),1e-8)
        error_a=abs(a['samples'][-1]['theta_rad']-c['samples'][-1]['theta_rad'])
        error_b=abs(b['samples'][-1]['theta_rad']-c['samples'][-1]['theta_rad'])
        self.assertLess(error_b,error_a/4)
        self.assertGreater(c['max_phase_current_a'],0)

    def test_electromechanical_power_and_detent(self):
        from motors.custom.stepper_dynamics import _powers
        self.p['detent_torque_nm']=.02
        state=[.3,-.2,.07,4.,0.,0.,0.,0.]
        deriv, electrical=_powers(state,self.p,self.d,0.,True,0.,self.p['rotor_inertia_kg_m2'])
        self.assertAlmostEqual(sum(e*i for e,i in zip(electrical['back_emf_v'],state[:2])),
                               electrical['electromagnetic_torque_nm']*state[3])
        self.initial.update(theta_rad=.07,omega_rad_s=4.)
        result=self.solve()
        self.assertLess(abs(result['energy']['balance_residual_j']),1e-8)

    def test_invalid_inputs_and_topology(self):
        for key,bad in [('resistance_ohm',0),('inductance_h',float('nan')),
                        ('rotor_inertia_kg_m2',-1),('electrical_cycles_per_rev',True),('evidence',{})]:
            original=self.p[key]
            with self.subTest(key=key):
                self.p[key]=bad
                with self.assertRaises(ValueError): self.solve()
                self.p[key]=original
        with self.assertRaises(ValueError): self.solve(dt=.01)
        self.events.append(dict(time_s=0.,step=True))
        with self.assertRaises(ValueError): self.solve()
        with self.assertRaises(ValueError): MotorDesignDefinition(topology='misspelled-stepper')
        self.assertEqual(MotorDesignDefinition().topology,'lavet-clock-stepper')

    def test_analysis_dispatch_and_real_tree_save(self):
        from objectTreeManagerDecorators import managerObject
        with contextlib.redirect_stdout(io.StringIO()), patch('polariApiServer.persist_debounce.schedule_persist') as persist:
            manager=managerObject(hasServer=False,hasDB=False)
            manager.getObjectTyping(classObj=MotorDesignDefinition)
            row=MotorDesignDefinition(manager=manager,name='synthetic-motor',topology=TOPOLOGY,
                params_json=json.dumps(self.p),drive_json=json.dumps(self.d),provenance_id='test-only')
            manager.objectTables['AnalysisDefinition']={s['name']:SimpleNamespace(**s) for s in SEED_STEPPER_ANALYSES}
            args=dict(design=row.name,events_json=json.dumps(self.events),duration_s=.001,dt_s=.00005,
                initial_state_json=json.dumps(self.initial),load_json=json.dumps(self.load),run='test-run')
            report=gb.execute(GRAPH,manager=manager,params=args).final_return_value
            self.assertTrue(report['ok'],report)
            persist.assert_called_once()
            saved=next(iter(manager.objectTables['MotorVerificationRun'].values()))
            payload=manager.getJSONdictForClass(passedInstances=[saved])[0]['data'][0]
            self.assertEqual(payload['kind'],'sim-electrical-averaged')
            self.assertIsNone(payload['steps_taken'])
            self.assertEqual(json.loads(payload['result_json'])['input_revision'],payload['input_revision'])
            self.assertTrue(stepper_simulation(manager,**args)['ok'])
            row.params_json=json.dumps(dict(self.p,resistance_ohm=3.))
            self.assertFalse(stepper_simulation(manager,**args)['ok'])
            row.topology='lavet-clock-stepper'
            self.assertFalse(stepper_simulation(manager,**args)['ok'])


if __name__=='__main__':
    unittest.main()
