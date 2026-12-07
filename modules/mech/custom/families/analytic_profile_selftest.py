"""Run with Python for contract checks; FreeCAD Python enables native checks.

POLARI_ANALYTIC_DECK_SOURCE optionally enables the pinned real-source case.
"""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from . import analytic_profile as p
try:
    import FreeCAD as A
    import Part
except ImportError:
    A=Part=None


def annulus():
    def circle(radius):
        return dict(kind='circle-arc',center_mm=[0,0,0],radius_mm=radius,u=[1,0,0],v=[0,1,0],start_rad=0,end_rad=2*math.pi)
    return dict(schema=p.SCHEMA,generator_version=p.VERSION,family_id='analytic-profile-extrusion',name='annulus-fixture',units='mm',
                source=dict(ref='analytic-test-fixture',sha256=hashlib.sha256(b'analytic annulus fixture').hexdigest(),face_index=0),
                plane=dict(origin_mm=[0,0,0],normal=[0,0,1]),loops=[dict(role='outer',curves=[circle(5)]),dict(role='hole',curves=[circle(2)])],
                extrusion=dict(direction=[0,0,1],length_mm=3))


class ContractTests(unittest.TestCase):
    def test_explicit_units_source_and_version(self):
        for field,value in [('units','cm'),('generator_version','unrecognized')]:
            r=annulus();r[field]=value
            with self.assertRaises(ValueError):p.normalize(r)
        r=annulus();r['source']['sha256']='unknown'
        with self.assertRaises(ValueError):p.normalize(r)
        r=annulus();r['source']['face_index']=True
        with self.assertRaises(ValueError):p.normalize(r)

    def test_nonfinite_axes_and_open_loops_refused(self):
        edits=[lambda r:r['extrusion'].update(length_mm=float('nan')),
               lambda r:r['extrusion'].update(direction=[1,0,0]),
               lambda r:r['loops'][0]['curves'][0].update(v=[1,0,0]),
               lambda r:r['loops'][0]['curves'][0].update(center_mm=[0,0,1]),
               lambda r:r['loops'][0]['curves'][0].update(end_rad=math.pi)]
        for edit in edits:
            r=annulus();edit(r)
            with self.assertRaises(ValueError):p.normalize(r)

    def test_closed_numeric_functions_and_length_identity(self):
        r=annulus();roundtrip=json.loads(json.dumps(r));self.assertEqual(p.normalize(r),p.normalize(roundtrip))
        self.assertEqual(p.curve_point(r['loops'][0]['curves'][0],0),[5,0,0])
        self.assertNotEqual(p.revision(r),p.revision(p.with_length(r,6)))
        functions=p.analytic_functions(r)
        self.assertFalse(functions['matrix_equation_rows_registered'])
        self.assertEqual(functions['curves'][0]['t_domain'],[0,2*math.pi])

    def test_executable_or_unknown_curve_fields_refused(self):
        r=annulus();r['loops'][0]['curves'][0]['expression']='__import__("os").system("false")'
        with self.assertRaises(ValueError):p.normalize(r)
        r=annulus();r['loops'][0]['curves'][0]['kind']='bspline'
        with self.assertRaises(ValueError):p.normalize(r)


@unittest.skipIf(A is None,'FreeCAD Python required')
class NativeTests(unittest.TestCase):
    def test_full_circle_hole_and_source_independent_regeneration(self):
        r=annulus()
        expected=Part.makeCylinder(5,3).cut(Part.makeCylinder(2,3))
        with patch.object(Part,'read',side_effect=AssertionError('Source CAD must not be read during regeneration')):
            generated=p.shape(json.loads(json.dumps(r)))
        self.assertTrue(p.compare(expected,generated)['equivalent'])
        self.assertAlmostEqual(generated.Volume,math.pi*(25-4)*3,places=8)

    def test_holes_outside_or_overlapping_refused(self):
        r=annulus();r['loops'][1]['curves'][0]['center_mm']=[5,0,0]
        with self.assertRaises(ValueError):p.shape(r)
        r=annulus();r['loops'].append(copy.deepcopy(r['loops'][1]))
        with self.assertRaises(ValueError):p.shape(r)

    def test_native_length_edit_and_saved_reopen(self):
        r=annulus();doc=A.newDocument('AnalyticProfileTest')
        try:
            result=p.build(doc,r);result.LengthFwd=6;doc.recompute()
            expected=Part.makeCylinder(5,6).cut(Part.makeCylinder(2,6))
            self.assertTrue(p.compare(expected,result.Shape)['equivalent'])
            self.assertFalse(p.compare(p.shape(r),result.Shape)['equivalent'])
            with tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/'Annulus.FCStd';doc.saveAs(str(path));name=doc.Name;A.closeDocument(name);doc=None
                reopened=A.openDocument(str(path))
                try:self.assertTrue(p.compare(expected,reopened.getObject('AnalyticExtrusion').Shape)['equivalent'])
                finally:A.closeDocument(reopened.Name)
        finally:
            if doc:A.closeDocument(doc.Name)

    @unittest.skipUnless(os.environ.get('POLARI_ANALYTIC_DECK_SOURCE'),'Deck source not configured')
    def test_real_deck_and_equal_volume_wrong_placement_control(self):
        source=os.environ['POLARI_ANALYTIC_DECK_SOURCE'];r=p.extract(source,23,[0,3,0],name='deck-test')
        reference=Part.read(source);generated=p.shape(r)
        self.assertEqual(len(r['loops'][0]['curves']),28)
        self.assertTrue(p.compare(reference,generated)['equivalent'])
        twice=p.shape(p.with_length(r,6))
        self.assertAlmostEqual(twice.Volume,reference.Volume*2,places=6)
        self.assertFalse(p.compare(reference,twice)['equivalent'])
        shifted=generated.copy();shifted.translate(A.Vector(1,0,0))
        report=p.compare(reference,shifted)
        self.assertLess(report['volume_delta_mm3'],1e-6)
        self.assertFalse(report['equivalent'])
        self.assertGreater(report['bounds_max_delta_mm'],0.99)


if __name__=='__main__':unittest.main()
