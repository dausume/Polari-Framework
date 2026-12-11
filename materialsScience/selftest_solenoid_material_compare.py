"""Regression checks on the saved thermal comparison, including energy accounting."""
import json
import math
import unittest
from pathlib import Path
from materialsScience.solenoid_material_compare import saved_comparison

class ComparisonTest(unittest.TestCase):
    def test_thermal_energy_and_ordering(self):
        p=Path(__file__).parent/'data'/'solenoid_thermal_alternatives.json'
        rows=json.loads(p.read_text())
        self.assertEqual(len(rows),6)
        self.assertEqual([r['id'] for r in rows],['current-air','case-potting','all-gap-potting','geopolymer-shells-low-k','geopolymer-shells-high-k','dense-alumina-shells'])
        self.assertTrue(all(a['hotspot_at_original_duty_C']>b['hotspot_at_original_duty_C'] for a,b in zip(rows,rows[1:])))
        self.assertTrue(all(a['duty_at_target']<b['duty_at_target'] for a,b in zip(rows,rows[1:])))
        for r in rows:
            self.assertAlmostEqual(r['average_power_at_target_W'],r['duty_at_target']*12*r['hot_current_at_target_A'],places=8)
            self.assertGreater(r['duty_at_target'],0);self.assertLess(r['duty_at_target'],1)
            self.assertTrue(r['qualification'].startswith('unknown'))
        self.assertEqual(rows[-1]['shell_conductivity_W_mK'],30)
    def test_composable_read(self):
        r=saved_comparison();self.assertTrue(r['ok']);self.assertEqual(len(r['thermal_alternatives']),6)
        self.assertTrue(r['limitations'])

    def test_cooler_candidate_provenance_and_force(self):
        result=saved_comparison();row=result['cooler_candidate'][0]
        self.assertEqual(row['source_sha256'],result['source_sha256'])
        self.assertTrue(row['solver_ok'])
        self.assertEqual([p['x_m'] for p in row['force_samples']],[0,.003,.006])
        self.assertTrue(all(math.isfinite(p['force_N']) for p in row['force_samples']))
        self.assertEqual(row['static_force_min_N'],min(p['force_N'] for p in row['force_samples']))
        self.assertAlmostEqual(row['pulse_ms'],1000*result['operating_point']['period_s']*row['duty_at_target'])
        self.assertTrue(any('not force achieved' in x for x in row['limitations']))

if __name__=='__main__':unittest.main()
