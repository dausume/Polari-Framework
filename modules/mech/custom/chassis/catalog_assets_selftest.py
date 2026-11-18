import copy
import json
import unittest
from .catalog_assets import match, PIN


def fixture():
    table = {'P': .5, 's_nom': 5.5, 'm': 2.4}
    variant = dict(name='iso4032-M3', family_ref='iso4032', size_key='M3',
                   dims_json=json.dumps(dict(table, d=3)), length_mm=-1,
                   interfaces_json='["iso4032-M3:thread"]')
    item = dict(workbench_type='ISO4032', diameter='M3', nominal_length_mm=None,
                thread=True, right_handed=True, valid=True, solids=1)
    report = dict(source_commit=PIN, units='mm', dimension_tables={'M3': {'ISO4032def': table}},
                  thread_generation_mode='standard, unscaled; user 3D-print compensation refused',
                  items={'iso4032-M3': item})
    return report, [variant]


class CatalogAssetTests(unittest.TestCase):
    def test_match_does_not_create_quantity_or_change_catalogue(self):
        report, variants = fixture(); before = copy.deepcopy(variants)
        row = match(report, variants)[0]
        self.assertEqual(row['variant_ref'], 'iso4032-M3')
        self.assertIsNone(row['quantity'])
        self.assertEqual(variants, before)

    def test_missing_candidate_is_not_invented(self):
        report, _ = fixture()
        self.assertIsNone(match(report, [])[0]['variant_ref'])

    def test_original_m3_only_report(self):
        report, variants = fixture()
        report['dimension_tables'] = report['dimension_tables']['M3']
        self.assertEqual(match(report, variants)[0]['variant_ref'], 'iso4032-M3')

    def test_dimension_and_identity_failures(self):
        report, variants = fixture()
        for key, value in [('diameter', 'M2'), ('right_handed', False), ('thread', False),
                           ('nominal_length_mm', 3), ('solids', 2), ('solids', True)]:
            bad = copy.deepcopy(report); bad['items']['iso4032-M3'][key] = value
            with self.assertRaises(ValueError): match(bad, variants)
        for key, value in [('m', 2.5), ('P', float('nan')), ('s_nom', True)]:
            bad = copy.deepcopy(report); bad['dimension_tables']['M3']['ISO4032def'][key] = value
            with self.assertRaises(ValueError): match(bad, variants)
        with self.assertRaises(ValueError): match(dict(report, units='cm'), variants)
        with self.assertRaises(ValueError): match(report, variants + variants)
        with self.assertRaises(ValueError): match(dict(report, thread_generation_mode='3D-print scaled'), variants)
        for table in ({}, {'P': .5, 's_nom': 5.5}):
            bad = copy.deepcopy(report); bad['dimension_tables']['M3']['ISO4032def'] = table
            with self.assertRaises(ValueError): match(bad, variants)

    def test_cutter_not_hardware(self):
        report, variants = fixture()
        report['items']['screwtap-M3x0.5-L12'] = {'workbench_type': 'ScrewTap'}
        row = match(report, variants)[1]
        self.assertEqual(row['role'], 'cutter-or-demonstration')
        self.assertIsNone(row['variant_ref'])


if __name__ == '__main__': unittest.main()
