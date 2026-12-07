import copy
import importlib
import inspect
import json
import os
from pathlib import Path
import tempfile
import unittest
from .shim_catalog import catalog_rows, VARIANT
from .square_nut_catalog import seed_rows


class ShimCatalogTests(unittest.TestCase):
    def bundle(self, **kw):
        return catalog_rows(bom_path=kw.pop('bom_path', os.environ['CHASSIS_SHIM_BOM']), **kw)

    def test_actual_rows_and_constructors(self):
        bundle=self.bundle()
        for name, records in bundle['rows'].items():
            cls=getattr(importlib.import_module('mech.objects.catalog.'+name),name)
            for row in records:
                self.assertFalse(set(row)-set(inspect.signature(cls.__init__).parameters))
                obj=cls(**row)
                self.assertTrue(all(getattr(obj,k)==v for k,v in row.items()))
        variant=bundle['rows']['MechPartVariant'][0]
        self.assertEqual(variant['name'],VARIANT)
        self.assertEqual(json.loads(variant['dims_json']),dict(inner_diameter_mm=3,outer_diameter_mm=6,thickness_mm=.5))
        self.assertEqual(variant['mass_g'],-1)
        self.assertFalse(bundle['source_geometry_equivalence'])
        self.assertEqual(bundle['quantity_rows'],[])
        self.assertFalse(bundle['source_quantity_context']['add_counts'])

    def test_no_implicit_thread_pair_or_material(self):
        rows=self.bundle()['rows']
        bore=rows['MechFeature'][0]
        self.assertEqual(bore['key'],'bore-3-nominal')
        self.assertEqual(json.loads(bore['load_rating_json']),{})
        self.assertEqual(json.loads(rows['MechFeature'][2]['origin_json']),[0,0,.5])
        self.assertEqual(rows['MechPartFamily'][0]['standard'],'')
        self.assertEqual(rows['MechPartFamily'][0]['material_default_ids_json'],'[]')

    def test_refusals_and_seed_preservation(self):
        before=copy.deepcopy(seed_rows()); bundle=self.bundle()
        for name,records in bundle['rows'].items():
            with self.assertRaises(ValueError):self.bundle(existing_rows={name:records})
        self.assertEqual(before,seed_rows())
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'wrong.js';path.write_text('var bom = {};')
            with self.assertRaisesRegex(ValueError,'hash'):self.bundle(bom_path=path)


if __name__=='__main__': unittest.main()
