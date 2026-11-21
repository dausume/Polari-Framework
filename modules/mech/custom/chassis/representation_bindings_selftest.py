import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from .representation_bindings import bind
from mech.custom.threads.metric_basic import shape_rows, thread_spec

I=[[1.,0,0,0],[0,1.,0,0],[0,0,1.,0],[0,0,0,1.]]


def fixture(root):
    b=shape_rows(thread_spec('M3', pitch_mm=.5, length_mm=8, gender='external', handedness='RH', units='mm'), name='test-beam');p=root/'field.json';p.write_text(json.dumps(b))
    rows={'MechPartVariant':[{'name':'beam'}],'PartComponentDefinition':[{'name':'component','shape_ref':'','shape_units':'mm'}],
          'MechPartInstance':[{'name':'installed','variant_ref':'beam','component_ref':'component','placement_json':json.dumps({'origin':[0,0,0],'rotation':[1,0,0,0]})}]}
    rep={'id':'field','variant_ref':'beam','component_ref':'component','kind':'composed-field','units':'cm',
         'asset':{'path':'field.json','sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'format':'JSON'},
         'final_field_ref':b['field_ref'],'offset_ref':b['offset_ref'],
         'frame':{'coordinates':'component-local','transform_policy':'scale-then-rigid','to_component':copy.deepcopy(I),'basis':'test fixture'},
         'qualification':{'geometry_model':'NopMakerbeamXL','coverage':'whole-part','status':'mathematical-reference','limits':['testfixture; nofit']}}
    return rows,rep,b


class BindingTests(unittest.TestCase):
    def test_final_field_units_and_no_canonical_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);rows,rep,b=fixture(root);before=copy.deepcopy(rows)
            result=bind(rows,variant_ref='beam',component_ref='component',representations=[rep],package_dir=root)
            self.assertEqual(result['representations'][0]['field_binding']['final_field_ref'],b['field_ref'])
            self.assertEqual(result['representations'][0]['unit_scale_to_component'],10)
            self.assertEqual(rows,before);self.assertFalse(result['interchangeability_assessed'])
            wrong=copy.deepcopy(rows);wrong['MechPartInstance'][0]['variant_ref']='different'
            with self.assertRaises(ValueError):bind(wrong,variant_ref='beam',component_ref='component',representations=[rep],package_dir=root)
            self.assertFalse(result['representations'][0]['automatic_substitution_allowed'])

    def test_wrong_blank_field_or_tampered_equation_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);rows,rep,b=fixture(root)
            rep['final_field_ref']=b['rows']['MathShapeDefinition'][0]['name']+'--field'
            with self.assertRaises(ValueError):bind(rows,variant_ref='beam',component_ref='component',representations=[rep],package_dir=root)
            rows,rep,b=fixture(root)
            eq=next(r for r in b['rows']['MatrixEquationDefinition'] if r['name']==b['field_ref']);eq['operation_json']='{"kind":"expr","expr":"F"}'
            p=root/'field.json';p.write_text(json.dumps(b));rep['asset']['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):bind(rows,variant_ref='beam',component_ref='component',representations=[rep],package_dir=root)
            rows,rep,b=fixture(root);rows['PartComponentDefinition'][0]['shape_ref']=b['rows']['MathShapeDefinition'][0]['name']
            with self.assertRaises(ValueError):bind(rows,variant_ref='beam',component_ref='component',representations=[rep],package_dir=root)

    def test_hash_frame_units_and_variant_refusals(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);rows,rep,_=fixture(root)
            mutations=[lambda r:r.update(variant_ref='other'),lambda r:r.update(units='inch'),lambda r:r.update(units='mm'),
                       lambda r:r['asset'].update(sha256='0'*64),lambda r:r['asset'].update(path='../escape'),
                       lambda r:r['frame'].update(coordinates='unspecified'),lambda r:r['frame']['to_component'][0].__setitem__(0,2),
                       lambda r:r['frame']['to_component'][0].__setitem__(3,float('nan')),lambda r:r.update(equivalent_to='native')]
            for mutate in mutations:
                bad=copy.deepcopy(rep);mutate(bad)
                with self.assertRaises(ValueError):bind(rows,variant_ref='beam',component_ref='component',representations=[bad],package_dir=root)

    def test_native_and_instance_scoped_world_mesh(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);rows,rep,_=fixture(root)
            native=root/'test.FCStd'
            with zipfile.ZipFile(native,'w') as z:z.writestr('Document.xml','<Document><Objects><Object name="Final" type="Part::Cut"/></Objects></Document>')
            n=copy.deepcopy(rep);n.update(id='native',kind='native-cad',units='mm',object_ref='Final',asset={'path':'test.FCStd','sha256':hashlib.sha256(native.read_bytes()).hexdigest(),'format':'FreeCAD'})
            mesh=root/'world.stl';mesh.write_bytes(b'test mesh metadata only')
            m=copy.deepcopy(n);m.update(id='mesh',kind='mesh',instance_ref='installed',asset={'path':'world.stl','sha256':hashlib.sha256(mesh.read_bytes()).hexdigest(),'format':'STL'},frame={'coordinates':'world','transform_policy':'world-mesh-identity','to_component':None,'basis':'test fixture'})
            result=bind(rows,variant_ref='beam',component_ref='component',representations=[rep,n,m],package_dir=root)
            self.assertEqual(len(result['representations']),3)
            n['object_ref']='Missing'
            with self.assertRaises(ValueError):bind(rows,variant_ref='beam',component_ref='component',representations=[n],package_dir=root)
            rows['MechPartInstance'][0]['placement_json']='{"origin":[1,0,0],"rotation":[1,0,0,0]}'
            with self.assertRaises(ValueError):bind(rows,variant_ref='beam',component_ref='component',representations=[m],package_dir=root)


if __name__=='__main__':unittest.main()
