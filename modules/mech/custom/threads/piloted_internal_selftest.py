import copy
import math
import unittest
from .metric_basic import thread_spec, shape_rows, manager_from_rows
from .piloted_internal import piloted_internal_rows, boundary_radius_mm


def spec(hand='RH', gender='internal'):
    return thread_spec('M3', pitch_mm=.5, length_mm=3, gender=gender,
                       handedness=hand, units='mm')


def bundle(s=None, diameter=2.55, **changes):
    options=dict(name='pilot-test', pilot_diameter_mm=diameter,
                 pilot_source={'basis':'test fixture', 'citation':'piloted_internal_selftest.py'},
                 outer_radius_mm=2., units='mm')
    options.update(changes)
    return piloted_internal_rows(s or spec(), **options)


def evaluate(b, radius_mm, z_mm, theta=0):
    from mathshapes.custom.shape_anchor import evaluate_offset
    from matrices.matrix_equation_executor import evaluate_equation
    mgr=manager_from_rows(b['rows'])
    point=[radius_mm*math.cos(theta)/10,radius_mm*math.sin(theta)/10,z_mm/10]
    result=evaluate_offset(mgr,b['offset_ref'],*point)
    if not result['ok']:raise AssertionError(result)
    value=float(evaluate_equation(mgr.objectTables['MatrixEquationDefinition'][b['field_ref']],
                                 {'p':point+[1.]},manager=mgr))
    if abs(value-result['result'])>1e-10:raise AssertionError('matrix/Python field mismatch')
    return result['insideResult']


class PilotedTests(unittest.TestCase):
    def test_removes_internal_crest_preserves_flank_and_minor_noop(self):
        s=spec();basic=shape_rows(s,name='plain',outer_radius_mm=2);p=bundle(s)
        # Basic minor radius1.229367 at half pitch; pilot1.275 removes this crest band.
        self.assertTrue(evaluate(basic,1.25,.25));self.assertFalse(evaluate(p,1.25,.25))
        self.assertTrue(evaluate(p,1.28,.25))
        # At z=.1 the flank is radius1.38092 >pilot; geometry stays unchanged.
        for r in (1.36,1.4):self.assertEqual(evaluate(basic,r,.1),evaluate(p,r,.1))
        for d in (2.3,s['basic_minor_diameter_mm']):
            noop=bundle(s,d);self.assertTrue(noop['pilot']['is_noop'])
            for r,z in [(1.25,.25),(1.28,.25),(1.36,.1),(1.4,.1)]:
                self.assertEqual(evaluate(basic,r,z),evaluate(noop,r,z))

    def test_real_matrix_fields_hands_and_cm_scaling(self):
        count=0
        for hand in ('RH','LH'):
            s=spec(hand);b=bundle(s)
            self.assertEqual(b['shape_units'],'cm')
            self.assertEqual(b['mm_per_shape_unit'],10)
            for i in range(17):
                theta=i*math.pi/4;z=.7+i*.013
                radius=boundary_radius_mm(s,pilot_diameter_mm=2.55,theta_rad=theta,z_mm=z,units='mm')
                for delta in (-.002,.002):
                    self.assertEqual(evaluate(b,radius+delta,z,theta),delta>0);count+=1
            self.assertFalse(evaluate(b,1.4,-.01));self.assertFalse(evaluate(b,1.4,3.01))
        self.assertEqual(count,68)
        # Same reflected phase should give same radius for opposite hands.
        for theta in (.3,1.2,2.8):
            self.assertAlmostEqual(boundary_radius_mm(spec('RH'),pilot_diameter_mm=2.55,theta_rad=theta,z_mm=.73,units='mm'),
                                   boundary_radius_mm(spec('LH'),pilot_diameter_mm=2.55,theta_rad=-theta,z_mm=.73,units='mm'))

    def test_no_mutation_and_actual_schema(self):
        import ast
        from .metric_basic import ROOT
        s=spec();before=copy.deepcopy(s);basic=shape_rows(s,name='same',outer_radius_mm=2)
        b=bundle(s,name='same');self.assertEqual(s,before)
        self.assertEqual(shape_rows(s,name='same',outer_radius_mm=2),basic)
        for cls,records in b['rows'].items():
            paths=list(ROOT.parent.glob('*/objects/*/'+cls+'.py'))
            if cls in ('MatrixDefinition','MatrixEquationDefinition'):
                paths=[ROOT.parent.parent/'matrices'/('matrix_definition.py' if cls=='MatrixDefinition' else 'matrix_equation_definition.py')]
            tree=ast.parse(paths[0].read_text());ctor=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__init__')
            fields={a.arg for a in ctor.args.args}-{'self','manager'}
            for row in records:self.assertFalse(set(row)-fields)
        self.assertFalse(b['fit_certified'])

    def test_refusals(self):
        for d in (0,-1,3,3.1,True,float('inf'),float('nan')):
            with self.subTest(d=d),self.assertRaises(ValueError):bundle(diameter=d)
        for changes in ({'units':'cm'},{'pilot_source':{}},{'outer_radius_mm':1.5}):
            with self.assertRaises(ValueError):bundle(**changes)
        with self.assertRaises(ValueError):bundle(spec(gender='external'))


if __name__=='__main__':unittest.main()
