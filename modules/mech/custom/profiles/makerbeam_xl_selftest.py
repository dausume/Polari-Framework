"""Offline contract tests: python -m mech.custom.profiles.makerbeam_xl_selftest."""
import ast
import json
import math
import unittest
from . import makerbeam_xl as m


class ProfileTests(unittest.TestCase):
    def test_source_and_profile_distinction(self):
        p=m.profile_spec(200)
        self.assertEqual(p['dimensions_mm']['cw'],3.)
        self.assertEqual(p['dimensions_mm']['d2'],-2.55)
        self.assertEqual(p['source']['sha256'],m.SOURCE_SHA256)
        self.assertEqual(len(p['bores']),5)
        self.assertEqual(p['bores'][1]['center_xy_mm'],[-5.175,-5.175])
        self.assertIsNone(p['stock_identity'])
        self.assertIsNone(p['material'])
        self.assertEqual(p['source']['license_spdx'],'GPL-3.0-or-later')

    def test_invalid_lengths(self):
        for value in [0,-1,True,False,'200',None,float('nan'),float('inf'),-float('inf')]:
            with self.subTest(value=value), self.assertRaises(ValueError): m.profile_spec(value)

    def test_frames_and_length(self):
        for length in [80,100,200,200.123456789]:
            p=m.profile_spec(length)
            self.assertEqual(p['frames'][1]['origin_mm'],[0,0,length])
            for f in p['frames']:
                x,y,z=f['x_axis'],f['y_axis'],f['z_axis']
                self.assertEqual([x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0]],z)
                self.assertAlmostEqual(sum(v*v for v in z),1)
                self.assertTrue(f['key'].startswith('makerbeam-xl/'))
            self.assertEqual([f['extent_mm'] for f in p['frames'][2:]],[length]*4)
        a=m.opt_in_rows(200.00000001)['MechPartVariant'][0]['name']
        b=m.opt_in_rows(200.00000002)['MechPartVariant'][0]['name']
        self.assertNotEqual(a,b)

    def test_schema_and_references(self):
        rows=m.opt_in_rows(200)
        for cls,records in rows.items():
            tree=ast.parse((m.ROOT/'objects/catalog'/f'{cls}.py').read_text())
            ctor=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__init__')
            fields={a.arg for a in ctor.args.args}-{'self','manager'}
            for record in records:
                self.assertFalse(set(record)-fields)
                for key,value in record.items():
                    if key.endswith('_json'):json.loads(value)
        variant=rows['MechPartVariant'][0]
        self.assertEqual(set(json.loads(variant['interfaces_json'])),{f['name'] for f in rows['MechFeature']})
        self.assertEqual(variant['mass_g'],-1)
        self.assertEqual(variant['item_ref'],'')
        self.assertEqual(rows['MechPartFamily'][0]['dimension_source_ref'],rows['DimensionSource'][0]['name'])
        for f in rows['MechFeature']:self.assertEqual(f['variant_ref'],variant['name'])

    def test_volume_mass_units_and_no_material_default(self):
        r=m.volume_and_mass(200,area_mm2=100,area_basis='test validated section fixture')
        self.assertEqual(r['volume_mm3'],20000)
        self.assertIsNone(r['mass_kg'])
        r=m.volume_and_mass(200,area_mm2=100,area_basis='test fixture',density_kg_m3=2700,density_basis='explicit test knob')
        self.assertAlmostEqual(r['mass_kg'],.054)
        self.assertIsNone(r['second_moments_mm4'])
        for area in [0,-1,225,226,float('nan'),float('inf'),True]:
            with self.subTest(area=area),self.assertRaises(ValueError):m.volume_and_mass(200,area_mm2=area,area_basis='test')
        for kwargs in [dict(area_basis=''),dict(density_kg_m3=2700),dict(density_kg_m3=-1,density_basis='test'),dict(density_basis='orphan')]:
            args=dict(area_mm2=100,area_basis='test');args.update(kwargs)
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):m.volume_and_mass(200,**args)

    def test_calls_do_not_mutate_definition(self):
        a=m.profile_spec(100);a['dimensions_mm']['cw']=99
        self.assertEqual(m.profile_spec(200)['dimensions_mm']['cw'],3)
        json.dumps(m.opt_in_rows(100),allow_nan=False)


if __name__=='__main__':unittest.main()
