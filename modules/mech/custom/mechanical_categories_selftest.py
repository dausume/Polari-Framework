"""Independent contract fixtures for mechanical category scope and pinned downloads.

Fixture evidence is synthetic metadata for protocol checks, never native CAD
qualification. Real source/geometry evidence is produced by native tests.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
from .mechanical_categories import categories,definition_asset


class MechanicalCategoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.inventory=dict(schema='polari.mechanical-source-inventory.v1',parts=[])
        for pd,label,category,count,status in [
            (101,'Spacer','fasteners-nuts-inserts',3,'included'),
            (102,'Structural deck','structural-plates-panels',2,'included'),
            (103,'Structural motor mount','mounts-brackets-tensioners',1,'included'),
            (201,'Motor','powered',1,'excluded'),
            (202,'Silicone heater','functional-bed',1,'excluded'),
            (203,'Flex build surface','functional-bed',1,'excluded')]:
            filename=f'source-{pd}.step';self.root.joinpath(filename).write_text('Contract-only source fixture '+str(pd))
            self.inventory['parts'].append(dict(source_pd=pd,label=label,occurrence_count=count,
                classification=dict(status=status,category_id=category),source_assets=[self.pin(filename)],
                native_representatives=[],pending_gaps=['Contract fixture; native geometry not qualified.']))
        self.root.joinpath('definition.json').write_text(json.dumps(dict(schema='contract-only.numeric-definition',length_mm=2)))
        self.definition=dict(id='spacer-definition',name='Fixture spacer',category_id='fasteners',status='math-defined',
                             coverage='ideal-whole-part',limits=['Contract fixture only'],source_pds=[101],asset=self.pin('definition.json'))
        self.manifest=dict(schema='polari.mechanical-definition-catalog.v1',inventory={},definitions=[self.definition])
        self.write_inventory();self.write_catalog()

    def tearDown(self):self.temp.cleanup()
    def pin(self,name):return dict(path=name,sha256=hashlib.sha256(self.root.joinpath(name).read_bytes()).hexdigest())
    def write_catalog(self):self.root.joinpath('catalog.json').write_text(json.dumps(self.manifest))
    def write_inventory(self):
        self.root.joinpath('inventory.json').write_text(json.dumps(self.inventory));self.manifest['inventory']=self.pin('inventory.json')
    def view(self):self.write_catalog();return categories(self.root)
    def qualified(self):
        self.definition['status']='source-qualified'
        self.evidence=dict(source_equivalent=True,definition_sha256=self.definition['asset']['sha256'],
                           source_sha256=self.inventory['parts'][0]['source_assets'][0]['sha256'])
        self.write_evidence()
    def write_evidence(self):
        self.root.joinpath('evidence.json').write_text(json.dumps(self.evidence));self.definition['evidence']=self.pin('evidence.json')
    def client(self):
        import falcon
        from falcon import testing
        from mech.category_api import MechanicalCategoriesAPI
        app=falcon.App();MechanicalCategoriesAPI(polServer=SimpleNamespace(falconServer=app,manager=None))
        return testing.TestClient(app)

    def test_static_seven_categories_and_exclusions_without_inventory(self):
        result=categories()
        self.assertTrue(result['ok']);self.assertFalse(result['configured'])
        self.assertEqual([c['id'] for c in result['categories']],
            ['fasteners','extrusions','linear-guides','rotating-drive','mounts-brackets','plates-panels','compliant-articulated'])
        self.assertEqual([c['priority'] for c in result['categories']],list(range(1,8)))
        for category in result['categories']:
            self.assertEqual(category['parts'],[]);self.assertEqual(category['math_definitions'],[])
            self.assertEqual(category['definition_status'],'inventory-not-configured')
            self.assertIn('Motors',category['excluded']);self.assertIn('Heaters',category['excluded'])
            self.assertIn('Functional magnetic/flex/heater bed layers',category['excluded'])

    def test_configured_counts_scope_and_definition_binding(self):
        result=self.view();by_id={c['id']:c for c in result['categories']}
        self.assertEqual(sum(c['source_definition_count'] for c in by_id.values()),3)
        self.assertEqual(sum(c['part_count'] for c in by_id.values()),6)
        self.assertEqual(by_id['fasteners']['part_count'],3)
        self.assertEqual(by_id['plates-panels']['source_definition_count'],1)
        self.assertEqual(by_id['mounts-brackets']['parts'][0]['name'],'Structural motor mount')
        self.assertEqual({p['source_pd'] for c in by_id.values() for p in c['parts']},{101,102,103})
        row=by_id['fasteners']['parts'][0]
        self.assertEqual(row['status'],'math-defined');self.assertEqual(row['definition_ref'],'spacer-definition')
        self.assertEqual(by_id['plates-panels']['parts'][0]['status'],'needs-definition')
        self.assertEqual(by_id['fasteners']['math_definitions'][0]['download_url'],
                         '/api/mech/part-categories/fasteners/definitions/spacer-definition')
        self.assertEqual(definition_asset(self.root,'fasteners','spacer-definition'),self.root/'definition.json')

    def test_excluded_or_other_category_binding_refused(self):
        for pd in [201,202,203,102,999]:
            with self.subTest(pd=pd):
                self.definition['source_pds']=[pd]
                with self.assertRaises(ValueError):self.view()
        self.definition['source_pds']=[101];self.definition['category_id']='powered'
        with self.assertRaises(ValueError):self.view()

    def test_duplicate_pd_definition_and_bad_count_refused(self):
        baseline=copy.deepcopy(self.inventory)
        self.inventory['parts'].append(copy.deepcopy(self.inventory['parts'][0]));self.write_inventory()
        with self.assertRaises(ValueError):self.view()
        for count in [True,0,-1,1.5]:
            self.inventory=copy.deepcopy(baseline);self.inventory['parts'][0]['occurrence_count']=count;self.write_inventory()
            with self.assertRaises(ValueError):self.view()
        self.inventory=baseline;self.write_inventory();self.manifest['definitions'].append(copy.deepcopy(self.definition))
        with self.assertRaises(ValueError):self.view()

    def test_inventory_and_definition_hash_changes_refused(self):
        for filename in ['inventory.json','definition.json']:
            with self.subTest(filename=filename):
                original=self.root.joinpath(filename).read_bytes();self.root.joinpath(filename).write_bytes(original+b' ')
                try:
                    with self.assertRaises(ValueError):self.view()
                finally:self.root.joinpath(filename).write_bytes(original)

    def test_definition_paths_and_symlink_escape_refused(self):
        baseline=copy.deepcopy(self.definition['asset'])
        for path in ['../definition.json',str(self.root/'definition.json')]:
            self.definition['asset']['path']=path
            with self.assertRaises(ValueError):self.view()
        with tempfile.TemporaryDirectory() as external:
            outside=Path(external)/'outside.json';outside.write_text('{}')
            self.root.joinpath('linked.json').symlink_to(outside)
            self.definition['asset']=dict(path='linked.json',sha256=hashlib.sha256(outside.read_bytes()).hexdigest())
            with self.assertRaises(ValueError):self.view()
        self.definition['asset']=baseline

    def test_definition_status_and_actual_object_required(self):
        self.definition['status']='approved'
        with self.assertRaises(ValueError):self.view()
        self.definition['status']='math-defined'
        for payload in [None,[],{}]:
            self.root.joinpath('definition.json').write_text(json.dumps(payload));self.definition['asset']=self.pin('definition.json')
            with self.assertRaises(ValueError):self.view()

    def test_qualified_evidence_definition_and_source_pins(self):
        self.qualified();result=self.view()
        self.assertEqual(result['categories'][0]['parts'][0]['status'],'source-qualified')
        original=copy.deepcopy(self.evidence)
        for key,value in [('source_equivalent',False),('definition_sha256','0'*64),('source_sha256','1'*64)]:
            self.evidence=copy.deepcopy(original);self.evidence[key]=value;self.write_evidence()
            with self.assertRaises(ValueError):self.view()
        self.evidence=original;self.write_evidence();self.definition['source_pds']=[]
        with self.assertRaises(ValueError):self.view()

    def test_evidence_file_tamper_and_escape_refused(self):
        self.qualified();self.root.joinpath('evidence.json').write_text('{}')
        with self.assertRaises(ValueError):self.view()
        self.write_evidence();self.definition['evidence']['path']='../evidence.json'
        with self.assertRaises(ValueError):self.view()

    def test_falcon_registry_download_and_missing_definition(self):
        client=self.client()
        with patch.dict(os.environ,{'POLARI_MECHANICAL_LIBRARY_DIR':str(self.root)}):
            response=client.simulate_get('/api/mech/part-categories')
            self.assertEqual(response.status_code,200);self.assertTrue(response.json['configured'])
            download=client.simulate_get('/api/mech/part-categories/fasteners/definitions/spacer-definition')
            self.assertEqual(download.status_code,200);self.assertEqual(download.content,self.root.joinpath('definition.json').read_bytes())
            self.assertEqual(download.content_type,'application/json')
            self.assertEqual(download.headers['content-disposition'],'attachment; filename="spacer-definition.json"')
            self.assertEqual(client.simulate_get('/api/mech/part-categories/extrusions/definitions/spacer-definition').status_code,404)
        with patch.dict(os.environ,{'POLARI_MECHANICAL_LIBRARY_DIR':''}):
            self.assertFalse(client.simulate_get('/api/mech/part-categories').json['configured'])
            self.assertEqual(client.simulate_get('/api/mech/part-categories/fasteners/definitions/spacer-definition').status_code,404)

    def test_falcon_refuses_tampered_or_excluded_definition(self):
        client=self.client()
        with patch.dict(os.environ,{'POLARI_MECHANICAL_LIBRARY_DIR':str(self.root)}):
            self.definition['source_pds']=[201];self.write_catalog()
            self.assertEqual(client.simulate_get('/api/mech/part-categories').status_code,503)
            self.assertEqual(client.simulate_get('/api/mech/part-categories/fasteners/definitions/spacer-definition').status_code,503)
            self.definition['source_pds']=[101];self.write_catalog();self.root.joinpath('definition.json').write_text('{}')
            self.assertEqual(client.simulate_get('/api/mech/part-categories/fasteners/definitions/spacer-definition').status_code,503)

    def test_malformed_catalog_and_evidence_fail_closed_at_api(self):
        client=self.client()
        with patch.dict(os.environ,{'POLARI_MECHANICAL_LIBRARY_DIR':str(self.root)}):
            self.root.joinpath('catalog.json').write_text('[]')
            self.assertEqual(client.simulate_get('/api/mech/part-categories').status_code,503)
            self.qualified();self.root.joinpath('evidence.json').write_text('[]');self.definition['evidence']=self.pin('evidence.json');self.write_catalog()
            self.assertEqual(client.simulate_get('/api/mech/part-categories').status_code,503)


if __name__=='__main__':unittest.main()
