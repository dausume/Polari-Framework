"""Belt screening: hand arithmetic, refusal boundaries and Polari analysis dispatch."""
import copy
import json
import math
import unittest
from types import SimpleNamespace
from mech.custom.belt_drive import timing_belt, endless_belt
from mech.mech_catalog_seed import SEED_PART_VARIANTS
from mech.mech_belt_seed import SEED_BELT_ANALYSES, SEED_BELT_SOLUTIONS, belt_seed_pairs
from polariNoCode.analysis_calls import call_analysis
from polariNoCode import graph_builder as gb


class BeltTests(unittest.TestCase):
    def setUp(self):
        self.manager = SimpleNamespace(objectTables={
            'MechPartVariant': {r['name']: SimpleNamespace(**copy.deepcopy(r)) for r in SEED_PART_VARIANTS},
            'AnalysisDefinition': {r['name']: SimpleNamespace(**r) for r in SEED_BELT_ANALYSES}})
        self.params = dict(driver='pulley-gt2-16T-b5', driven='pulley-gt2-20T-b5',
                           belt='belt-gt2-6-L1000', center_distance_m=.1)

    def solve(self, **kw):
        return timing_belt(self.manager, **dict(self.params, **kw))

    def test_ratio_power_and_units(self):
        r = self.solve(input_speed_rad_s=-10, input_torque_nm=.2, efficiency=.9,
                       output_backlash_rad=.001, measurement_radius_m=.1)
        self.assertTrue(r['ok'], r)
        for key, value in [('ratio', 1.25), ('output_speed_rad_s', -8),
                           ('output_torque_nm', .225), ('input_power_w', 2),
                           ('output_power_w', 1.8), ('equivalent_arc_travel_m', .0001)]:
            self.assertAlmostEqual(r[key], value)
        self.assertAlmostEqual(r['display']['output_torque_nmm'], 225)
        self.assertEqual(r['display']['output_backlash_mrad'], 1)
        self.assertAlmostEqual(r['display']['equivalent_arc_travel_mm'], .1)

    def test_equal_pulleys_and_unknowns(self):
        r = self.solve(driven=self.params['driver'])
        self.assertTrue(r['ok'], r)
        # Two straight spans of 100 mm plus one 16*2 mm pitch circumference.
        self.assertAlmostEqual(r['required_pitch_length_m'], .232)
        self.assertAlmostEqual(r['required_belt_teeth_continuous'], 116)
        self.assertAlmostEqual(r['wrap_driver_rad'], math.pi)
        for k in ('output_torque_nm', 'efficiency', 'output_backlash_rad'):
            self.assertIsNone(r[k])
        self.assertFalse(r['physical_completion_verified'])

    def test_unequal_wrap_and_swap(self):
        a = self.solve()
        b = self.solve(driver=self.params['driven'], driven=self.params['driver'])
        self.assertAlmostEqual(a['required_pitch_length_m'], b['required_pitch_length_m'])
        self.assertAlmostEqual(a['wrap_driver_rad'] + a['wrap_driven_rad'], 2*math.pi)
        self.assertLess(a['wrap_driver_rad'], math.pi)
        self.assertGreater(a['required_pitch_length_m'], .236)

    def test_refusals(self):
        for kw in [dict(driver='missing'), dict(belt='belt-gt2-9-L1000'),
                   dict(center_distance_m=.001), dict(efficiency=1.1), dict(efficiency=0),
                   dict(output_backlash_rad=-1), dict(input_torque_nm=True),
                   dict(center_distance_m=float('nan')), dict(input_speed_rad_s=float('inf')),
                   dict(measurement_radius_m=0)]:
            with self.subTest(kw=kw): self.assertFalse(self.solve(**kw)['ok'])
        row = self.manager.objectTables['MechPartVariant'][self.params['driver']]
        row.dims_json = '{bad'
        self.assertFalse(self.solve()['ok'])

    def test_polari_registration(self):
        r = call_analysis(self.manager, 'mech-timing-belt', self.params)
        self.assertTrue(r['ok'], r)
        self.assertEqual(r['_analysis']['name'], 'mech-timing-belt')
        pairs = belt_seed_pairs()
        self.assertEqual([p[0] for p in pairs], ['AnalysisDefinition', 'SolutionDefinition',
                                               'MechBeltDriveDefinition', 'MechBeltSearchSpec', 'MechBeltSearchRun'])
        for _, cls, _ in pairs:
            self.assertTrue(any(base.__name__ == 'treeObject' for base in cls.__mro__))
        self.assertEqual(SEED_BELT_SOLUTIONS[0]['name'], 'mech-run-timing-belt')
        graph = json.loads(SEED_BELT_SOLUTIONS[0]['definition'])
        self.assertIn('mech-timing-belt', json.dumps(graph))
        trace = gb.execute(graph, manager=self.manager, params=self.params)
        result = trace.final_return_value
        self.assertTrue(result['ok'], result)
        self.assertAlmostEqual(result['ratio'], 1.25)
        self.assertIsNone(result['efficiency'])


