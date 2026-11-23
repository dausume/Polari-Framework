"""Parameter schemas, source identities and executable existing field rows."""
import copy
import math
import tempfile
import unittest
from pathlib import Path
from . import fasteners,extrusions
from ..threads.metric_basic import manager_from_rows
from mathshapes.custom.shape_anchor import evaluate_offset
from matrices.matrix_equation_executor import evaluate_equation


def evaluate(definition,point_mm):
    b=definition['math_bundle'];manager=manager_from_rows(b['rows']);p=[v/10 for v in point_mm]
    result=evaluate_offset(manager,b['offset_ref'],*p)
    if not result['ok']:raise AssertionError(result)
    row=manager.objectTables['MatrixEquationDefinition'][b['field_ref']]
    actual=float(evaluate_equation(row,{'p':p+[1]},manager=manager))
    if abs(actual-result['result'])>1e-10:raise AssertionError('Matrix and existing field disagree')
    return result['insideResult']


def examples():
    defaults={d['family_id']:d['default_parameters'] for d in fasteners.definitions()};items=[]
    for size,pitch in [('M2',.4),('M3',.5)]:
        for hand in ['RH','LH']:
            p=copy.deepcopy(defaults['metric-thread-segment']);p.update(size=size,pitch_mm=pitch,handedness=hand,length_mm=6 if size=='M2' else 10)
            items.append(fasteners.build('metric-thread-segment',p))
        p=copy.deepcopy(defaults['polygon-nut-basic']);p.update(size=size,standard='ISO4032')
        items.append(fasteners.build('polygon-nut-basic',p))
    for standard in ['ISO4035','DIN562']:
        p=copy.deepcopy(defaults['polygon-nut-basic']);p['standard']=standard
        items.append(fasteners.build('polygon-nut-basic',p))
    items.append(fasteners.build('iut-insert-basic',defaults['iut-insert-basic']))
    for length in [30,35]:
        p=copy.deepcopy(defaults['button-screw-basic-study']);p['length_mm']=length
        items.append(fasteners.build('button-screw-basic-study',p))
    for length in [80,100,200]:items.append(extrusions.build(extrusions.FAMILY,dict(length_mm=length,units='mm')))
    return items


class FamilyTests(unittest.TestCase):
    def test_actual_math_rows_all_examples(self):
        for d in examples():
            with self.subTest(family=d['family_id'],parameters=d['parameters']):
                b=d['math_bundle'];self.assertTrue(b['field_ref']);self.assertTrue(b['rows']['MatrixEquationDefinition'])
                self.assertFalse(d['qualification']['native_geometry_equivalence']);self.assertTrue(d['qualification']['blank_is_not_part'])
                family=d['family_id']
                if family=='metric-thread-segment':inside=[.5,0,1];outside=[3,0,1]
                elif family=='polygon-nut-basic':inside=[1.75 if d['parameters']['size']=='M2' else 2.5,0,.8];outside=[0,0,.8]
                elif family=='iut-insert-basic':inside=[2.3,0,3.9];outside=[0,0,2]
                elif family=='button-screw-basic-study':inside=[2.4,0,.2];outside=[0,0,1.5]
                else:inside=[2.49,.4,40];outside=[0,0,40]
                self.assertTrue(evaluate(d,inside));self.assertFalse(evaluate(d,outside))

    def test_nut_source_m2_and_m3_dimensions(self):
        default=fasteners.definitions()[1]['default_parameters']
        for size,af,height in [('M2',4,1.6),('M3',5.5,2.4)]:
            p=dict(default,size=size);d=fasteners.build('polygon-nut-basic',p)
            spec=d['math_bundle']['nut_spec'];self.assertEqual((spec['af_mm'],spec['height_mm']),(af,height))
            self.assertTrue(d['source_refs'][0]['sha256'])

    def test_invalid_parameters_and_source_rejected(self):
        d=fasteners.definitions()[0]
        for change in [dict(size='M4'),dict(pitch_mm=.5),dict(units='cm'),dict(length_mm=True),dict(length_mm=float('nan')),dict(extra='x')]:
            with self.subTest(change=change),self.assertRaises(ValueError):fasteners.build(d['family_id'],dict(d['default_parameters'],**change))
        for value in [0,True,float('inf'),10001]:
            with self.assertRaises(ValueError):extrusions.build(extrusions.FAMILY,dict(length_mm=value,units='mm'))
        with self.assertRaises(ValueError):extrusions.build('voron-1515',dict(length_mm=200,units='mm'))
        nut=fasteners.definitions()[1]
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'FsData';path.mkdir();(path/'iso4032def.csv').write_text('altered')
            with self.assertRaises(ValueError):fasteners.build(nut['family_id'],nut['default_parameters'],source_root=temp)

    def test_profile_identity_and_length_caps(self):
        a=extrusions.build(extrusions.FAMILY,dict(length_mm=80,units='mm'))
        b=extrusions.build(extrusions.FAMILY,dict(length_mm=200,units='mm'))
        self.assertNotEqual(a['math_bundle']['field_ref'],b['math_bundle']['field_ref'])
        self.assertFalse(evaluate(a,[2.49,.4,81]));self.assertTrue(evaluate(b,[2.49,.4,81]))
        self.assertEqual(a['math_bundle']['profile_spec']['bores'][1]['center_xy_mm'],[-5.175,-5.175])
        self.assertFalse(a['qualification']['voron_source_equivalence'])


if __name__=='__main__':unittest.main()
