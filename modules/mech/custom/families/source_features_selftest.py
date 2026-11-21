"""Executable MathShapes/Matrix feature patterns and parameter change controls."""
import copy
import unittest
from .source_features import build,DEFAULTS,normalize
from ..threads.metric_basic import manager_from_rows
from mathshapes.custom.shape_analysis import evaluate_point
from matrices.matrix_equation_executor import evaluate_equation


def inside(definition,point):
    bundle=definition['math_bundle'];manager=manager_from_rows(bundle['rows']);p=[v/10 for v in point]
    result=evaluate_point(manager,bundle['shape_ref'],*p)
    if not result.get('ok'):raise AssertionError(result)
    eq=manager.objectTables['MatrixEquationDefinition'][bundle['field_ref']]
    matrix=float(evaluate_equation(eq,{'p':p+[1]},manager=manager))
    if (matrix<0)!=result['inside']:raise AssertionError('Matrix/MathShapes material classification disagrees')
    return result['inside']


class SourceFeatureTests(unittest.TestCase):
    def test_rail_bores_counterbores_and_entries(self):
        d=build('mgn7-rail-mount-pattern',DEFAULTS['mgn7-rail-mount-pattern'])
        self.assertEqual(len(d['features']),10);self.assertEqual(d['features'][-1]['origin_mm'],[0,-2.4,140])
        for point,expected in [([0,1,5],False),([1.5,1,5],False),([1.5,-1,5],True),([2.2,2.35,5],False),([2.2,2.1,5],True),([0,0,10],True)]:
            self.assertEqual(inside(d,point),expected,point)
        self.assertEqual(d['coverage']['kind'],'partial-envelope-and-feature-pattern')
        self.assertFalse(d['coverage']['source_equivalence'])

    def test_spacer_wings_bevels_bores_and_entries(self):
        d=build('drag-chain-spacer',DEFAULTS['drag-chain-spacer'])
        for point,expected in [([-1,7.5,6],False),([-1,-1.5,6],True),([7.8,7.5,.1],False),([7.8,7.5,1],True),([3,-1,.2],False),([3,-1,2],True),([4,3.5,6],False),([.1,3.5,7.9],False),([1,3.5,7.9],True)]:
            self.assertEqual(inside(d,point),expected,point)
        self.assertTrue(d['math_bundle']['rows']['MatrixEquationDefinition'])
        self.assertFalse(any(r.get('primitive_kind')=='polygon' for r in d['math_bundle']['rows']['MathShapeDefinition']))

    def test_parameter_edit_moves_hole_keeps_feature_identity(self):
        p=copy.deepcopy(DEFAULTS['drag-chain-spacer']);before=build('drag-chain-spacer',p)
        p['hole_y_mm'][0]=6;after=build('drag-chain-spacer',p)
        self.assertEqual(before['features'][0]['id'],after['features'][0]['id'])
        self.assertFalse(inside(before,[4,3.5,6]));self.assertTrue(inside(after,[4,3.5,6]))
        self.assertTrue(inside(before,[4,6,6]));self.assertFalse(inside(after,[4,6,6]))
        self.assertNotEqual(before['math_bundle']['field_ref'],after['math_bundle']['field_ref'])

    def test_invalid_patterns_and_geometry(self):
        for family,changes in [('mgn7-rail-mount-pattern',[dict(hole_count=1.5),dict(hole_count=33),dict(first_hole_mm=1),dict(pitch_mm=2),dict(shoulder_y_mm=2.3),dict(through_radius_mm=3)]),
                               ('drag-chain-spacer',[dict(hole_y_mm=[3.5,4]),dict(hole_y_mm=[]),dict(hole_z_mm=1),dict(height_mm=2),dict(wing_mm=8),dict(front_bevel_mm=True)])]:
            for change in changes:
                with self.subTest(family=family,change=change),self.assertRaises(ValueError):normalize(family,dict(DEFAULTS[family],**change))


if __name__=='__main__':unittest.main()
