"""Read-only coverage audit. Source occurrences, math assets and qualified fit differ."""
import collections
import hashlib
import json
from pathlib import Path
from .process import require


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def library_digest(library):
    library = Path(library)
    pins = {str(p.relative_to(library)): sha(p) for p in sorted(library.rglob('*.json'))}
    return hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()


def audit(library, math_root):
    library, math_root = Path(library), Path(math_root)
    objects, directories = {}, {}
    for path in sorted(library.rglob('*.json')):
        data = json.loads(path.read_text())
        if not isinstance(data, dict):
            continue
        if data.get('class_name'):
            require(data['id'] not in objects, 'duplicate source object')
            objects[data['id']] = (data, str(path.relative_to(library)))
        if data.get('record_type') == 'assembly-directory':
            require(data['id'] not in directories, 'duplicate directory')
            directories[data['id']] = data
    owners = {}
    directory_rows = []
    for name, directory in directories.items():
        for ref in directory['owned_instance_refs']:
            require(ref not in owners, 'duplicate instance ownership')
            owners[ref] = name
        node = objects[directory['composition_node_ref']][0]['row']
        members = json.loads(node['members_json'])
        expected = [objects[ref][0]['row']['component_ref'] for ref in directory['owned_instance_refs']]
        require(sorted(m['ref'] for m in members if m['kind'] == 'component') == sorted(expected),
                'directory and CompositionNode component ownership disagree')
        require(sorted(m['ref'] for m in members if m['kind'] == 'node') ==
                sorted(directories[c]['composition_node_ref'] for c in directory['child_directory_refs']),
                'composition child references disagree')
        directory_rows.append({'directory_ref': name, 'composition_node_ref': directory['composition_node_ref'],
                               'instances': len(directory['owned_instance_refs']),
                               'status': directory['status']})
    parts = []
    for ref, (obj, path) in objects.items():
        if obj['class_name'] != 'MechPartInstance':
            continue
        row = obj['row']
        require(ref in owners, 'unowned instance')
        require(row['variant_ref'] in objects and row['component_ref'] in objects, 'unresolved part reference')
        component = objects[row['component_ref']][0]['row']
        parts.append({'instance_ref': ref, 'owner_directory_ref': owners[ref],
                      'variant_ref': row['variant_ref'], 'component_ref': row['component_ref'],
                      'shape_ref': component.get('shape_ref') or None,
                      'material_ref': component.get('material_ref') or None,
                      'placement_basis': json.loads(row['placement_json']).get('placement_basis'),
                      'source_path': path})
    require(set(owners) == {p['instance_ref'] for p in parts}, 'ownership references non-instance')
    assets = []
    definitions = set()
    row_contents = collections.defaultdict(set)
    for path in sorted(math_root.rglob('*.json')):
        data = json.loads(path.read_text())
        if not isinstance(data, dict):
            continue
        rows = data.get('rows', data)
        if not isinstance(rows, dict) or not isinstance(rows.get('MathShapeDefinition'), list):
            continue
        names = []
        for kind, records in rows.items():
            if isinstance(records, list):
                for record in records:
                    row_contents[kind].add(json.dumps(record, sort_keys=True))
        for row in rows['MathShapeDefinition']:
            name = row['name']
            definitions.add((name, json.dumps(row, sort_keys=True)))
            names.append(name)
        assets.append({'path': str(path.relative_to(math_root)), 'sha256': sha(path),
                       'math_shape_refs': names,
                       'row_counts': {k: len(v) for k, v in rows.items() if isinstance(v, list)},
                       'field_ref': data.get('field_ref'), 'offset_ref': data.get('offset_ref'),
                       'shape_units': data.get('shape_units'),
                       'mm_per_shape_unit': data.get('mm_per_shape_unit'),
                       'fit_certified': data.get('fit_certified'),
                       'binding_status': 'external asset; no automatic source-instance binding'})
    return {'schema': 'polari.assembly-coverage.v1',
            'library_index_sha256': sha(library / 'library.json'),
            'library_records_sha256': library_digest(library),
            'object_counts': dict(collections.Counter(o['class_name'] for o, _ in objects.values())),
            'source_directories': directory_rows, 'part_bindings': parts,
            'parts_with_shape_ref': sum(bool(p['shape_ref']) for p in parts),
            'parts_with_material_ref': sum(bool(p['material_ref']) for p in parts),
            'parts_with_solved_placement': sum(p['placement_basis'] == 'solved' for p in parts),
            'math_asset_root': str(math_root), 'math_assets': assets,
            'distinct_named_math_row_contents': len(definitions),
            'distinct_math_row_contents_by_class': {k: len(v) for k, v in row_contents.items()},
            'scope': 'Pinned source library plus local chassis math bundles; not a live server inventory',
            'physical_completion_verified': False}
