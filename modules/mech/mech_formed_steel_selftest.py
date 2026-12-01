"""Regression checks for formed stock through the ordinary catalogue and assembly paths."""
import json
import unittest
from types import SimpleNamespace

from mech.custom.assembly_geometry import variant_spec
from mech.custom.families import formed_steel as fs
from mech.custom.part_source import part_from_source
from mech.mech_formed_steel_seed import catalogue_rows


class FormedStockTest(unittest.TestCase):
    def test_seeds_and_custom_cut(self):
        sources, families, variants, features = catalogue_rows()
        self.assertEqual({s['name'] for s in sources}, {f['dimension_source_ref'] for f in families})
        by_name = {f['name']:f for f in features}
        manager = SimpleNamespace(objectTables={})
        for v in variants:
            options = json.loads(v['dims_json'])
            options.pop('volume_mm3')
            result = part_from_source(manager, v['source_ref'], recipe=options)
            self.assertEqual(result['variant'], v['name'])
            self.assertEqual(set(result['features']), set(json.loads(v['interfaces_json'])))
            self.assertTrue(all(by_name[f]['variant_ref']==v['name'] for f in result['features']))
            self.assertIn('spec',variant_spec(manager,v['name']))
            self.assertFalse(part_from_source(manager,v['source_ref'],recipe=options)['created'])
        source = 'formed-steel:'+fs.ANGLE
        a = part_from_source(manager,source,recipe=dict(length_mm=250))
        b = part_from_source(manager,source,recipe=dict(length_mm=275))
        self.assertNotEqual(a['variant'],b['variant'])
        row = manager.objectTables['MechPartVariant'][a['variant']]
        dims = json.loads(row['dims_json'])
        dims['wall_mm'] += 0.25
        row['dims_json'] = json.dumps(dims)
        self.assertIn('gap',variant_spec(manager,a['variant']))

    def test_geometry_and_process_variations(self):
        solid = fs.build(fs.STRUT,{})
        punched = fs.build(fs.STRUT,dict(section='p1000t-study'))
        row, = punched['punches']
        self.assertEqual(len(row['stations_mm']),6)
        self.assertGreater(solid['volume_mm3'],punched['volume_mm3'])
        both = fs.build(fs.STRUT,dict(route='back-to-back-welded-channels'))
        self.assertEqual(both['volume_mm3'],2*solid['volume_mm3'])
        for pattern,n in [('both-legs',2),('web-only',1),('side-only',1)]:
            self.assertEqual(len(fs.build(fs.ANGLE,dict(pattern=pattern))['punches']),n)
        direct = fs.build(fs.TUBE,{})
        round_first = fs.build(fs.TUBE,dict(route='round-erw-then-shaped'))
        self.assertNotEqual(direct['identity'], round_first['identity'])
        self.assertEqual(direct['volume_mm3'], round_first['volume_mm3'])

    def test_refusals(self):
        for family,options in [(fs.TUBE,{'route':'roll-formed-strip'}),(fs.ANGLE,{'length_mm':13}),
                               (fs.ANGLE,{'slot_width_mm':40}),(fs.ANGLE,{'length_mm':float('nan')}),
                               (fs.STRUT,{'return_mm':39}),(fs.TUBE,{'inside_radius_mm':20}),
                               (fs.STRUT,{'units':'inch'})]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                fs.build(family,options)


if __name__ == '__main__':
    unittest.main()
