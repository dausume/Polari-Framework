"""Round trips from resident beam rows and attachment recipes to assembly solids."""
import json
import unittest
from types import SimpleNamespace

from mech.custom import extrusion_rows, parametric_parts
from mech.custom.assembly_geometry import variant_spec
from mech.custom.beam_attachments import beam_attachments
from mech.custom.families import formed_steel as steel
from mech.custom.part_source import part_from_source
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS
from mech.mech_formed_steel_seed import catalogue_rows


class AttachmentTest(unittest.TestCase):
    def setUp(self):
        _, _, self.stock, features = catalogue_rows()
        self.manager = SimpleNamespace(objectTables={
            'MechPartVariant': {r['name']:r for r in SEED_PART_VARIANTS+self.stock},
            'MechFeature': {r['name']:r for r in SEED_FEATURES+features}})

    def test_aluminum_catalog_and_generated_runs(self):
        candidates = beam_attachments(self.manager, dict(object_type='MechPartVariant',
                                      name='extrusion-2020-L300'))['candidates']
        self.assertEqual(len({c['host_feature']['name'] for c in candidates}),4)
        self.assertEqual({c['recipes']['attachment']['recipe']['family'] for c in candidates},{'drilled-plate','corner-bracket'})
        self.assertEqual({c['screw']['name'] for c in candidates},{'iso4762-M4x8'})
        ops = extrusion_rows
        ops.extrusion_refresh(self.manager)
        profile = ops.extrusion_copy(self.manager,profile='30-4')['profile']
        ops.extrusion_set_kind(self.manager,profile=profile,element='side:0,0,N',kind='v-slot')
        beam = ops.beam_new(self.manager,profile=profile)['beam']
        variant = part_from_source(self.manager,source='MechExtrusionBeam:'+beam)['variant']
        beam_ref = dict(object_type='MechExtrusionBeam',name=beam)
        setups = beam_attachments(self.manager,beam_ref)['candidates']
        self.assertEqual(setups,beam_attachments(self.manager,variant)['candidates'])
        self.assertEqual({c['derivation']['feature_dimensions']['side_kind'] for c in setups},{'t-slot','v-slot'})
        self.assertTrue(any(c['route']=='extrusion-carrier' for c in setups))
        for feature in self.manager.objectTables['MechFeature'].values():
            if feature['variant_ref']==variant and feature['kind']=='slot':
                dims = json.loads(feature['dims_json'])
                dims['ends'] = 'closed (drop-in T-nuts only)'
                feature['dims_json'] = json.dumps(dims)
        self.assertFalse(beam_attachments(self.manager,variant)['candidates'])

    def test_layout_and_recipe_roundtrip(self):
        rows = [dict(face='web',width_mm=8,length_mm=16,transverse_mm=17,stations_mm=[21,48,99]),
                dict(face='side',width_mm=7,length_mm=7,transverse_mm=18,stations_mm=[63])]
        out = part_from_source(self.manager,'formed-steel:'+steel.ANGLE,recipe=dict(punch_rows=rows))
        candidates = beam_attachments(self.manager,out['variant'])['candidates']
        brackets = [c for c in candidates if c['recipes']['attachment']['recipe']['family']=='corner-bracket']
        self.assertEqual({c['recipes']['attachment']['recipe']['parameters']['hole_pitch_mm'] for c in brackets},{27,51})
        for link in brackets[0]['recipes'].values():
            part = part_from_source(self.manager,link['source'],recipe=link['recipe'])
            self.assertEqual(part['identity'],link['revision'])
            self.assertIn('spec',variant_spec(self.manager,part['variant']))
        for key in ('nut','screw'):
            self.assertIn('spec',variant_spec(self.manager,brackets[0][key]['name']))
        for bad in [dict(rows[0],stations_mm=[1]),dict(rows[0],stations_mm=[21,23])]:
            with self.assertRaises(ValueError):
                steel.build(steel.ANGLE,dict(punch_rows=[bad]))
        self.assertEqual(steel.build(steel.ANGLE,dict(punch_rows=rows))['identity'],
                         steel.build(steel.ANGLE,dict(punch_rows=rows[::-1]))['identity'])

    def test_manufacturer_variants_and_clamps(self):
        for row in self.stock:
            candidates = beam_attachments(self.manager,row)['candidates']
            self.assertTrue(candidates,row['name'])
            if row['family_ref']==steel.TUBE:
                self.assertEqual({c['route'] for c in candidates},{'external-saddle'})
            for c in candidates:
                self.assertLessEqual(c['derivation']['screw_length_mm'],c['derivation']['maximum_length_mm'])
                self.assertGreaterEqual(c['derivation']['screw_length_mm'],c['derivation']['minimum_length_mm'])
        hs = steel.build(steel.STRUT,dict(section='p1000hs-study'))['parameters']
        self.assertEqual((hs['slot_width_mm'],hs['slot_length_mm'],hs['pitch_mm']),(14.2875,14.2875,47.625))

    def test_native_shapes(self):
        try:
            import FreeCAD as App
        except ImportError:
            self.skipTest('Requires native CAD interpreter')
        from mech.custom.freecad import assembly_worker,compact_parts
        stock = next(r for r in self.stock if 'p1000t-study' in r['name'])
        c = next(c for c in beam_attachments(self.manager,stock)['candidates']
                 if c['route']=='channel-slide' and c['nut']['name']=='iso4032-M6' and c['fasteners_each']==1)
        doc = App.newDocument()
        try:
            carrier = c['recipes']['backing']['recipe']
            shape = compact_parts.build(doc,carrier).Shape
            self.assertAlmostEqual(shape.Volume,parametric_parts.closed_form_volume(carrier),places=6)
            member = assembly_worker.build_spec(variant_spec(self.manager,stock['name'])['spec'])
            d = c['derivation']['host_dimensions']
            shoe = shape.copy()
            shoe.rotate(App.Vector(),App.Vector(1,0,0),90)
            shoe.translate(App.Vector(d['width_mm']/2,
                d['height_mm']-d['curl_inside_radius_mm']-d['wall_mm']-d['return_mm'],100))
            self.assertLess(shoe.common(member).Volume,1e-6)
            self.assertAlmostEqual(shoe.distToShape(member)[0],0,places=6)
            for k in ('screw','nut'):
                sh = assembly_worker.build_spec(variant_spec(self.manager,c[k]['name'])['spec'])
                self.assertTrue(sh.isValid() and len(sh.Solids)==1)
            for options in [dict(section='p1000hs-study'),dict(section='p1000wt-study'),
                            dict(punch_rows=[dict(face='web',transverse_mm=20,width_mm=9,length_mm=14,stations_mm=[22,98])])]:
                model = steel.build(steel.STRUT,options)
                self.assertAlmostEqual(steel.native_shape(model).Volume,model['volume_mm3'],places=5)
        finally:
            App.closeDocument(doc.Name)


if __name__=='__main__':
    unittest.main()
