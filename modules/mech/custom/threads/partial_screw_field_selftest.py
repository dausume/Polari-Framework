"""Actual Matrix wholebody study, handedness, native appropriate-region checks."""
import copy,json,math,os,shutil,tempfile,unittest
from pathlib import Path
from .partial_screw_field import specification,screw_rows,material_field_mm,PINS
from .metric_basic import boundary_radius_mm,manager_from_rows

class PartialScrewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ['PARTIAL_SCREW_WB']);cls.bundles={L:screw_rows(specification(source_root=cls.root,length_mm=L,units='mm',handedness='RH'),name='whole-'+str(L)) for L in [30,35]}
        cls.managers={L:manager_from_rows(b['rows']) for L,b in cls.bundles.items()}
    def check(self,L,p,inside):
        from mathshapes.custom.shape_anchor import evaluate_offset
        from matrices.matrix_equation_executor import evaluate_equation
        b=self.bundles[L];m=self.managers[L];cm=[v/10 for v in p]
        o=evaluate_offset(m,b['offset_ref'],*cm);self.assertTrue(o['ok'],o)
        v=float(evaluate_equation(m.objectTables['MatrixEquationDefinition'][b['field_ref']],{'p':cm+[1]},manager=m))
        self.assertAlmostEqual(v,o['result'],places=10);self.assertEqual(o['insideResult'],inside,(L,p));self.assertEqual(material_field_mm(b['screw_spec'],*p)<=0,inside)
    def test_shank_join_head_and_caps(self):
        for L in self.bundles:
            for p,value in [([1.49,0,-3],True),([1.51,0,-3],False),([1,0,-L+.01],True),([1,0,-L-.01],False),([2,0,-.01],False),([2,0,.01],True),([2,0,1.64],True),([2,0,1.66],False),([2.84,0,.5],True),([2.86,0,.5],False),([-1.4,0,-L+18-.01],False),([-1.4,0,-L+18+.01],True),([0,0,.60],True),([0,0,.62],False)]:self.check(L,p,value)
    def test_hex_socket_flats_corners(self):
        for L in self.bundles:
            for i in range(6):
                for angle,r in [(math.pi/6+i*math.pi/3,2.03/2),(i*math.pi/3,2.03/math.sqrt(3))]:
                    for d in [-.005,.005]:self.check(L,[(r+d)*math.cos(angle),(r+d)*math.sin(angle),1],d>0)
    def test_RH_translation_no_reflection(self):
        for L,b in self.bundles.items():
            s=b['screw_spec'];self.assertEqual(s['thread_region_mm'],[-L,-L+18]);self.assertEqual(s['thread']['handedness'],'RH')
            for i in range(24):
                theta=.17+i*.22;w=2.13+i*.23;r=boundary_radius_mm(s['thread'],theta,w)
                # Increasing theta requires positiveZ advance, not a reflected LH helix.
                same=boundary_radius_mm(s['thread'],theta+.7,w+.5*.7/(2*math.pi));self.assertAlmostEqual(r,same,places=10)
                for d in [-.002,.002]:self.check(L,[(r+d)*math.cos(theta),(r+d)*math.sin(theta),w-L],d<0)
    def test_native_regions_and_expected_head_surplus(self):
        path=os.environ.get('PARTIAL_SCREW_NATIVE_AUDIT')
        if not path:self.skipTest('Independent native audit not supplied')
        for record in json.loads(Path(path).read_text()):
            for point in record['points']:
                self.assertGreater(point['boundary_distance_mm'],.01)
                expected=True if point['name']=='head-cylinder-surplus' else point['inside']
                self.check(record['length_mm'],point['point_mm'],expected)
                if point['name']=='head-cylinder-surplus':self.assertFalse(point['inside'])
    def test_source_identity_refusals(self):
        kwargs=dict(source_root=self.root,length_mm=30,units='mm',handedness='RH')
        for change in [dict(length_mm=True),dict(length_mm=29),dict(length_mm=float('nan')),dict(length_mm=float('inf')),dict(units='cm'),dict(handedness='LH')]:
            with self.assertRaises(ValueError):specification(**dict(kwargs,**change))
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for rel in PINS:
                p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(self.root/rel,p)
            for rel in PINS:
                p=root/rel;data=p.read_bytes();p.write_bytes(data+b'\n')
                with self.assertRaisesRegex(ValueError,'hash mismatch'):specification(**dict(kwargs,source_root=root))
                p.write_bytes(data)
        s=copy.deepcopy(self.bundles[30]['screw_spec']);s['thread']['gender']='internal'
        with self.assertRaises(ValueError):screw_rows(s,name='bad')
    def test_identity_and_limit_separation(self):
        a=self.bundles[30]['screw_spec'];b=self.bundles[35]['screw_spec']
        self.assertEqual(a['candidate_identity'],'iso7380-1-M3x30');self.assertEqual(b['candidate_identity'],'study-button-M3x35-b18')
        self.assertTrue(a['standard_length_table_member']);self.assertFalse(b['standard_length_table_member'])
        for s in [a,b]:self.assertFalse(s['thread_phase_registered']);self.assertFalse(s['whole_model_conservative_bound']);self.assertFalse(s['native_geometry_equivalence'])

if __name__=='__main__':unittest.main()
