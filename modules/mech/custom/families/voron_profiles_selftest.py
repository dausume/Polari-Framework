"""Contract checks plus optional real-source native acceptance checks."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from . import voron_profiles as v
from . import analytic_profile as a
try:
    import FreeCAD as A
    import Part
except ImportError:
    A=Part=None


class ContractTests(unittest.TestCase):
    def test_revision_normalization_edit_restore_and_no_qualification(self):
        for family in v.FAMILIES:
            recipe=v.default_recipe(family); baseline=v.compile_recipe(recipe)
            numeric=copy.deepcopy(recipe)
            numeric['parameters']={k:float(x) for k,x in numeric['parameters'].items()}
            self.assertEqual(v.compile_recipe(numeric)['geometry_revision'],baseline['geometry_revision'])
            changed=copy.deepcopy(recipe);key=next(iter(changed['parameters']));changed['parameters'][key]+=1
            result=v.compile_recipe(changed)
            self.assertNotEqual(result['geometry_revision'],baseline['geometry_revision'])
            self.assertEqual(result['qualification']['status'],'edited-design-unqualified')
            self.assertFalse(baseline['qualification']['source_equivalence'])
            changed['parameters'][key]=recipe['parameters'][key]
            self.assertEqual(v.compile_recipe(changed)['geometry_revision'],baseline['geometry_revision'])

    def test_synchronized_rail_and_stable_ids(self):
        recipe=v.default_recipe('voron-mgn7-rail'); first=v.compile_recipe(recipe)
        recipe['parameters'].update(length_mm=180,first_hole_mm=7,pitch_mm=16)
        second=v.compile_recipe(recipe)
        self.assertEqual(second['analytic_profile']['extrusion']['length_mm'],180)
        self.assertEqual(second['cut_parameters']['length_mm'],180)
        self.assertEqual([x['id'] for x in first['features']],[x['id'] for x in second['features']])
        self.assertEqual(second['features'][-1]['origin_mm'],[0,-2.4,151])

    def test_invalid_values_and_patterns(self):
        for family in v.FAMILIES:
            for key in v.FAMILIES[family]['defaults']:
                for value in [True,'3',None,float('nan'),float('inf'),-1,10**1000]:
                    r=v.default_recipe(family);r['parameters'][key]=value
                    with self.subTest(family=family,key=key,value=str(value)[:20]):
                        with self.assertRaises(ValueError):v.compile_recipe(r)
        for changes in [dict(hole_count=1.5),dict(hole_count=33),dict(length_mm=142),dict(first_hole_mm=2.3),dict(pitch_mm=4.6)]:
            r=v.default_recipe('voron-mgn7-rail');r['parameters'].update(changes)
            with self.assertRaises(ValueError):v.compile_recipe(r)
        r=v.default_recipe('voron-deck-panel');r['parameters']['profile']='arbitrary'
        with self.assertRaises(ValueError):v.compile_recipe(r)

    def test_pinned_profile_and_dependency_identity(self):
        recipe=v.default_recipe('voron-deck-panel');baseline=v.compile_recipe(recipe)
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp)/'deck.json').write_text('{}')
            with patch.object(v,'DATA',Path(temp)):
                with self.assertRaisesRegex(ValueError,'hash mismatch'):v.compile_recipe(recipe)
        with patch.object(a,'VERSION','next-generator-version'):
            # A changed profile generator cannot silently reuse a pinned v1 recipe.
            with self.assertRaises(ValueError):v.compile_recipe(recipe)
        recipe['generator_version']='future'
        with self.assertRaises(ValueError):v.compile_recipe(recipe)


@unittest.skipIf(A is None,'FreeCAD Python required')
class NativeTests(unittest.TestCase):
    def test_source_independent_build_reopen_and_edit(self):
        for family in v.FAMILIES:
            recipe=v.default_recipe(family); baseline=v.compile_recipe(recipe)
            with patch.object(Part,'read',side_effect=AssertionError('Generation must not read source CAD')):
                nominal=v.native_shape(recipe)
                changed=copy.deepcopy(recipe)
                if family=='voron-deck-panel':changed['parameters']['thickness_mm']=6
                else:changed['parameters'].update(length_mm=180,first_hole_mm=7,pitch_mm=16)
                edited=v.native_shape(changed)
                self.assertFalse(a.compare(nominal,edited)['equivalent'])
                self.assertTrue(a.compare(nominal,v.native_shape(recipe))['equivalent'])
                if family=='voron-deck-panel':self.assertAlmostEqual(edited.Volume,2*nominal.Volume,places=6)
                doc=A.newDocument('VoronProfileTest')
                try:
                    result=v.build(doc,changed)
                    with tempfile.TemporaryDirectory() as temp:
                        path=Path(temp)/'part.FCStd';doc.saveAs(str(path));A.closeDocument(doc.Name);doc=None
                        reopened=A.openDocument(str(path))
                        try:
                            obj=reopened.getObject('VoronProfilePart')
                            self.assertTrue(a.compare(edited,obj.Shape)['equivalent'])
                            self.assertEqual(obj.GeometryRevision,v.compile_recipe(changed)['geometry_revision'])
                            self.assertNotEqual(obj.GeometryRevision,baseline['geometry_revision'])
                        finally:A.closeDocument(reopened.Name)
                finally:
                    if doc:A.closeDocument(doc.Name)

    @unittest.skipUnless(os.environ.get('POLARI_VORON_SOURCE_ROOT'),'Real source root not configured')
    def test_pinned_source_comparisons_and_negative_controls(self):
        root=Path(os.environ['POLARI_VORON_SOURCE_ROOT'])
        sources={'voron-deck-panel':root/'rear-z-20261120/definitions/pd-2453242.step',
                 'voron-mgn7-rail':root/'rail-carrier-20261120/definitions/pd-2452827.step'}
        for family,path in sources.items():
            recipe=v.default_recipe(family); report=v.compare_source(recipe,path)
            self.assertTrue(report['equivalent'],report)
            self.assertEqual(report['geometry_revision'],v.compile_recipe(recipe)['geometry_revision'])
            with tempfile.TemporaryDirectory() as temp:
                wrong=Path(temp)/'wrong.step';wrong.write_bytes(b'wrong source')
                with self.assertRaisesRegex(ValueError,'source hash mismatch'):v.compare_source(recipe,wrong)
            shifted=v.native_shape(recipe);shifted.translate(A.Vector(1,0,0))
            wrong=a.compare(Part.read(str(path)),shifted)
            self.assertLess(wrong['volume_delta_mm3'],1e-6)
            self.assertFalse(wrong['equivalent'])
        moved=v.default_recipe('voron-mgn7-rail');moved['parameters']['first_hole_mm']=6
        report=v.compare_source(moved,sources['voron-mgn7-rail'])
        self.assertFalse(report['equivalent'])
        self.assertGreater(report['reference_minus_candidate_mm3'],1)


if __name__=='__main__':unittest.main()
