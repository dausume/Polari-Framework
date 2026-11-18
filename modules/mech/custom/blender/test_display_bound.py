import copy
import json
import tempfile
import unittest
from pathlib import Path
from contracts import sha
from display_bound import (validate_display_bound, validate_display_files,
                           expanded_display_bounds, clearance_accepted)


class DisplayEvidence(unittest.TestCase):
    def setUp(self):
        self.report = dict(blend_sha256='a'*64, contract_sha256='b'*64,
                           frames_checked=144, display_precision_budget_mm=.00005,
                           max_envelope_escape_mm=.000003)
        self.contract = {'qualification': {'swept_bounds_source_local_mm': [-6., -3., -100., -4., 3., 109.]}}
        self.manifest = {'files': {'Slot_nut_study.FCStd': {'sha256': 'd'*64}}}
        self.bound = dict(schema='polari.blender-slot-display-bound/1', passed=True,
                          reopen_report_sha256='c'*64, contract_sha256='b'*64,
                          source_cached_document_sha256='d'*64,
                          display_precision_allowance_mm=.00005,
                          expanded_bounds_source_local_mm=expanded_display_bounds(self.report, self.contract),
                          common_volume_mm3=0., minimum_distance_mm=.0999)
        self.hashes = dict(blend_sha256='a'*64, contract_sha256='b'*64,
                           reopen_report_sha256='c'*64, source_cached_document_sha256='d'*64)

    def validate(self):
        return validate_display_bound(self.report, self.bound, self.contract,
                                      self.manifest, **self.hashes)

    def test_valid_and_threshold_edges(self):
        self.assertTrue(self.validate())
        self.assertTrue(clearance_accepted(0., .090000001))
        for overlap, distance in [(1e-6, .1), (-1e-12, .1), (0., .09), (0., 0.)]:
            self.assertFalse(clearance_accepted(overlap, distance))

    def test_bad_bound_fields_even_when_passed_true(self):
        cases = {'common_volume_mm3': [-1e-12, 1e-6, .1, float('nan'), float('inf'), True, '0'],
                 'minimum_distance_mm': [-1, 0, .09, float('nan'), float('inf'), True, '.1'],
                 'display_precision_allowance_mm': [0, .00006, float('nan'), float('inf')],
                 'passed': [False, 1], 'schema': ['unknown'],
                 'reopen_report_sha256': ['e'*64], 'contract_sha256': ['e'*64],
                 'source_cached_document_sha256': ['e'*64]}
        original = copy.deepcopy(self.bound)
        for key, values in cases.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.bound = copy.deepcopy(original);self.bound[key] = value
                    with self.assertRaises(ValueError):self.validate()

    def test_bad_report_fields(self):
        original = copy.deepcopy(self.report)
        for key, values in {'display_precision_budget_mm': [-1, .001, float('nan'), float('inf'), True],
                            'max_envelope_escape_mm': [-1e-10, .000051, float('nan'), float('inf')],
                            'frames_checked': [143, 144., True],
                            'blend_sha256': ['e'*64], 'contract_sha256': ['e'*64]}.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.report = copy.deepcopy(original);self.report[key] = value
                    with self.assertRaises(ValueError):self.validate()

    def test_every_expanded_coordinate_exact_and_finite(self):
        original = self.bound['expanded_bounds_source_local_mm'][:]
        for i in range(6):
            for value in [original[i]+1e-12, float('nan'), float('inf')]:
                with self.subTest(coordinate=i, value=value):
                    self.bound['expanded_bounds_source_local_mm'] = original[:]
                    self.bound['expanded_bounds_source_local_mm'][i] = value
                    with self.assertRaises(ValueError):self.validate()
        self.bound['expanded_bounds_source_local_mm'] = original[:5]
        with self.assertRaises(ValueError):self.validate()

    def test_manifest_and_actual_hash_binding(self):
        self.manifest['files']['Slot_nut_study.FCStd']['sha256'] = 'e'*64
        with self.assertRaises(ValueError):self.validate()
        self.manifest['files']['Slot_nut_study.FCStd']['sha256'] = 'd'*64
        for key in self.hashes:
            original = self.hashes[key];self.hashes[key] = 'e'*64
            with self.subTest(key=key), self.assertRaises(ValueError):self.validate()
            self.hashes[key] = original

    def test_missing_fields_and_invalid_canonical_bounds(self):
        for data in [self.report, self.bound]:
            for key in list(data):
                value = data.pop(key)
                with self.subTest(missing=key), self.assertRaises(ValueError):self.validate()
                data[key] = value
        for bounds in [[0]*6, [0]*5, [float('nan'), -3, -100, -4, 3, 109]]:
            self.contract['qualification']['swept_bounds_source_local_mm'] = bounds
            with self.assertRaises(ValueError):self.validate()

    def test_read_only_file_gate_detects_actual_source_change(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp);out = root/'out';out.mkdir()
            (root/'assembly').mkdir();(root/'slot-nut-study').mkdir()
            blend = out/'square-slot-loading.blend';blend.write_bytes(b'fixture blend')
            native = root/'slot-nut-study/Slot_nut_study.FCStd';native.write_bytes(b'fixture native')
            contract = root/'assembly/SLOT-LOADING.json';contract.write_text(json.dumps(self.contract))
            self.report.update(blend_sha256=sha(blend), contract_sha256=sha(contract))
            reopen = out/'LOADING-REOPEN.json';reopen.write_text(json.dumps(self.report))
            self.bound.update(reopen_report_sha256=sha(reopen), contract_sha256=sha(contract), source_cached_document_sha256=sha(native))
            (out/'DISPLAY-BOUND.json').write_text(json.dumps(self.bound))
            self.manifest['files']['Slot_nut_study.FCStd']['sha256'] = sha(native)
            (root/'slot-nut-study/MANIFEST.json').write_text(json.dumps(self.manifest))
            self.assertTrue(validate_display_files(root, out))
            native.write_bytes(b'changed source')
            with self.assertRaises(ValueError):validate_display_files(root, out)

if __name__ == '__main__':unittest.main()
