"""Actual supported field/Matrix evaluation, polygon boundaries and source checks."""
import ast
import copy
import math
import os
from pathlib import Path
import tempfile
import unittest
from .nut_field import nut_spec,nut_rows,standard_example,material_field_mm,TABLES
from .metric_basic import manager_from_rows,boundary_radius_mm,ROOT


def spec(profile='hex',hand='RH',phase=.23):
    return nut_spec(profile,size='M3',pitch_mm=.5,af_mm=5.5,height_mm=2.4 if profile=='hex' else 1.8,phase_rad=phase,units='mm',handedness=hand)


class NutFieldTests(unittest.TestCase):
    def assert_field(self,bundle,point,expected):
        from mathshapes.custom.shape_anchor import evaluate_offset
        from matrices.matrix_equation_executor import evaluate_equation
        manager=manager_from_rows(bundle['rows']);p=[x/10 for x in point]
        result=evaluate_offset(manager,bundle['offset_ref'],*p)
        self.assertTrue(result['ok'],result)
        emitted=manager.objectTables['MatrixEquationDefinition'][bundle['field_ref']]
        matrix=float(evaluate_equation(emitted,{'p':p+[1]},manager=manager))
        self.assertAlmostEqual(matrix,result['result'],places=10)
        # Independent analytic membership agrees in sign. The actual blank
        # cylinder emitter uses a quadratic radial polynomial, not r-R, so
        # field magnitudes are not interchangeable distances.
        self.assertEqual(material_field_mm(bundle['nut_spec'],*point)<=0,expected)
        self.assertEqual(result['insideResult'],expected)
    def test_flat_corner_caps_and_cavity(self):
        for profile in ['hex','square']:
            s=spec(profile);bundle=nut_rows(s,name='nut-'+profile);phase=s['phase_rad'];a=s['af_mm']/2;n=s['sides'];z=s['height_mm']/2
            for k in range(n):
                for angle,radius in [(phase+2*math.pi*k/n,a),(phase+(2*k+1)*math.pi/n,a/math.cos(math.pi/n))]:
                    for delta in [-.01,.01]:
                        self.assert_field(bundle,[(radius+delta)*math.cos(angle),(radius+delta)*math.sin(angle),z],delta<0)
            self.assert_field(bundle,[0,0,z],False)
            for height in [-.01,s['height_mm']+.01]:self.assert_field(bundle,[2,0,height],False)
            self.assert_field(bundle,[2,0,.01],True)
    def test_matrix_helical_cavity_over_two_turns_both_hands(self):
        comparisons=0;differences=0
        for profile in ['hex','square']:
            bundles={hand:nut_rows(spec(profile,hand),name=profile+hand) for hand in ['RH','LH']}
            for i in range(17):
                theta=i*math.pi/4+.17;z=.37+i*.013
                for hand,bundle in bundles.items():
                    radius=boundary_radius_mm(bundle['nut_spec']['thread'],theta,z)
                    for delta in [-.002,.002]:
                        point=[(radius+delta)*math.cos(theta),(radius+delta)*math.sin(theta),z]
                        self.assert_field(bundle,point,delta>0);comparisons+=1
                point=[1.35*math.cos(theta),1.35*math.sin(theta),z]
                differences+=(material_field_mm(bundles['RH']['nut_spec'],*point)<=0)!=(material_field_mm(bundles['LH']['nut_spec'],*point)<=0)
        self.assertEqual(comparisons,136);self.assertGreater(differences,0)
    def test_phase_rotates_polygon_not_thread(self):
        square=nut_rows(spec('square',phase=0),name='square0');rotated=nut_rows(spec('square',phase=math.pi/4),name='square45')
        self.assert_field(square,[3,0,.7],False);self.assert_field(rotated,[3,0,.7],True)
        for point in [[1.3,.1,.7],[1.1,.1,.7]]:
            self.assertEqual(material_field_mm(square['nut_spec'],*point)<=0,material_field_mm(rotated['nut_spec'],*point)<=0)
    def test_pinned_dimensions_and_hash_refusal(self):
        iso=ROOT/'custom/upstream/fasteners-wb-fddd07a/FsData/iso4032def.csv'
        a=standard_example('ISO4032-M3',source_table_path=iso,handedness='RH',phase_rad=0)
        self.assertEqual((a['af_mm'],a['height_mm']),(5.5,2.4));self.assertEqual(a['source']['sha256'],TABLES['ISO4032-M3']['sha256'])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.csv';p.write_text(iso.read_text()+'\n')
            with self.assertRaisesRegex(ValueError,'hash mismatch'):standard_example('ISO4032-M3',source_table_path=p,handedness='RH',phase_rad=0)
        if os.environ.get('NUT_SQUARE_TABLE'):
            b=standard_example('DIN562-M3',source_table_path=os.environ['NUT_SQUARE_TABLE'],handedness='RH',phase_rad=0)
            self.assertEqual((b['af_mm'],b['height_mm']),(5.5,1.8));self.assertEqual(b['source']['sha256'],TABLES['DIN562-M3']['sha256'])
    def test_thin_hex_pinned_example_and_distinct_finite_caps(self):
        table=ROOT/'custom/upstream/fasteners-wb-fddd07a/FsData/iso4035def.csv'
        regular=nut_rows(spec(phase=0),name='regular-comparison')
        for hand in ['RH','LH']:
            thin=standard_example('ISO4035-M3',source_table_path=table,handedness=hand,phase_rad=0)
            self.assertEqual((thin['af_mm'],thin['height_mm'],thin['thread']['pitch_mm']),(5.5,1.8,.5))
            bundle=nut_rows(thin,name='thin-'+hand)
            self.assert_field(bundle,[2,0,1.79],True)
            self.assert_field(bundle,[2,0,1.81],False)
            self.assert_field(regular,[2,0,1.81],True)
            for theta in [.17,1.4,3.8]:
                r=boundary_radius_mm(thin['thread'],theta,.63)
                for delta in [-.002,.002]:
                    self.assert_field(bundle,[(r+delta)*math.cos(theta),(r+delta)*math.sin(theta),.63],delta>0)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'wrong.csv';p.write_text(table.read_text()+'\n')
            with self.assertRaisesRegex(ValueError,'hash mismatch'):
                standard_example('ISO4035-M3',source_table_path=p,handedness='RH',phase_rad=0)

    def test_refusals_and_no_mutation(self):
        kwargs=dict(profile='hex',size='M3',pitch_mm=.5,af_mm=5.5,height_mm=2.4,phase_rad=0,units='mm',handedness='RH')
        for change in [dict(profile='circle'),dict(af_mm=3),dict(af_mm=True),dict(af_mm=float('nan')),dict(height_mm=0),dict(phase_rad=float('inf')),dict(units='cm'),dict(handedness='right'),dict(pitch_mm=.4)]:
            with self.assertRaises(ValueError):nut_spec(**dict(kwargs,**change))
        s=spec();before=copy.deepcopy(s);nut_rows(s,name='unmutated');self.assertEqual(s,before)
        s['thread']['gender']='external'
        with self.assertRaises(ValueError):nut_rows(s,name='wrong-gender')
    def test_supported_schema_fields_and_units(self):
        b=nut_rows(spec(),name='schema')
        for cls,records in b['rows'].items():
            paths=list(ROOT.parent.glob('*/objects/*/'+cls+'.py'))
            if cls in ('MatrixDefinition','MatrixEquationDefinition'):paths=[ROOT.parent.parent/'matrices'/('matrix_definition.py' if cls=='MatrixDefinition' else 'matrix_equation_definition.py')]
            tree=ast.parse(paths[0].read_text());ctor=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__init__');fields={a.arg for a in ctor.args.args}-{'self','manager'}
            for row in records:self.assertFalse(set(row)-fields,(cls,set(row)-fields))
        self.assertEqual(b['shape_units'],'cm');self.assertEqual(b['mm_per_shape_unit'],10)
        self.assertEqual(b['rows']['MathShapeDefinition'][0]['primitive_kind'],'cylinder')
        self.assertEqual(b['rows']['AnchoredOffset'][0]['op'],'intersect')
        self.assertFalse(b['workbench_geometry_equivalence']);self.assertFalse(b['standard_certified'])


if __name__=='__main__':unittest.main()
