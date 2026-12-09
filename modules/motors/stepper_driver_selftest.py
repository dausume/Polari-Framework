"""Synthetic PWM schedule, interface timing, energy and averaged-limit checks."""
import math
import unittest
from motors import stepper_selftest as base
from motors.custom.stepper_dynamics import simulate
from motors.custom.stepper_driver import PwmBridge, validate_timing, TIMING_FIELDS


def pwm_drive(drive, mode='signed-zero', period=.00002):
    return dict(drive, kind='pwm-current-regulated', pwm_mode=mode, pwm_period_s=period,
                signal_timing={k:0. for k in TIMING_FIELDS}, timing_basis='synthetic ideal interface')


class DriverTests(unittest.TestCase):
    def setUp(self):
        f=base.StepperTests();f.setUp()
        self.p,self.d,self.events,self.initial,self.load=f.p,f.d,f.events,f.initial,f.load

    def solve(self, drive=None, duration=.003, dt=.00001):
        return simulate(self.p,drive or self.d,self.events,duration,dt,self.initial,self.load)

    def test_exact_schedule_and_rl_segments(self):
        drive=pwm_drive(self.d,period=.0001)
        # Initial average request = 2 A*ohm + L/tau = 12 V; use .5 A => 6 V.
        drive['current_limit_a']=.5
        r=self.solve(drive,duration=.0001,dt=.00007)
        edge=next(s for s in r['samples'] if s['time_s']==.00005)
        self.assertEqual(r['samples'][0]['phase_voltage_v'],[12.,0.])
        self.assertEqual(edge['phase_voltage_v'],[0.,0.])
        self.assertAlmostEqual(edge['phase_current_a'][0],6*(1-math.exp(-.01)),places=10)
        self.assertAlmostEqual(r['samples'][-1]['phase_current_a'][0],
                               6*(1-math.exp(-.01))*math.exp(-.01),places=10)
        self.assertLess(abs(r['energy']['balance_residual_j']),1e-10)

    def test_two_voltage_modes_and_disable(self):
        for mode in ('signed-zero','bipolar'):
            drive=pwm_drive(self.d,mode)
            self.events=[dict(time_s=0.,step=False,direction=1,enable=True),
                         dict(time_s=.000031,enable=False),dict(time_s=.000035,enable=True)]
            r=self.solve(drive,duration=.0001)
            for sample in r['samples']:
                self.assertTrue(set(sample['phase_voltage_v']) <= {-12.,0.,12.})
                if .000031 <= sample['time_s'] < .00004:
                    self.assertEqual(sample['phase_voltage_v'],[0.,0.])
            if mode=='bipolar':
                self.assertTrue(any(-12. in s['phase_voltage_v'] for s in r['samples']))
        # Pure schedule's mean is exactly the latched control request.
        bridge=PwmBridge(pwm_drive(self.d,'bipolar',.001))
        bridge.latch(0.,[3.,-6.],False,True)
        self.assertEqual(bridge.edges,[.000625,.00025])

    def test_timing_refusals_and_no_inferred_limits(self):
        d=pwm_drive(self.d)
        d['signal_timing']={k:.00001 for k in TIMING_FIELDS}
        good=[dict(time_s=0.,step=False,direction=1,enable=True),
              dict(time_s=.00002,step=True),dict(time_s=.00004,step=False),
              dict(time_s=.00006,direction=-1),dict(time_s=.00008,step=True),
              dict(time_s=.00010,step=False)]
        validate_timing(good,.0002,d)
        bad_cases=[
            [good[0],dict(time_s=.000005,step=True)],
            [good[0],good[1],dict(time_s=.000025,step=False)],
            [good[0],good[1],dict(time_s=.000025,direction=-1)],
            [good[0],dict(time_s=.00002,direction=-1),dict(time_s=.000025,step=True)],
            [dict(time_s=0.,step=False,direction=1,enable=False),
             dict(time_s=.00002,enable=True),dict(time_s=.000025,step=True)],
        ]
        for events in bad_cases:
            with self.assertRaises(ValueError): validate_timing(events,.0002,d)
        self.events=good
        for key in ('pwm_mode','pwm_period_s','signal_timing','timing_basis'):
            broken=dict(d);broken.pop(key)
            with self.assertRaises((ValueError,KeyError)): self.solve(broken)

    def test_averaged_limit_and_convergence(self):
        self.events += [dict(time_s=.00117,step=True),dict(time_s=.00122,step=False)]
        averaged=self.solve(duration=.01,dt=.000005)
        coarse=self.solve(pwm_drive(self.d,period=.0001),duration=.01,dt=.000005)
        fine=self.solve(pwm_drive(self.d,period=.000002),duration=.01,dt=.0000005)
        ref=averaged['samples'][-1]['theta_rad']
        error_coarse=abs(coarse['samples'][-1]['theta_rad']-ref)
        error_fine=abs(fine['samples'][-1]['theta_rad']-ref)
        self.assertLess(error_fine,error_coarse)
        self.assertLess(error_fine,1e-5) # declared synthetic case tolerance
        self.assertLess(abs(fine['energy']['balance_residual_j']),1e-8)
        finer_dt=self.solve(pwm_drive(self.d,period=.000002),duration=.01,dt=.00000025)
        self.assertAlmostEqual(fine['samples'][-1]['theta_rad'],finer_dt['samples'][-1]['theta_rad'],delta=1e-8)


    def test_generic_comparison_and_weighted_window(self):
        import json
        from types import SimpleNamespace
        from motors.custom.stepper_dynamics import _mean_phase_current, compare_stepper_drivers, TOPOLOGY
        from motors.stepper_seed import SEED_STEPPER_ANALYSES, SEED_STEPPER_SOLUTIONS
        from polariNoCode import graph_builder as gb
        sample={'samples':[dict(time_s=t,phase_current_a=[t,2*t]) for t in (0.,.1,1.)]}
        self.assertEqual(_mean_phase_current(sample,.5,1.),[.75,1.5])
        row=SimpleNamespace(name='test-motor',topology=TOPOLOGY,params_json=json.dumps(self.p),
            drive_json=json.dumps(pwm_drive(self.d)),provenance_id='synthetic-only')
        manager=SimpleNamespace(objectTables={'MotorDesignDefinition':{'motor':row},
            'AnalysisDefinition':{s['name']:SimpleNamespace(**s) for s in SEED_STEPPER_ANALYSES}})
        args=dict(design=row.name,events_json=json.dumps(self.events),duration_s=.001,dt_s=.000002,
            initial_state_json=json.dumps(self.initial),load_json=json.dumps(self.load),comparison_window_s=.0004,
            tolerances_json=json.dumps(dict(angle_rad=.001,speed_rad_s=.01,mean_phase_current_a=.01,energy_residual_j=1e-8)))
        original=row.drive_json
        solution=next(s for s in SEED_STEPPER_SOLUTIONS if s['name']=='motors-run-compare-stepper-drivers')
        report=gb.execute(json.loads(solution['definition']),manager=manager,params=args).final_return_value
        self.assertTrue(report['ok'],report)
        self.assertTrue(report['agreement_within_tolerances'],report)
        self.assertFalse(report['hardware_validated'])
        self.assertEqual(row.drive_json,original)
        args['tolerances_json']=json.dumps(dict(angle_rad=0.,speed_rad_s=0.,mean_phase_current_a=0.,energy_residual_j=0.))
        report=compare_stepper_drivers(manager,**args)
        self.assertTrue(report['ok'],report)
        self.assertFalse(report['agreement_within_tolerances'])
        args['tolerances_json']='{}'
        self.assertFalse(compare_stepper_drivers(manager,**args)['ok'])

    def test_pwm_saved_kind_and_serialization(self):
        import contextlib
        import io
        import json
        from unittest.mock import patch
        from objectTreeManagerDecorators import managerObject
        from motors.motor_basis import MotorDesignDefinition
        from motors.custom.stepper_dynamics import stepper_simulation, TOPOLOGY
        with contextlib.redirect_stdout(io.StringIO()), patch('polariApiServer.persist_debounce.schedule_persist') as persist:
            manager=managerObject(hasServer=False,hasDB=False)
            manager.getObjectTyping(classObj=MotorDesignDefinition)
            motor=MotorDesignDefinition(manager=manager,name='pwm-fixture',topology=TOPOLOGY,
                params_json=json.dumps(self.p),drive_json=json.dumps(pwm_drive(self.d)),provenance_id='synthetic-only')
            args=dict(design=motor.name,events_json=json.dumps(self.events),duration_s=.0001,dt_s=.00001,
                initial_state_json=json.dumps(self.initial),load_json=json.dumps(self.load),run='pwm-run')
            report=stepper_simulation(manager,**args)
            self.assertTrue(report['ok'],report)
            persist.assert_called_once()
            row=next(iter(manager.objectTables['MotorVerificationRun'].values()))
            payload=manager.getJSONdictForClass(passedInstances=[row])[0]['data'][0]
            self.assertEqual(payload['kind'],'sim-electrical-pwm')
            self.assertEqual(json.loads(payload['result_json'])['driver_fidelity'],'pwm-current-regulated')
            self.assertTrue(stepper_simulation(manager,**args)['ok'])
            row.kind='measured'
            self.assertFalse(stepper_simulation(manager,**args)['ok'])


    def test_pwm_overload_keeps_actual_rotor_response(self):
        self.load['opposing_torque_nm']=.3
        report=self.solve(pwm_drive(self.d),duration=.03,dt=.000005)
        self.assertTrue(report['electrical_cycle_slip_observed'])
        self.assertLess(report['samples'][-1]['theta_rad'],-2*math.pi/self.p['electrical_cycles_per_rev'])
        self.assertEqual(report['samples'][-1]['commanded_theta_rad'],0.)
        self.assertLess(abs(report['energy']['balance_residual_j']),1e-8)

    def test_budget_refuses_tiny_carrier(self):
        with self.assertRaises(ValueError): self.solve(pwm_drive(self.d,period=1e-12))


if __name__=='__main__':
    unittest.main()
