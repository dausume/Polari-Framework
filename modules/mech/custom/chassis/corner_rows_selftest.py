"""Source-bound adapter tests; source directory is explicit CLI input."""
import ast
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from .corner_rows import ASSEMBLY,NAMES,build,resolve_part_refs
SOURCE=None

class CornerRowsTests(unittest.TestCase):
    def setUp(self):self.bundle=build(SOURCE)
    def test_identity_and_occurrence_quantities(self):
        rows=self.bundle['rows'];self.assertEqual(len(rows['MechPartInstance']),3)
        self.assertEqual(sum(x['quantity'] for x in json.loads(rows['CompositionNode'][0]['members_json'])),3)
        for row in rows['MechPartInstance']:
            p=json.loads(row['placement_json']);self.assertEqual(p['origin'],[0,0,0]);self.assertEqual(p['rotation'],[1,0,0,0]);self.assertEqual(row['quantity'],1)
        for b in self.bundle['geometry_bindings']:
            q=b['source_placement_global']['quaternion_xyzw']
            self.assertEqual(b['source_pose_as_mech_convention']['rotation'],[q[3],q[0],q[1],q[2]])
        self.assertTrue(any(b['source_pose_as_mech_convention']['origin']!=[0,0,0] for b in self.bundle['geometry_bindings']))
        self.assertEqual(len(self.bundle['candidates_not_installed']),1)
        self.assertTrue(all(r['shape_ref']=='' for r in rows['PartComponentDefinition']))
    def test_membership_refusals(self):
        rows=self.bundle['rows'];refs=[r['name'] for r in rows['MechPartInstance']]
        recipe={'assembly_ref':ASSEMBLY,'part_refs':refs}
        self.assertEqual(len(resolve_part_refs(recipe,rows)),3)
        for bad in [dict(recipe,assembly_ref='other'),dict(recipe,part_refs=[self.bundle['candidates_not_installed'][0]['id']]),dict(recipe,part_refs=[refs[0],refs[0]]),dict(recipe,operations=[{'part_refs':['unknown']}])]:
            with self.assertRaises(ValueError):resolve_part_refs(bad,rows)
        wrong=copy.deepcopy(rows);wrong['MechPartInstance'][0]['assembly_ref']='other'
        with self.assertRaises(ValueError):resolve_part_refs(recipe,wrong)
        wrong=copy.deepcopy(rows);wrong['CompositionNode'][0]['members_json']='[]'
        with self.assertRaises(ValueError):resolve_part_refs(recipe,wrong)
    def test_schema_fields(self):
        modules=Path(__file__).resolve().parents[3]
        for cls,rr in self.bundle['rows'].items():
            candidates=list(modules.glob('*/objects/*/'+cls+'.py'));self.assertEqual(len(candidates),1)
            ctor=next(n for n in ast.walk(ast.parse(candidates[0].read_text())) if isinstance(n,ast.FunctionDef) and n.name=='__init__')
            fields={a.arg for a in ctor.args.args}-{'self','manager'}
            for row in rr:self.assertFalse(set(row)-fields,(cls,set(row)-fields))
    def test_no_solid_count_quantity_and_source_refusals(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'corner').mkdir();(root/'meshes').mkdir()
            shutil.copyfile(SOURCE/'corner/DATUMS.json',root/'corner/DATUMS.json')
            doc=json.loads((SOURCE/'OCCURRENCES.json').read_text())
            doc['occurrences']=[r for r in doc['occurrences'] if r['name'] in NAMES]
            for r in doc['occurrences']:
                shutil.copyfile(SOURCE/r['mesh']['path'],root/r['mesh']['path'])
                r['solids']=7 # Geometric topology cannot inflate purchasing quantities.
            def write(): (root/'OCCURRENCES.json').write_text(json.dumps(doc))
            write();b=build(root);self.assertEqual(sum(i['quantity'] for i in b['rows']['MechPartInstance']),3)
            doc['length_unit']='cm';write()
            with self.assertRaises(ValueError):build(root)
            doc['length_unit']='mm';doc['occurrences'][0]['mesh']['coordinates']='definition-local';write()
            with self.assertRaises(ValueError):build(root)
            doc['occurrences'][0]['mesh']['coordinates']='whole-printer source frame; object global placement already applied'
            doc['occurrences'][0]['mesh']['sha256']='0'*64;write()
            with self.assertRaises(ValueError):build(root)

if __name__=='__main__':
    if len(sys.argv)<2:raise SystemExit('usage: module SOURCE_DIRECTORY')
    SOURCE=Path(sys.argv.pop(1)).resolve();unittest.main()
