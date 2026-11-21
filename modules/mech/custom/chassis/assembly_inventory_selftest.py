import json
import tempfile
import unittest
from pathlib import Path
from .assembly_inventory import audit, library_digest


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.library = self.root / 'library'; self.library.mkdir()
        self.math = self.root / 'math'; self.math.mkdir()
        self.write('library.json', {'id': 'test-only'})
        self.write('node.json', {'id': 'node', 'class_name': 'CompositionNode', 'row': {
            'members_json': json.dumps([{'ref': 'component', 'kind': 'component', 'quantity': 1}])}})
        self.write('part.json', {'id': 'part', 'class_name': 'MechPartInstance', 'row': {
            'variant_ref': 'variant', 'component_ref': 'component', 'placement_json': '{"placement_basis":"given"}'}})
        self.write('component.json', {'id': 'component', 'class_name': 'PartComponentDefinition',
                                      'row': {'shape_ref': '', 'material_ref': ''}})
        self.write('variant.json', {'id': 'variant', 'class_name': 'MechPartVariant', 'row': {}})
        self.directory = {'id': 'directory', 'record_type': 'assembly-directory',
                          'composition_node_ref': 'node', 'owned_instance_refs': ['part'],
                          'child_directory_refs': [], 'status': 'synthetic'}
        self.write('assembly.json', self.directory)

    def write(self, path, data):
        (self.library / path).write_text(json.dumps(data))

    def test_inventory_and_math_deduplication(self):
        data = {'rows': {'MathShapeDefinition': [{'name': 'test-shape', 'family': 'primitive'}]}}
        for name in ['a', 'b']:
            (self.math / (name + '.json')).write_text(json.dumps(data))
        result = audit(self.library, self.math)
        self.assertEqual(result['object_counts']['MechPartInstance'], 1)
        self.assertEqual(result['distinct_named_math_row_contents'], 1)
        self.assertEqual(len(result['math_assets']), 2)
        self.assertEqual(result['parts_with_shape_ref'], 0)

    def test_duplicate_ownership_rejected(self):
        other = dict(self.directory, id='other')
        self.write('other.json', other)
        with self.assertRaisesRegex(ValueError, 'ownership'):
            audit(self.library, self.math)

    def test_source_pin_covers_component_content(self):
        before = library_digest(self.library)
        self.write('component.json', {'id': 'component', 'class_name': 'PartComponentDefinition',
                                      'row': {'shape_ref': 'new-shape', 'material_ref': ''}})
        self.assertNotEqual(before, library_digest(self.library))


if __name__ == '__main__':
    unittest.main()
