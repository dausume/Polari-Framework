"""@module mech.mech_rotary_selftest
Row-to-engine rotary regression checks, using independently calculated results.
Run: PYTHONPATH=.:modules python3 -m mech.mech_rotary_selftest
No live manager, desktop, external worker, or hardware is accessed.
"""
import copy
import json
import math
from types import SimpleNamespace
import unittest

from mech.custom.motion_runs import compare_to_freecad, run_polari, run_inputs_sha
from mech.mech_analysis_seed import SEED_MECH_ANALYSES
from polariNoCode.analysis_calls import call_analysis


class RotaryRows(unittest.TestCase):
    def setUp(self):
        self.dynamics = {'inertia_kg_m2': 1e-5,
                         'inertia_basis': 'knob: analytical regression body',
                         'static_friction_nm': 0.0, 'kinetic_friction_nm': 0.0,
                         'viscous_nm_s_per_rad': 0.0,
                         'loss_basis': 'knob: ideal lossless analytical comparison'}
        self.case = SimpleNamespace(name='rotor-case', assembly_ref='rotor', joint_ref='axle',
                                    drive='force', formula='', torque_nm=1e-4,
                                    duration_s=1.0, step_s=0.1, checks_json='[]', contact_ref='')
        self.load = SimpleNamespace(name='rotor-load', assembly_ref='rotor', loads_json='[]',
                                    rotary_dynamics_json=json.dumps(self.dynamics), resultant_json='{}')
        self.joint = SimpleNamespace(name='axle', assembly_ref='rotor', kind='revolute',
                                     dof_json='["rz"]', limits_json='{}')
        self.manager = SimpleNamespace(idList=[], objectTables={
            'AnalysisDefinition': {r['name']: SimpleNamespace(**r) for r in SEED_MECH_ANALYSES},
            'MechJoint': {'axle': self.joint}, 'MechMotionCase': {self.case.name: self.case},
            'MechLoadCase': {self.load.name: self.load}, 'MechPartInstance': {},
            'MechContact': {}, 'MechAssembly': {'rotor': SimpleNamespace(name='rotor')},
        })

    def named_run(self):
        return call_analysis(self.manager, 'mech-motion-run',
                             {'motion_case': self.case.name, 'load_case': self.load.name})

    def raw_run(self):
        return run_polari(self.manager, self.case, self.load)

    def test_named_analysis_uses_moment_of_inertia(self):
        out = self.named_run()
        self.assertTrue(out['ok'], out)
        state = max(self.manager.objectTables['MechMotionSimState'].values(), key=lambda x: x.time)
        # alpha = torque/J = 10 rad/s²; theta(1) = alpha/2, omega(1) = alpha.
        self.assertAlmostEqual(state.q, 5.0, places=9)
        self.assertAlmostEqual(state.q_dot, 10.0, places=9)
        self.assertEqual(out['units']['q'], 'rad')
        self.assertEqual(out['report']['summary']['inertia_kg_m2'], 1e-5)
        self.assertNotIn('mass_kg', out['report']['summary'])
        vectors = self.manager.objectTables['MechMotionVector']
        friction = next(v for v in vectors.values() if v.signal == 'friction_torque_nm')
        self.assertEqual(friction.units, 'N·m')
        self.assertFalse(any(v.signal == 'normal_n' for v in vectors.values()))

    def test_degree_limit_is_pi_over_two_radians(self):
        self.joint.limits_json = '{"angle_min":0,"angle_max":90}'
        out = self.raw_run()
        end = out['result']['steps'][-1]
        self.assertAlmostEqual(end['q'], math.pi / 2, places=12)
        self.assertEqual(end['q_dot'], 0.0)
        self.assertTrue(end['at_limit'])

    def test_degree_position_and_velocity_formulas(self):
        for kind, formula, angle, velocity in [('position', '90*time', math.pi/2, math.pi/2),
                                               ('velocity', '180', math.pi, math.pi)]:
            with self.subTest(kind=kind):
                self.case.drive, self.case.formula = kind, formula
                end = self.raw_run()['result']['steps'][-1]
                self.assertAlmostEqual(end['q'], angle, places=8)
                self.assertAlmostEqual(end['q_dot'], velocity, places=8)

    def test_explicit_bearing_torque_losses(self):
        self.dynamics.update(static_friction_nm=2e-5, kinetic_friction_nm=2e-5,
                             loss_basis='knob: constant torque regression')
        self.load.rotary_dynamics_json = json.dumps(self.dynamics)
        end = self.raw_run()['result']['steps'][-1]
        self.assertAlmostEqual(end['q'], 4.0, places=9)  # (1e-4 - 2e-5)/1e-5 / 2
        self.case.torque_nm = 1e-5
        held = self.raw_run()['result']['steps'][-1]
        self.assertEqual(held['q'], 0.0)

    def test_missing_invalid_or_unbased_parameters_refuse_without_rows(self):
        bad = [{}, dict(self.dynamics, inertia_kg_m2=0),
               dict(self.dynamics, inertia_kg_m2=float('nan')),
               dict(self.dynamics, inertia_kg_m2=True),
               dict(self.dynamics, inertia_basis=''),
               dict(self.dynamics, loss_basis=''),
               dict(self.dynamics, viscous_nm_s_per_rad=-1),
               dict(self.dynamics, kinetic_friction_nm=1)]
        missing_loss = dict(self.dynamics)
        del missing_loss['static_friction_nm']
        bad.append(missing_loss)
        for payload in bad:
            with self.subTest(payload=payload):
                self.load.rotary_dynamics_json = json.dumps(payload)
                out = self.named_run()
                self.assertFalse(out['ok'])
                self.assertIn('rotary', out['error'])
                self.assertNotIn('SimulationRun', self.manager.objectTables)

    def test_viscous_step_outside_admission_bound_refuses(self):
        self.dynamics.update(inertia_kg_m2=2.7987562232617947e-8,
                             viscous_nm_s_per_rad=1e-4)
        self.load.rotary_dynamics_json = json.dumps(self.dynamics)
        out = self.named_run()
        self.assertFalse(out['ok'])
        self.assertIn('c*dt/J=3.573', out['error'])
        self.assertIn('reduce MechMotionCase.step_s', out['error'])
        self.assertNotIn('SimulationRun', self.manager.objectTables)

    def test_stable_viscous_response_converges_to_exponential(self):
        # J*w_dot=tau-c*w -> w=(tau/c)*(1-exp(-c*t/J));
        # theta=(tau/c)*(t-(J/c)*(1-exp(-c*t/J))).
        self.dynamics['viscous_nm_s_per_rad'] = 1e-3
        self.load.rotary_dynamics_json = json.dumps(self.dynamics)
        self.case.duration_s = 0.05
        decay = math.exp(-5.0)
        exact_w = 0.1 * (1-decay)
        exact_q = 0.1 * (0.05-0.01*(1-decay))
        errors = []
        for dt in (0.0005, 0.00025):
            self.case.step_s = dt
            out = self.raw_run()
            end = out['result']['steps'][-1]
            errors.append((abs(end['q']-exact_q), abs(end['q_dot']-exact_w)))
            self.assertEqual(out['report']['summary']['engine_dt_s'], dt)
            self.assertLessEqual(out['report']['summary']['damping_step_ratio'], 0.05)
        self.assertLess(errors[1][0], errors[0][0])
        self.assertLess(errors[1][1], errors[0][1])
        self.assertLess(errors[1][0], 2e-5)
        self.assertLess(errors[1][1], 5e-5)

    def test_refuses_unhandled_loads_and_cylindrical_translation(self):
        self.load.loads_json = '[{"kind":"mass","value":1}]'
        self.assertFalse(self.named_run()['ok'])
        self.load.loads_json = '[]'
        self.joint.kind, self.joint.dof_json = 'cylindrical', '["tz","rz"]'
        self.assertFalse(self.named_run()['ok'])

    def test_bad_limits_and_cross_assembly_loads_refuse(self):
        for limits in ('garbage', '[]', '{"angle_min":10}',
                       '{"angle_min":90,"angle_max":-90}', '{"angle_max":NaN}'):
            with self.subTest(limits=limits):
                self.joint.limits_json = limits
                self.assertFalse(self.named_run()['ok'])
        self.joint.limits_json = '{}'
        self.load.assembly_ref = 'another-rotor'
        self.assertFalse(self.named_run()['ok'])

    def test_hash_covers_inertia_losses_and_basis(self):
        sha = run_inputs_sha(self.manager, self.case, self.load)[0]
        for key, value in [('inertia_kg_m2', 2e-5), ('static_friction_nm', 1e-5),
                           ('loss_basis', 'measured: changed evidence')]:
            changed = copy.deepcopy(self.dynamics)
            changed[key] = value
            self.load.rotary_dynamics_json = json.dumps(changed)
            self.assertNotEqual(sha, run_inputs_sha(self.manager, self.case, self.load)[0])

    def test_rotary_cannot_pass_linear_freecad_comparison(self):
        out = self.raw_run()
        with self.assertRaisesRegex(ValueError, 'rotary FreeCAD comparison unsupported'):
            compare_to_freecad(out, '/unused.csv')
        compared = call_analysis(self.manager, 'mech-freecad-compare', {'run': out['run'].name})
        self.assertFalse(compared['ok'])
        self.assertIn('linear mm', compared['error'])

    def test_drawer_acceptance_thresholds_are_not_rotary_checks(self):
        self.case.checks_json = json.dumps([
            {'name': name, 'knob': 10} for name in
            ('opens fully', 'hand effort', 'no bind', 'stays closed', 'deflection')
        ] + [{'name': 'smooth'}])
        out = self.named_run()
        self.assertTrue(out['ok'])  # execution success is distinct from acceptance
        self.assertFalse(out['report']['ok'])
        self.assertTrue(all('unsupported rotary check' in c['note'] for c in out['report']['checks']))

    def test_rotary_smooth_check_uses_angular_jerk(self):
        # tau(t)=J*t gives alpha=t and jerk=1 rad/s³. This must not
        # receive the linear 1/1000 mm-to-m conversion or drawer limit.
        self.case.formula = '0.00001*time'
        for threshold, accepted in ((0.5, False), (2.0, True)):
            self.case.checks_json = json.dumps([{'name': 'smooth', 'knob': threshold}])
            rec = self.named_run()['report']['checks'][0]
            self.assertEqual(rec['units'], 'rad/s3')
            self.assertAlmostEqual(rec['value'], 1.0, places=10)
            self.assertEqual(rec['ok'], accepted)

    def test_nonfinite_and_nonnumeric_smooth_thresholds_cannot_pass(self):
        for threshold in (float('inf'), float('nan'), True, '100', -1, 0):
            with self.subTest(threshold=threshold):
                self.case.checks_json = json.dumps([{'name': 'smooth', 'knob': threshold}])
                out = self.named_run()
                self.assertFalse(out['report']['ok'])
                self.assertIn('positive finite number', out['report']['checks'][0]['note'])


if __name__ == '__main__':
    unittest.main()
