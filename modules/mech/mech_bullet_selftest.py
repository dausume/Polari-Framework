"""Optional independent physics checks; requires pinned task-local PyBullet.
PYTHONPATH=.:modules:/path/to/physics-deps python3 -m mech.mech_bullet_selftest
"""
import json
from pathlib import Path
import tempfile
import unittest

from mech.custom.physics.rotary_bullet_probe import compare, validate


class IndependentRotor(unittest.TestCase):
    def spec(self, torque):
        return {'rotary_dynamics_json': {'inertia_kg_m2': 1e-5,
            'inertia_basis': 'knob: independent analytical rotor regression',
            'static_friction_nm': 0, 'kinetic_friction_nm': 0,
            'viscous_nm_s_per_rad': 0, 'loss_basis': 'knob: ideal lossless'},
            'torque_nm': torque, 'duration_s': 0.2, 'time_steps_s': [0.002, 0.001]}

    def test_negative_torque_agrees_with_signed_analytic_motion(self):
        with tempfile.TemporaryDirectory() as directory:
            result = compare(self.spec(-1e-4), directory)
            self.assertTrue(result['ok'])
            self.assertAlmostEqual(result['analytic']['theta_final_rad'], -0.2)
            self.assertTrue(result['dt_convergence_ok'])
            saved = json.loads((Path(directory)/'REPORT.json').read_text())
            self.assertEqual(saved['inputs_sha256'], result['inputs_sha256'])
            self.assertTrue(all(r['settings']['default_motor_disabled'] for r in result['runs']))

    def test_zero_torque_stays_at_rest(self):
        with tempfile.TemporaryDirectory() as directory:
            result = compare(self.spec(0), directory)
            self.assertTrue(result['ok'])
            self.assertTrue(all(r['bullet_max_angle_error_rad'] == 0 for r in result['runs']))

    def test_nonideal_losses_and_nondividing_time_grid_refuse(self):
        spec = self.spec(1e-4)
        spec['rotary_dynamics_json']['static_friction_nm'] = 1e-5
        with self.assertRaisesRegex(ValueError, 'zero losses only'):
            validate(spec)
        spec = self.spec(1e-4)
        spec['time_steps_s'] = [0.003, 0.001]
        with self.assertRaisesRegex(ValueError, 'integer number of steps'):
            validate(spec)


if __name__ == '__main__':
    unittest.main()
