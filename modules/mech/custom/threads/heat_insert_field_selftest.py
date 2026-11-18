"""Pinned profile, supported Matrix, independent native exterior and refusals.

HEAT_INSERT_WB selects the required pinned external source checkout.
HEAT_INSERT_REFERENCE optionally selects independent Thread=False WB probes.
"""
import copy,json,math,os,tempfile,unittest
from pathlib import Path
from .heat_insert_field import heat_insert_spec,heat_insert_rows,material_field_mm,radial_profile_field_mm,PINS
from .metric_basic import manager_from_rows,boundary_radius_mm

class HeatInsertTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ['HEAT_INSERT_WB'])
        cls.kw=dict(source_root=cls.root,length_mm=4,external_diameter_mm=5,units='mm',gender='internal',handedness='RH')
        cls.spec=heat_insert_spec(**cls.kw)
        cls.bundle=heat_insert_rows(cls.spec,name='heat-test')
        cls.manager=manager_from_rows(cls.bundle['rows'])
    def check(self,p,expected):
        from mathshapes.custom.shape_anchor import evaluate_offset
        from matrices.matrix_equation_executor import evaluate_equation
        cm=[v/10 for v in p];b=self.bundle;m=self.manager
        result=evaluate_offset(m,b['offset_ref'],*cm);self.assertTrue(result['ok'],result)
        matrix=float(evaluate_equation(m.objectTables['MatrixEquationDefinition'][b['field_ref']],{'p':cm+[1]},manager=m))
        self.assertAlmostEqual(matrix,result['result'],places=10)
        self.assertEqual(result['insideResult'],expected,p)
        self.assertEqual(material_field_mm(self.spec,*p)<=0,expected,p)
    def test_segments_caps_steps(self):
        segs=self.spec['profile_segments']
        for s in segs:
            for fraction in [.05,.5,.95]:
                z=s['z0_mm']+fraction*(s['z1_mm']-s['z0_mm']);r=s['r0_mm']+fraction*(s['r1_mm']-s['r0_mm'])
                for delta in [-.0001,.0001]:self.check([r+delta,0,z],delta<0)
        for left,right in zip(segs,segs[1:]):
            if left['r1_mm']==right['r0_mm']:continue
            r=(left['r1_mm']+right['r0_mm'])/2;z=left['z1_mm']
            self.check([r,0,z-.00001],r<left['r1_mm'])
            self.check([r,0,z+.00001],r<right['r0_mm'])
            self.assertLessEqual(radial_profile_field_mm(segs,r,0,z),0)
        for z,inside in [(-.001,False),(.001,True),(3.999,True),(4.001,False)]:self.check([1.9,0,z],inside)
        self.assertEqual(self.spec['math_to_WB_native']['translation_mm'],[0,0,-4])
    def test_thread_and_void(self):
        for i in range(24):
            theta=.17+i*.29;z=.1+i*.16;r=boundary_radius_mm(self.spec['thread'],theta,z)
            for d in [-.002,.002]:self.check([(r+d)*math.cos(theta),(r+d)*math.sin(theta),z],d>0)
        self.check([0,0,2],False)
    def test_native_exterior(self):
        path=os.environ.get('HEAT_INSERT_REFERENCE')
        if not path:self.skipTest('External independent native profile reference not supplied')
        data=json.loads(Path(path).read_text());self.assertGreater(len(data['points']),1000)
        for point in data['points']:self.check(point['math_point_mm'],point['inside'])
    def test_refusals(self):
        for change in [dict(length_mm=True),dict(length_mm=0),dict(length_mm=float('nan')),dict(external_diameter_mm=float('inf')),dict(external_diameter_mm=2),dict(external_diameter_mm=100),dict(units='cm'),dict(gender='external'),dict(handedness='LH')]:
            with self.assertRaises(ValueError):heat_insert_spec(**dict(self.kw,**change))
        for key,value in [('length_mm',True),('knurl_grooves_omitted',False),('fit_certified',True)]:
            s=copy.deepcopy(self.spec);s[key]=value
            with self.assertRaises(ValueError):heat_insert_rows(s,name='bad')
        for p in [(True,0,1),(0,float('nan'),1),(0,0,float('inf'))]:
            with self.assertRaises(ValueError):material_field_mm(self.spec,*p)
        before=copy.deepcopy(self.spec);heat_insert_rows(self.spec,name='unmutated');self.assertEqual(before,self.spec)
    def test_hash_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for rel in PINS:
                p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((self.root/rel).read_bytes())
            for rel in PINS:
                p=root/rel;original=p.read_bytes();p.write_bytes(original+b'\n')
                with self.assertRaisesRegex(ValueError,'hash mismatch'):heat_insert_spec(**dict(self.kw,source_root=root))
                p.write_bytes(original)
    def test_limits(self):
        s=self.spec
        self.assertTrue(s['knurl_grooves_omitted']);self.assertFalse(s['WB_geometry_equivalence']);self.assertFalse(s['exact_source_insert_PD_equivalence']);self.assertFalse(s['thread_phase_registered_to_WB'])
        self.assertEqual(self.bundle['shape_units'],'cm');self.assertEqual(s['WB_pilot_numerical_epsilon_mm'],.001)
        self.assertEqual(len(s['profile_segments']),6)

if __name__=='__main__':unittest.main()
