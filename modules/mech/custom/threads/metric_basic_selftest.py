"""Offline tests of profile geometry, actual fields, schemas and refusals."""
import ast
import copy
import json
import math
from pathlib import Path
import unittest
from .metric_basic import *


def spec(size='M3',gender='external',hand='RH'):
    return thread_spec(size,pitch_mm=SIZES[size][1],length_mm=3,gender=gender,handedness=hand,units='mm')

class ThreadTests(unittest.TestCase):
    def test_dimensions_against_supplier_table(self):
        # Independently printed rounded values on supplier sheet, rows P=.4/.5.
        for size,h,depth in [('M2',.346410,.216506),('M3',.433013,.270633)]:
            s=spec(size);self.assertAlmostEqual(s['H_mm'],h,places=6)
            self.assertAlmostEqual(s['radial_basic_depth_mm'],depth,places=6)
            p=s['pitch_mm'];r=s['diameter_mm']/2
            self.assertAlmostEqual(boundary_radius_mm(s,0,0),r)
            self.assertAlmostEqual(boundary_radius_mm(s,0,p/16),r)
            self.assertAlmostEqual(boundary_radius_mm(s,0,3*p/8),r-s['radial_basic_depth_mm'])
            self.assertAlmostEqual(boundary_radius_mm(s,0,p/2),r-s['radial_basic_depth_mm'])
            slope=(boundary_radius_mm(s,0,p/8)-boundary_radius_mm(s,0,p/4))/(p/8)
            self.assertAlmostEqual(slope,math.sqrt(3))

    def test_real_fields_and_matrix_rows_two_turns(self):
        from mathshapes.custom.shape_anchor import evaluate_offset
        from matrices.matrix_equation_executor import evaluate_equation
        for size in SIZES:
            for hand in ('RH','LH'):
                for gender in ('external','internal'):
                    s=spec(size,gender,hand);bundle=shape_rows(s,name=f'{size}-{hand}-{gender}',**({'outer_radius_mm':2} if gender=='internal' else {}))
                    mgr=manager_from_rows(bundle['rows']);field=mgr.objectTables['MatrixEquationDefinition'][bundle['field_ref']]
                    # Two rotations and independent axial points exercise sloped flanks,
                    # plateaus, atan2 wrap and RH/LH phase, away from end clipping.
                    for i in range(17):
                        theta=i*math.pi/4;z=.7+i*.013
                        rad=boundary_radius_mm(s,theta,z)
                        for delta in (-.002,.002):
                            point=[(rad+delta)*math.cos(theta)/10,(rad+delta)*math.sin(theta)/10,z/10]
                            result=evaluate_offset(mgr,bundle['offset_ref'],*point)
                            self.assertTrue(result['ok'],result)
                            expected=(delta<0) if gender=='external' else (delta>0)
                            self.assertEqual(result['insideResult'],expected)
                            via=float(evaluate_equation(field,{'p':point+[1.]},manager=mgr))
                            self.assertAlmostEqual(via,result['result'],places=11)
                    for z in [-.01,.31]:
                        outside=evaluate_offset(mgr,bundle['offset_ref'],.01,0,z)
                        self.assertFalse(outside['insideResult'])

    def test_helix_kinematics_and_phase(self):
        for hand,sign in [('RH',1),('LH',-1)]:
            a=spec(hand=hand);b=spec(gender='internal',hand=hand)
            for theta in [-4*math.pi,-math.pi,2*math.pi,4*math.pi]:
                result=engagement_kinematics(a,b,theta,units='rad')
                dz=sign*.5*theta/(2*math.pi)
                self.assertAlmostEqual(result['axial_advance_mm'],dz)
                self.assertFalse(result['fit_certified'])
                self.assertAlmostEqual(boundary_radius_mm(a,theta,.2+dz),boundary_radius_mm(a,0,.2))

    def test_refusals(self):
        base=dict(size='M3',pitch_mm=.5,length_mm=3,gender='external',handedness='RH',units='mm')
        for changes in [dict(pitch_mm=.4),dict(units='cm'),dict(units='inch'),dict(handedness='right'),dict(fit_class='6g'),dict(length_mm=True),dict(length_mm=0),dict(length_mm=float('nan')),dict(pitch_mm=float('inf'))]:
            kwargs=dict(base);kwargs.update(changes)
            with self.subTest(changes=changes),self.assertRaises(ValueError):thread_spec(**kwargs)
        a,b=spec(),spec(gender='internal')
        for change in [dict(handedness='LH'),dict(pitch_mm=.4),dict(units='cm'),dict(starts=2),dict(profile='rectangular')]:
            bad=dict(b);bad.update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):engagement_kinematics(a,bad,1,units='rad')
        with self.assertRaises(ValueError):engagement_kinematics(a,b,360,units='deg')
        with self.assertRaises(ValueError):engagement_kinematics(a,spec('M2',gender='internal'),1,units='rad')
        with self.assertRaises(ValueError):shape_rows(b,name='missing-envelope')
        with self.assertRaises(ValueError):shape_rows(b,name='thin-envelope',outer_radius_mm=1.5)

    def test_actual_schema_fields(self):
        bundle=shape_rows(spec(),name='schema-test');modules=ROOT.parent
        for cls,records in bundle['rows'].items():
            candidates=list(modules.glob('*/objects/*/'+cls+'.py'))
            if cls in ('MatrixDefinition','MatrixEquationDefinition'):
                candidates=[modules.parent/'matrices'/('matrix_definition.py' if cls=='MatrixDefinition' else 'matrix_equation_definition.py')]
            self.assertEqual(len(candidates),1,cls)
            tree=ast.parse(candidates[0].read_text())
            ctor=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__init__')
            fields={a.arg for a in ctor.args.args}-{'self','manager'}
            for r in records:self.assertFalse(set(r)-fields,(cls,set(r)-fields))
        self.assertEqual(bundle['shape_units'],'cm')
        self.assertEqual(bundle['rows']['AnchoredOffset'][0]['result_shape_ref'],'')

if __name__=='__main__':unittest.main()
