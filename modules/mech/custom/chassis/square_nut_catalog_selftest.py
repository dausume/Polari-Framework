"""Source-only constructor/schema/refusal tests. Set SQUARE_NUT_WB_ROOT explicitly."""
import copy
import importlib
import inspect
import json
import os
from pathlib import Path
import tempfile
import unittest
from .square_nut_catalog import catalog_rows,export_bundle,seed_rows,sha,TABLE_SHA256,LICENSE_SHA256


class SquareNutCatalogTests(unittest.TestCase):
    def setUp(self):
        root=Path(os.environ['SQUARE_NUT_WB_ROOT'])
        self.table=root/'FsData/square_nut_def.csv';self.license=root/'LICENSE'
    def bundle(self,**changes):
        args=dict(source_table_path=self.table,license_path=self.license);args.update(changes)
        return catalog_rows(**args)
    def test_dimensions_sources_and_scope(self):
        bundle=self.bundle();rows=bundle['rows'];source=rows['DimensionSource'][0];family=rows['MechPartFamily'][0];variant=rows['MechPartVariant'][0]
        self.assertEqual(source['sha256'],TABLE_SHA256);self.assertEqual(source['license_spdx'],'GPL-2.0-only');self.assertEqual(source['path'],'')
        self.assertEqual(family['archetype_ref'],'at-nut');self.assertEqual(family['generator'],'');self.assertEqual(json.loads(family['material_default_ids_json']),[])
        self.assertEqual(len(rows['MechPartVariant']),1);self.assertEqual(variant['name'],'din562-M3')
        dims=json.loads(variant['dims_json']);self.assertEqual((dims['s'],dims['m'],dims['P'],dims['d']),(5.5,1.8,.5,3))
        self.assertEqual(variant['mass_g'],-1);self.assertEqual(variant['item_ref'],'')
        self.assertFalse(bundle['scope']['DIN557_M3_present']);self.assertFalse(bundle['installed_instances']);self.assertFalse(bundle['quantity_rows'])
        self.assertGreater(len(json.loads(family['dimension_table_json'])),1)
    def test_actual_constructors_and_schema(self):
        for name,records in self.bundle()['rows'].items():
            cls=getattr(importlib.import_module('mech.objects.catalog.'+name),name)
            fields=set(inspect.signature(cls.__init__).parameters)-{'self','manager'}
            for row in records:
                self.assertFalse(set(row)-fields)
                obj=cls(**row)
                for key,value in row.items():self.assertEqual(getattr(obj,key),value)
                self.assertIsNone(obj.manager)
    def test_feature_frames_and_no_strength(self):
        rows=self.bundle()['rows'];features=rows['MechFeature'];self.assertEqual(len(features),7)
        thread=next(x for x in features if x['kind']=='thread')
        self.assertEqual((thread['key'],thread['role'],thread['extent_mm']),('M3x0.5','female',1.8))
        self.assertEqual(json.loads(thread['origin_json']),[0,0,0]);self.assertEqual(json.loads(thread['axis_json']),[0,0,1])
        self.assertEqual(json.loads(thread['dims_json'])['engagement_available_mm'],-1)
        for f in features:self.assertEqual(json.loads(f['load_rating_json']),{})
        top=next(x for x in features if x['name'].endswith(':face-top'))
        self.assertEqual(json.loads(top['origin_json']),[0,0,1.8]);self.assertEqual(json.loads(top['axis_json']),[0,0,1])
        sides=[x for x in features if ':flat' in x['name']]
        self.assertEqual(len(sides),4)
        for f in sides:
            origin=json.loads(f['origin_json']);self.assertEqual(origin[2],.9);self.assertAlmostEqual(abs(origin[0])+abs(origin[1]),2.75)
    def test_source_and_license_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            wrong=Path(d)/'wrong';wrong.write_bytes(self.table.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'table hash'):self.bundle(source_table_path=wrong)
            wrong.write_bytes(self.license.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'license hash'):self.bundle(license_path=wrong)
    def test_identity_collisions_and_no_seed_mutation(self):
        before=copy.deepcopy(seed_rows());bundle=self.bundle()
        for cls,records in bundle['rows'].items():
            with self.subTest(cls=cls),self.assertRaisesRegex(ValueError,'collision'):
                self.bundle(existing_rows={cls:[copy.deepcopy(records[0])]})
        self.assertEqual(seed_rows(),before)
        self.assertIn('at-nut',{x['archetype_ref'] for x in before['MechPartFamily']})
    def test_self_contained_export(self):
        with tempfile.TemporaryDirectory() as d:
            export_bundle(source_table_path=self.table,license_path=self.license,out_dir=d)
            root=Path(d);manifest=json.loads((root/'MANIFEST.json').read_text())
            for name,entry in manifest['files'].items():self.assertEqual(sha(root/name),entry['sha256'])
            self.assertEqual(sha(root/'source/square_nut_def.csv'),TABLE_SHA256);self.assertEqual(sha(root/'source/LICENSE'),LICENSE_SHA256)
            self.assertEqual(json.loads((root/'ROWS.json').read_text())['rows'],self.bundle()['rows'])


if __name__=='__main__':unittest.main()