class EndlessBeltTests(BeltTests):
    def setUp(self):
        super().setUp()
        # Synthetic test fixture ONLY, never seeded as a purchasable product.
        fixture = copy.deepcopy(self.manager.objectTables['MechPartVariant'][self.params['belt']])
        fixture.name = 'test-endless-116'
        fixture.axis_values_json = json.dumps({'tooth_profile': 'GT2', 'construction': 'endless'})
        fixture.dims_json = json.dumps({'pitch': 2, 'width': 6, 'teeth': 116})
        fixture.source_ref = 'test-fixture:equal-pulley-hand-calculation'
        fixture.provenance_id = 'synthetic-test-only'
        self.manager.objectTables['MechPartVariant'][fixture.name] = fixture
        self.endless = dict(driver=self.params['driver'], driven=self.params['driver'],
            belt=fixture.name, center_min_m=.09, center_max_m=.11, installation_relief_m=.005,
            driver_shaft_diameter_m=.005, driven_shaft_diameter_m=.005)

    def size(self, **kw):
        return endless_belt(self.manager, **dict(self.endless, **kw))

    def test_inverse_centers(self):
        r = self.size()
        self.assertTrue(r['ok'], r)
        self.assertAlmostEqual(r['center_distance_m'], .1, places=12)
        self.assertAlmostEqual(r['belt_pitch_length_m'], .232, places=12)
        self.assertAlmostEqual(r['length_residual_m'], 0, places=12)
        self.assertEqual(r['belt_teeth'], 116)
        self.assertEqual(r['eligibility'], 'provisional')
        self.assertFalse(r['physical_completion_verified'])
        # Unequal pulleys: inverse result reproduces the selected integer length.
        r = self.size(driven=self.params['driven'])
        self.assertTrue(r['ok'], r)
        self.assertLess(r['center_distance_m'], .1)
        self.assertAlmostEqual(r['required_pitch_length_m'], .232, places=12)
        swapped = self.size(driver=self.params['driven'])
        self.assertAlmostEqual(r['center_distance_m'], swapped['center_distance_m'], places=12)
        fixed = self.size(center_min_m=.1, center_max_m=.1, installation_relief_m=0)
        self.assertTrue(fixed['ok'], fixed)

    def test_endless_refusals(self):
        for kw in (dict(belt=self.params['belt']), dict(center_max_m=.095),
                   dict(center_min_m=.105), dict(installation_relief_m=.02),
                   dict(driver_shaft_diameter_m=.008), dict(driven_shaft_diameter_m=None),
                   dict(center_min_m=.001), dict(center_min_m=float('nan')),
                   dict(installation_relief_m=True), dict(installation_relief_m=None)):
            with self.subTest(kw=kw):
                self.assertFalse(self.size(**kw)['ok'])
        row = self.manager.objectTables['MechPartVariant'][self.endless['belt']]
        for teeth in (116.5, True, 0, float('inf')):
            row.dims_json = json.dumps({'pitch': 2, 'width': 6, 'teeth': teeth})
            self.assertFalse(self.size()['ok'])
        row.dims_json = json.dumps({'pitch': 2, 'width': 6, 'teeth': 116})
        row.source_ref = ''
        self.assertFalse(self.size()['ok'])

    def test_snapshot_and_dispatch(self):
        r = self.size()
        self.assertEqual(r['input_revision'], self.size()['input_revision'])
        row = self.manager.objectTables['MechPartVariant'][self.endless['belt']]
        row.provenance_id = 'revised-test-evidence'
        self.assertNotEqual(r['input_revision'], self.size()['input_revision'])
        self.assertEqual(r['inputs_snapshot']['parts'][2]['provenance_id'], 'synthetic-test-only')
        for analysis, params in [('mech-endless-belt', self.endless),
                                 ('mech-belt-definition-geometry', {'definition': 'fixture'})]:
            self.manager.objectTables['MechBeltDriveDefinition'] = {
                'fixture': SimpleNamespace(name='fixture', revision='test-v1', **self.endless)}
            result = call_analysis(self.manager, analysis, params)
            self.assertTrue(result['ok'], result)
            solution = next(s for s in SEED_BELT_SOLUTIONS if s['name'] == analysis.replace('mech-', 'mech-run-', 1))
            result = gb.execute(json.loads(solution['definition']), manager=self.manager,
                                params=params).final_return_value
            self.assertTrue(result['ok'], result)
            self.assertAlmostEqual(result['center_distance_m'], .1)


class BeltTreeTests(unittest.TestCase):
    def test_real_tree_registration_and_api_serialization(self):
        # No server, DB or persistent writes. This tests the ordinary tree/API
        # representation; a database restart remains an integrated check.
        import contextlib
        import inspect
        import io
        from objectTreeManagerDecorators import managerObject
        from mech.mech_belt_basis import MechBeltDriveDefinition, MechBeltSearchSpec
        with contextlib.redirect_stdout(io.StringIO()):
            manager = managerObject(hasServer=False, hasDB=False)
            for cls, fields in (
                (MechBeltDriveDefinition, dict(name='test-drive', revision='test-v1', center_min_m=.09,
                                              evidence_json='{"basis":"test-only"}')),
                (MechBeltSearchSpec, dict(name='test-search', score_revision='policy-test-v1',
                                         duty_cases_json='[{"load_case_ref":"test-load"}]')),
            ):
                manager.getObjectTyping(classObj=cls)
                row = cls(manager=manager, **fields)
                self.assertIs(manager.objectTables[cls.__name__][row.id], row)
                payload = json.loads(json.dumps(manager.getJSONdictForClass(passedInstances=[row])))
                values = payload[0]['data'][0]
                for key, value in fields.items():
                    self.assertEqual(values[key], value)
                restored = cls(**{k: v for k, v in values.items()
                                  if k in inspect.signature(cls.__init__).parameters})
                for key, value in fields.items():
                    self.assertEqual(getattr(restored, key), value)


if __name__ == '__main__':
    unittest.main()
