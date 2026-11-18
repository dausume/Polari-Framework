import ast
import copy
import json
from pathlib import Path
import unittest
from .makerbeam_field import field_rows,manager_from_rows,_rect,_circle


def evaluate(bundle,point_mm):
    from mathshapes.custom.shape_anchor import evaluate_offset
    from matrices.matrix_equation_executor import evaluate_equation
    manager=manager_from_rows(bundle['rows']);p=[v/10 for v in point_mm]
    result=evaluate_offset(manager,bundle['offset_ref'],*p)
    if not result['ok']:raise AssertionError(result)
    row=manager.objectTables['MatrixEquationDefinition'][bundle['field_ref']]
    matrix=float(evaluate_equation(row,{'p':p+[1]},manager=manager))
    if abs(matrix-result['result'])>1e-10:raise AssertionError('Python/matrix mismatch')
    return result['insideResult']


class MakerbeamFieldTests(unittest.TestCase):
    def test_material_voids_squarecore_and_finite_lengths(self):
        points=[((0,0),False),((1.26,0),False),((1.29,0),True),((2.49,.4),True),((2.51,.4),False),((0,7.4),False),((1.6,7),True),((1.6,6),False),((7.49,7.49),False),((7.4,7.4),True)]
        for sx in (-1,1):
            for sy in (-1,1):points += [((sx*5.175,sy*5.175),False),((sx*6.465,sy*5.175),True)]
        for length in (80,100,200):
            b=field_rows(length,name='field-'+str(length),units='mm')
            self.assertEqual(b['shape_units'],'cm')
            for (x,y),inside in points:self.assertEqual(evaluate(b,[x,y,length/2]),inside,(length,x,y))
            for z,inside in [(-.01,False),(.01,True),(length-.01,True),(length+.01,False)]:self.assertEqual(evaluate(b,[2.49,.4,z]),inside)

    def test_negative_controls_detect_missing_bores_and_roundcore(self):
        from mathshapes.custom.shape_anchor import offset_field
        b=field_rows(80,name='negative-control',units='mm');row=b['rows']['AnchoredOffset'][0]
        def inside(modified,point):
            built=offset_field(manager_from_rows(modified['rows']),modified['offset_ref']);return built['composed'](*[v/10 for v in point])<0
        for key,point in [('cornerRadius',[5.275,5.175,40]),('centerRadius',[.1,0,40])]:
            bad=copy.deepcopy(b);off=bad['rows']['AnchoredOffset'][0];p=json.loads(off['parameters_json']);p[key]=0;off['parameters_json']=json.dumps(p)
            self.assertFalse(inside(b,point));self.assertTrue(inside(bad,point))
        bad=copy.deepcopy(b);off=bad['rows']['AnchoredOffset'][0];e=json.loads(off['surface_eq_json']);e['expr']=e['expr'].replace(_rect('u','v','0','0','core/2','core/2'),_circle('u','v','0','0','core/2'),1);off['surface_eq_json']=json.dumps(e)
        self.assertTrue(inside(b,[2.49,.4,40]));self.assertFalse(inside(bad,[2.49,.4,40]))

    def test_actual_schema_and_source_identity(self):
        b=field_rows(100,name='schema-field',units='mm');modules=Path(__file__).resolve().parents[3]
        for cls,records in b['rows'].items():
            paths=list(modules.glob('*/objects/*/'+cls+'.py'))
            if cls in ('MatrixDefinition','MatrixEquationDefinition'):paths=[modules.parent/'matrices'/('matrix_definition.py' if cls=='MatrixDefinition' else 'matrix_equation_definition.py')]
            tree=ast.parse(paths[0].read_text());ctor=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__init__');fields={a.arg for a in ctor.args.args}-{'self','manager'}
            for r in records:self.assertFalse(set(r)-fields)
        self.assertEqual(b['profile_spec']['bores'][1]['center_xy_mm'],[-5.175,-5.175])
        self.assertFalse(b['fit_certified']);self.assertIn('Voron',b['representation'])

    def test_refuses_bad_length_units_name(self):
        for length in [0,-1,True,float('nan'),float('inf')]:
            with self.assertRaises(ValueError):field_rows(length,name='bad',units='mm')
        with self.assertRaises(ValueError):field_rows(80,name='bad',units='cm')
        with self.assertRaises(ValueError):field_rows(80,name='',units='mm')


if __name__=='__main__':unittest.main()
