"""Contract-only fixtures; actual native evidence is tested separately."""
import copy
import io
import json
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile
from .implementation_groups import evaluate_group,load_library,SCHEMA,SCOPE
from .parametric_parts import family_schemas,compile_recipe


class ImplementationGroupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.rows={'MechPartFamily':[{'name':'spacers'}], 'MechPartVariant':[{'name':'spacer-3-7-2','family_ref':'spacers'}],
                   'PartComponentDefinition':[{'name':'spacer-part','shape_units':'mm'}]}
        recipe=family_schemas()[0]['default'];compiled=compile_recipe(recipe)
        for role in ['source','derived']:
            tree=ET.Element('Document');objects=ET.SubElement(tree,'Objects');ET.SubElement(objects,'Object',name='Solid',type='Part::Cut')
            data=ET.SubElement(tree,'ObjectData');obj=ET.SubElement(data,'Object',name='Solid');props=ET.SubElement(obj,'Properties')
            if role=='derived':
                for k,v in {'GeometryRevision':compiled['revision'],'CompactRecipe':json.dumps(compiled['recipe']),'InterfacesJSON':json.dumps(compiled['interfaces'])}.items():
                    p=ET.SubElement(props,'Property',name=k);ET.SubElement(p,'String',value=v)
            with zipfile.ZipFile(self.root/(role+'.FCStd'),'w') as z:z.writestr('Document.xml',ET.tostring(tree))
        identity=[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
        common=dict(units='mm',coverage='whole-part',to_part=identity)
        self.group=dict(schema=SCHEMA,id='spacer-3-7-2',name='M3 spacer, 7 mm OD x 2 mm',family_ref='spacers',variant_ref='spacer-3-7-2',component_ref='spacer-part',catalog_scope='reference-fixture',
            implementations=[dict(id='manual',label='Reference',kind='source-cad',authorship='reference-fixture',asset=self.asset('source.FCStd',format='FreeCAD'),object_ref='Solid',**common),
                             dict(id='recipe',label='Function',kind='recipe',recipe=recipe,**common),
                             dict(id='cad',label='Regenerated',kind='derived-cad',asset=self.asset('derived.FCStd',format='FreeCAD'),object_ref='Solid',**common)],relations=[],comparisons=[])
        nodes={n['id']:n for n in self.evaluate()['implementations']}
        self.group['relations']=[dict(kind=kind,source=a,target=b,source_revision=nodes[a]['revision'],target_revision=nodes[b]['revision'],basis='Contract fixture') for kind,a,b in [('parameterized-from','manual','recipe'),('generated-from','recipe','cad')]]
        self.report=dict(schema='polari.native-comparison-record.v1',scope=SCOPE,left_revision=nodes['manual']['revision'],right_revision=nodes['cad']['revision'],result=dict(equivalent=True,physical_qualification=False,valid_single_solids=True,interfaces_equal=True,bounds_max_delta_mm=0,volume_delta_mm3=0,reference_minus_candidate_mm3=0,candidate_minus_reference_mm3=0,length_tolerance_mm=1e-6,volume_tolerance_mm3=1e-6))
        self.write_report()
        self.group['comparisons']=[dict(id='comparison',left='manual',right='cad',left_revision=nodes['manual']['revision'],right_revision=nodes['cad']['revision'],scope=SCOPE,evidence=self.asset('report.json'))]

    def tearDown(self):self.temp.cleanup()
    def asset(self,name,**kw):return dict(path=name,sha256=hashlib.sha256((self.root/name).read_bytes()).hexdigest(),**kw)
    def write_report(self):(self.root/'report.json').write_text(json.dumps(self.report))
    def evaluate(self):return evaluate_group(self.group,rows=self.rows,package_dir=self.root)
    def library(self):
        (self.root/'group.json').write_text(json.dumps(self.group))
        (self.root/'library.json').write_text(json.dumps(dict(schema='polari.part-implementation-library.v1',rows=self.rows,groups=[self.asset('group.json')])))

    def test_grouping_does_not_imply_equivalence(self):
        self.group['comparisons']=[]
        result=self.evaluate()
        self.assertTrue(all(c['status']=='unchecked' for c in result['comparison_summary']))
        self.assertEqual(result['reproductions'][0]['status'],'not-established')
        self.assertFalse(result['automatic_substitution_allowed'])

    def test_current_route_and_numeric_record(self):
        result=self.evaluate()
        self.assertEqual(result['reproductions'][0]['status'],'recorded-reproduction')
        self.assertEqual(result['comparison_summary'][0]['status'],'reported-equivalent')
        self.library();self.assertEqual(len(load_library(self.root)['groups']),1)

    def test_recipe_change_invalidates_reproduction_not_unchanged_cad_pair(self):
        self.group['implementations'][1]['recipe']['parameters']['thickness_mm']=3
        result=self.evaluate()
        self.assertTrue(all(r['status']=='stale' for r in result['relations']))
        self.assertEqual(result['comparison_summary'][0]['status'],'reported-equivalent')
        self.assertEqual(result['reproductions'][0]['status'],'not-established')

    def test_frame_change_stales_evidence(self):
        self.group['implementations'][0]['to_part']=copy.deepcopy(self.group['implementations'][0]['to_part'])
        self.group['implementations'][0]['to_part'][0][3]=1
        result=self.evaluate()
        self.assertEqual(result['comparison_summary'][0]['status'],'stale')
        self.assertEqual(result['reproductions'][0]['status'],'not-established')

    def test_repinned_recipe_frame_cannot_claim_reproduction(self):
        recipe=self.group['implementations'][1]
        recipe['to_part']=copy.deepcopy(recipe['to_part']);recipe['to_part'][0][3]=10
        changed=self.evaluate()
        nodes={n['id']:n for n in changed['implementations']}
        for edge in self.group['relations']:
            edge['source_revision']=nodes[edge['source']]['revision']
            edge['target_revision']=nodes[edge['target']]['revision']
        with self.assertRaises(ValueError):self.evaluate()

    def test_invalid_refs_hash_paths_and_route(self):
        baseline=copy.deepcopy(self.group)
        mutations=[lambda: self.group.update(variant_ref='missing'),
            lambda: self.group['implementations'][0]['asset'].update(path='../source.FCStd'),
            lambda: self.group['implementations'][0]['asset'].update(sha256='0'*64),
            lambda: self.group['relations'][0].update(target='manual'),
            lambda: self.group['comparisons'][0].update(right='recipe')]
        for mutate in mutations:
            self.group=copy.deepcopy(baseline);mutate()
            with self.assertRaises(ValueError):self.evaluate()

    def test_contradictory_result_rejected(self):
        self.report['result']['reference_minus_candidate_mm3']=5;self.write_report()
        self.group['comparisons'][0]['evidence']=self.asset('report.json')
        with self.assertRaises(ValueError):self.evaluate()

    def test_current_negative_report_blocks_older_pass(self):
        self.report['result'].update(equivalent=False,interfaces_equal=False);self.write_report()
        second=copy.deepcopy(self.group['comparisons'][0]);second.update(id='stricter',evidence=self.asset('report.json'))
        # Preserve the first positive record under its own pinned artifact.
        positive=copy.deepcopy(self.report);positive['result'].update(equivalent=True,interfaces_equal=True)
        (self.root/'positive.json').write_text(json.dumps(positive))
        self.group['comparisons'][0]['evidence']=self.asset('positive.json')
        self.group['comparisons'].append(second)
        self.assertEqual(self.evaluate()['reproductions'][0]['status'],'not-established')

    def test_real_read_only_api_and_asset_integrity(self):
        import falcon
        from falcon import testing
        from mech.implementation_api import PartImplementationsAPI
        from types import SimpleNamespace
        self.library();app=falcon.App();PartImplementationsAPI(polServer=SimpleNamespace(falconServer=app),manager=None)
        client=testing.TestClient(app)
        with patch.dict(os.environ,{'POLARI_PART_IMPLEMENTATIONS_DIR':str(self.root)}):
            response=client.simulate_get('/api/mech/implementations');self.assertEqual(response.status_code,200)
            node=response.json['groups'][0]['implementations'][0]
            response=client.simulate_get(node['download_url']);self.assertEqual(response.status_code,200)
            self.assertEqual(hashlib.sha256(response.content).hexdigest(),node['asset']['sha256'])
            (self.root/'source.FCStd').write_bytes(b'changed')
            self.assertEqual(client.simulate_get(node['download_url']).status_code,503)
        with patch.dict(os.environ,{'POLARI_PART_IMPLEMENTATIONS_DIR':''}):
            self.assertFalse(client.simulate_get('/api/mech/implementations').json['configured'])

    def solid_only(self):
        self.report['scope']='nominal-solid-only'
        self.report['result'].pop('interfaces_equal')
        self.report['result']['semantic_interfaces_checked']=False
        self.write_report()
        self.group['comparisons'][0].update(scope='nominal-solid-only',evidence=self.asset('report.json'))

    def test_solid_only_does_not_claim_interfaces(self):
        self.solid_only();result=self.evaluate()
        self.assertEqual(result['reproductions'][0]['status'],'recorded-solid-reproduction')
        self.assertEqual(result['comparison_summary'][0]['scope'],'nominal-solid-only')
        self.assertIn('interfaces not checked',result['reproductions'][0]['scope'])
        self.group['comparisons'][0]['scope']=SCOPE
        with self.assertRaises(ValueError):self.evaluate()

    def test_solid_only_rejects_semantic_claim_and_loosened_tolerance(self):
        self.solid_only()
        for change in [dict(interfaces_equal=True),dict(semantic_interfaces_checked=True),dict(volume_tolerance_mm3=1),dict(length_tolerance_mm=.01)]:
            report=copy.deepcopy(self.report);self.report['result'].update(change);self.write_report()
            self.group['comparisons'][0]['evidence']=self.asset('report.json')
            with self.assertRaises(ValueError):self.evaluate()
            self.report=report

    def test_solid_only_edit_or_frame_change_invalidates_reproduction(self):
        self.solid_only()
        self.group['implementations'][1]['recipe']['parameters']['thickness_mm']=3
        self.assertEqual(self.evaluate()['reproductions'][0]['status'],'not-established')
        self.group['implementations'][0]['to_part'][0][3]=1
        self.assertEqual(self.evaluate()['comparison_summary'][0]['status'],'stale')

    def test_unassigned_existing_family_is_preserved(self):
        self.rows['MechPartVariant'][0]['family_ref']='';self.group['family_ref']=''
        self.assertEqual(self.evaluate()['family_ref'],'')
        self.group['family_ref']='spacers'
        with self.assertRaises(ValueError):self.evaluate()

    def test_isolated_step_source_download_and_format(self):
        from types import SimpleNamespace
        import falcon
        from falcon import testing
        from mech.implementation_api import PartImplementationsAPI
        raw=b'ISO-10303-21;\nHEADER;ENDSEC;DATA;ENDSEC;\nEND-ISO-10303-21;'
        (self.root/'source.step').write_bytes(raw)
        node=self.group['implementations'][0]
        node.update(asset=self.asset('source.step',format='STEP'),object_ref='whole-file',authorship='imported')
        self.group['relations']=[];self.group['comparisons']=[];self.library()
        app=falcon.App();PartImplementationsAPI(polServer=SimpleNamespace(falconServer=app));client=testing.TestClient(app)
        with patch.dict(os.environ,{'POLARI_PART_IMPLEMENTATIONS_DIR':str(self.root)}):
            response=client.simulate_get('/api/mech/implementations/spacer-3-7-2/assets/manual')
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.content,raw)
            self.assertTrue(response.headers['content-disposition'].endswith('.step"'))
        node['object_ref']='Solid'
        with self.assertRaises(ValueError):self.evaluate()
        node['object_ref']='whole-file';(self.root/'source.step').write_bytes(b'not STEP')
        node['asset']=self.asset('source.step',format='STEP')
        with self.assertRaises(ValueError):self.evaluate()


if __name__=='__main__':unittest.main()
