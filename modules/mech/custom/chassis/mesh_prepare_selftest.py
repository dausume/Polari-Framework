"""Synthetic analytic subtraction and refusal tests; optional dependencies only."""
from pathlib import Path
import tempfile
import unittest
import copy
import numpy as np
import trimesh
from mesh_prepare import prepare,export_candidate,digest,containment_check


class MeshPrepareTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.assets=[]
        for name,extents in [('source',[4,4,4]),('cutter',[1,1,6])]:
            p=self.root/(name+'.stl');p.write_bytes(trimesh.creation.box(extents=extents).export(file_type='stl'))
            self.assets.append({'path':p.name,'sha256':digest(p),'units':'mm','coordinates':name+'-local','to_common':np.eye(4).tolist()})
        self.recipe={'schema':'polari.mesh-subtractive-recipe.v1','candidate_id':'analytic-through-square','units':'mm','common_frame':'fixture-local','source':self.assets[0],'cutters':[self.assets[1]],'cutters_must_be_disjoint':True,'preserve_source_bounds':True,'parameters':{'length':{'value':6,'units':'mm','basis':'fixture cutter measured length'}},'verification':{'volume_tolerance_mm3':1e-8,'intersection_volume_tolerance_mm3':1e-8,'bounds_tolerance_mm':1e-8,'stl_volume_tolerance_mm3':1e-6,'void_probes':[]}}
    def test_analytic_subtraction_and_exports(self):
        solid,report=prepare(self.recipe,self.root)
        self.assertAlmostEqual(solid.volume(),60,places=10)
        self.assertAlmostEqual(report['checks']['removed_volume_mm3'],4,places=10)
        self.assertLess(report['checks']['containment']['direct_excess_volume_mm3'],1e-8)
        report=export_candidate(solid,report,self.root/'export')
        self.assertEqual(report['exports']['stl']['status'],'strict-reimport-pass')
        self.assertFalse(report['fit_approved'])
    def test_incorrect_reference_source_refused(self):
        solid,_=prepare(self.recipe,self.root)
        with self.assertRaisesRegex(ValueError,'Containment'):
            containment_check(solid.translate((.1,0,0)),solid,direct_volume_tolerance_mm3=1e-6,intersection_volume_tolerance_mm3=.002)
    def test_void_controls(self):
        pose=np.eye(4);pose[0,3]=10
        probe={'kind':'cylinder','radius_mm':.1,'height_mm':1,'segments':32,'to_common':pose.tolist()}
        self.recipe['verification']['void_probes']=[probe]
        _,report=prepare(self.recipe,self.root);self.assertEqual(report['checks']['void_probes'][0]['source_overlap_mm3'],0)
        probe['to_common']=np.eye(4).tolist()
        with self.assertRaisesRegex(ValueError,'void probe'):prepare(self.recipe,self.root)
    def test_disjoint_cutter_claim_refused(self):
        self.recipe['cutters'].append(copy.deepcopy(self.assets[1]))
        with self.assertRaisesRegex(ValueError,'disjoint'):prepare(self.recipe,self.root)
    def test_no_material_removed_refused(self):
        self.recipe['cutters'][0]['to_common'][0][3]=20
        with self.assertRaises(ValueError):prepare(self.recipe,self.root)
    def test_units_paths_nonfinite_refused(self):
        for edit in ['units','path','tolerance','parameter']:
            recipe=copy.deepcopy(self.recipe)
            if edit=='units':recipe['units']='cm'
            elif edit=='path':recipe['source']['path']='../source.stl'
            elif edit=='tolerance':recipe['verification']['volume_tolerance_mm3']=float('nan')
            else:recipe['parameters']['length']['value']=float('inf')
            with self.assertRaises(ValueError):prepare(recipe,self.root)
    def test_preserve_bounds_refusal(self):
        path=self.root/'cutter.stl'
        path.write_bytes(trimesh.creation.box(extents=[2,6,6]).export(file_type='stl'))
        self.recipe['cutters'][0]['sha256']=digest(path)
        self.recipe['cutters'][0]['to_common'][0][3]=2
        with self.assertRaisesRegex(ValueError,'bounds changed'):prepare(self.recipe,self.root)


if __name__=='__main__':unittest.main()
