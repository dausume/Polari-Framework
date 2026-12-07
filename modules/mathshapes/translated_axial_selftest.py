"""Translated axial primitive fields agree with geometry on all three axes."""
import json
import unittest
from types import SimpleNamespace
from mathshapes.custom.shape_geometry import cone_quadric_matrix,radius_at_z,quadric_value
from mathshapes.custom.shape_analysis import evaluate_point
from mathshapes.custom.shape_equations import field_value,shape_equation_rows
from matrices.matrix_equation_executor import evaluate_equation


class TranslatedAxialTests(unittest.TestCase):
    def test_translated_cylinders_and_frusta_all_axes(self):
        for axis_index,axis in enumerate('xyz'):
            perpendicular=next(i for i in range(3) if i!=axis_index)
            for kind in ['cylinder','frustum']:
                center=[1.3,-2.1,3.7];h=2;rb=.6;rt=.6 if kind=='cylinder' else .2
                params=dict(center=center,axis=axis,height=h)
                params.update(dict(radius=rb) if kind=='cylinder' else dict(base_radius=rb,top_radius=rt))
                row=SimpleNamespace(name='translated',family='primitive',primitive_kind=kind,parameters_json=json.dumps(params))
                manager=SimpleNamespace(objectTables={'MathShapeDefinition':{'translated':row}})
                emitted=shape_equation_rows(manager,'translated');self.assertTrue(emitted['ok'])
                for name,key in [('MatrixDefinition','matrixRows'),('MatrixEquationDefinition','equationRows')]:
                    manager.objectTables[name]={r['name']:SimpleNamespace(**r) for r in emitted[key]}
                eq=manager.objectTables['MatrixEquationDefinition'][emitted['equationRefs']['field']]
                for axial_fraction in [.1,.5,.9]:
                    radius=rb+(rt-rb)*axial_fraction
                    for radial_factor,expected in [(.5,True),(1.5,False)]:
                        p=list(center);p[axis_index]+=h*(axial_fraction-.5);p[perpendicular]+=radius*radial_factor
                        with self.subTest(axis=axis,kind=kind,point=p):
                            self.assertEqual(evaluate_point(manager,'translated',*p)['inside'],expected)
                            self.assertEqual(field_value(manager,'translated',*p)['value']<0,expected)
                            self.assertEqual(float(evaluate_equation(eq,{'p':p+[1]},manager=manager))<0,expected)
                outside=list(center);outside[axis_index]+=h
                self.assertGreater(field_value(manager,'translated',*outside)['value'],0)

    def test_radius_inverse_completes_translated_squares(self):
        for index,axis in enumerate('xyz'):
            center=[1.3,-2.1,3.7];Q=cone_quadric_matrix(.6,.2,2,axis=axis,center=center)
            for fraction in [0,.25,.5,.75,1]:
                along=center[index]-1+2*fraction
                self.assertAlmostEqual(radius_at_z(Q,axis,along),.6-.4*fraction,places=10)

    def test_centered_coefficients_remain_unchanged(self):
        Q=cone_quadric_matrix(2,2,4,axis='z',center=[0,0,0])
        self.assertEqual(Q,[[1,0,0,0],[0,1,0,0],[0,0,0,0],[0,0,0,-4]])
        self.assertEqual(quadric_value(Q,2,0,1),0)


if __name__=='__main__':unittest.main()
