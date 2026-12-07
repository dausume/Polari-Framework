"""Synthetic package contracts; native geometry validation is separate evidence."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from .source_frame import build, SOURCE_SHA, SUPPORT_DEFINITIONS


def fixture(root):
    def write(name,data):
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        return {'path':name,'sha256':hashlib.sha256(data).hexdigest()}
    assets=[];beams=[];supports=[]
    for i in range(19):
        beam=i<15;pd=([2452807,2452808,2452809,2452810][i%4] if i<13 else 2452808) if beam else sorted(SUPPORT_DEFINITIONS)[i-15]
        key='22725/20500/'+str(20317+i) if beam else '22726/'+str(i)
        stage=('early-frame' if i<13 else 'late-stationary-upper-brace') if beam else 'gantry-support-before-upper-braces'
        manual='B' if i>=13 else 'E'
        ident='pd'+str(pd)+'-occ'+key.replace('/','-')
        mesh=write('meshes/'+ident+'.stl',b'synthetic unit-test mesh bytes '+str(i).encode())
        mesh.update(units='mm',coordinates='whole-printer source frame; object global placement already applied')
        assets.append(dict(id=ident,kind='beam' if beam else 'printed-support',source_product_definition=pd,source_occurrence_key=key,source_label='synthetic-'+str(pd),source_object_name='Object'+str(i),assembly_stage=stage,manual_designation=manual if beam else None,valid=True,physical_occurrence_quantity=1,solid_count=3 if i==18 else 1,mesh=mesh,source_placement_global={'translation_mm':[i,0,0],'quaternion_xyzw':[0,0,0,1]},bounds_global_mm=[i,0,0,i+1,1,1]))
        if beam:beams.append(dict(scope='stationary-frame',source_label='synthetic-'+str(pd),source_occurrence_key=key,source_product_definition=pd,assembly_stage=stage,manual_designation=manual))
        else:supports.append(dict(step_product_definition=pd,occurrence_key=key,label_path=['synthetic-'+str(pd)]))
    inv=dict(schema='polari.stationary-frame-source-inventory.v1',source_step_sha256=SOURCE_SHA,length_unit='mm',beam_reconciliation=write('provenance/beams.json',json.dumps({'beams':beams}).encode()),support_selection=write('provenance/supports.json',json.dumps(supports).encode()),assets=assets)
    (root/'INVENTORY.json').write_text(json.dumps(inv));return inv


class FrameSourceTests(unittest.TestCase):
    def test_quantities_stages_identities_and_shared_source_variants(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fixture(root);r=build(root)
            self.assertEqual(r['physical_part_count'],19)
            self.assertEqual(r['variant_definition_count'],8)
            self.assertEqual(r['stage_counts'],{'early-frame':13,'late-stationary-upper-brace':2,'gantry-support-before-upper-braces':4})
            self.assertEqual(sum(b['solid_count_geometry_metadata_only'] for b in r['geometry_bindings']),21)
            self.assertEqual(sum(i['quantity'] for i in r['rows']['MechPartInstance']),19)
            self.assertEqual(sum(m['quantity'] for m in json.loads(r['rows']['CompositionNode'][0]['members_json'])),19)
            for i in r['rows']['MechPartInstance']:
                self.assertEqual(json.loads(i['placement_json'])['origin'],[0,0,0])
                self.assertEqual(json.loads(i['placement_json'])['rotation'],[1,0,0,0])
            self.assertEqual(r['geometry_bindings'][5]['source_placement_global']['translation_mm'],[5,0,0])
            self.assertNotIn('MechJoint',r['rows']);self.assertNotIn('MathShapeDefinition',r['rows'])
            self.assertEqual(r['rows']['MechAssembly'][0]['ground_instance'],'')

    def test_hash_path_pose_identity_and_stage_refusals(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);inv=fixture(root)
            changes=[lambda a:a['assets'].pop(),
                     lambda a:a['assets'][0]['mesh'].update(sha256='0'*64),
                     lambda a:a['assets'][0]['mesh'].update(path='../escape.stl'),
                     lambda a:a['assets'][0]['mesh'].update(units='cm'),
                     lambda a:a['assets'][0].update(assembly_stage='late-stationary-upper-brace'),
                     lambda a:a['assets'][0].update(source_product_definition=999),
                     lambda a:a['assets'][0]['source_placement_global'].update(quaternion_xyzw=[0,0,0,2]),
                     lambda a:a['assets'][0].update(physical_occurrence_quantity=3)]
            for change in changes:
                bad=copy.deepcopy(inv);change(bad);(root/'INVENTORY.json').write_text(json.dumps(bad))
                with self.assertRaises(ValueError):build(root)

    def test_actual_canonical_schema_and_relocation(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'original';root.mkdir();fixture(root);relocated=Path(d)/'relocated';shutil.copytree(root,relocated);shutil.rmtree(root)
            result=build(relocated);modules=Path(__file__).resolve().parents[3]
            for cls,records in result['rows'].items():
                files=list(modules.glob('*/objects/*/'+cls+'.py'));self.assertEqual(len(files),1,cls)
                tree=ast.parse(files[0].read_text());ctor=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__init__')
                fields={a.arg for a in ctor.args.args}-{'self','manager'}
                for row in records:self.assertFalse(set(row)-fields,(cls,set(row)-fields))
            for b in result['geometry_bindings']:self.assertTrue((relocated/b['mesh']['path']).is_file())


if __name__=='__main__':unittest.main()
