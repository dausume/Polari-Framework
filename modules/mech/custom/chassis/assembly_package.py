"""Compile a portable assembly model: definitions, occurrences, workflows and runs.

Representation sidecars are first-class bindings. Composed fields never populate
PartComponentDefinition.shape_ref, and candidates never replace source geometry.
"""
import argparse
import copy
import json
import shutil
from pathlib import Path
from .assembly_inventory import audit, sha
from .assembly_tree import AssemblyRun, validate as validate_tree
from .checklist import digest
from .process import require
from .representation_bindings import bind, _final_field, _file
from .voron_checklist import build
from .voron_tree import build_tree

SCHEMA = 'polari.assembly-model-package.v2'
I = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def write(root, relative, data):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    return relative


def key(ref):
    # Stable filesystem IDs without colon/slash semantics; full identity is in JSON.
    return digest(ref)


def definition_revision(root):
    return digest({str(p.relative_to(root)): sha(p)
                   for folder in ('definitions', 'bindings', 'occurrences', 'composition', 'assets')
                   for p in sorted((root / folder).rglob('*')) if p.is_file()})


class AssetStore:
    def __init__(self, root):
        self.root = Path(root).resolve()

    def import_file(self, source, expected=None, fmt=None):
        source = Path(source)
        require(source.is_file(), 'missing asset ' + str(source))
        checksum = sha(source)
        require(expected is None or checksum == expected, 'asset hash mismatch ' + str(source))
        relative = 'assets/' + checksum + source.suffix.lower()
        target = self.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copyfile(source, target)
        require(sha(target) == checksum, 'stored asset hash mismatch')
        result = {'path': relative, 'sha256': checksum}
        if fmt:
            result['format'] = fmt
        return result


def _check_profile(root, binding):
    from mech.custom.families.analytic_profile import normalize
    profile = json.loads(_file(root, binding['analytic_profile_asset']).read_text())
    recipe = normalize(profile['recipe'])
    native = next(rep for rep in binding['representations'] if rep['kind'] == 'native-cad')
    require(recipe['source']['sha256'] == native['asset']['sha256'], 'Profile source mismatch')
    comparison = profile['comparison']
    require(comparison['scope'] == 'nominal-solid-only' and comparison['equivalent'] is True,
            'Profile lacks a passing nominal solid comparison')


def compile_package(library, chassis, rail_root, rear_root, output, *, native_binding_overlay=None, detail_recipe_files=(),
                    native_source_root=None):
    library, chassis, output = Path(library), Path(chassis), Path(output).resolve()
    require(not output.exists() or not any(output.iterdir()), 'output must be a new empty revision directory')
    output.mkdir(parents=True, exist_ok=True)
    store = AssetStore(output)
    coverage = audit(library, chassis)
    plan = build(library)
    tree = build_tree(plan, library)
    objects, rows, object_index = {}, {}, {}
    folders = {'MechPartVariant': 'definitions/parts', 'PartComponentDefinition': 'definitions/components',
               'MechPartInstance': 'occurrences', 'CompositionNode': 'composition/nodes',
               'MechAssembly': 'composition/assemblies'}
    for path in sorted(library.rglob('*.json')):
        data = json.loads(path.read_text())
        if isinstance(data, dict) and data.get('class_name'):
            cls = data['class_name']; ref = data['id']
            objects[ref] = data
            rows.setdefault(cls, []).append(data['row'])
            object_index[ref] = write(output, folders[cls] + '/' + key(ref) + '.json', data)
        elif isinstance(data, dict) and data.get('record_type') == 'assembly-directory':
            write(output, 'composition/source-directories/' + key(data['id']) + '.json', data)
    # Original requirements and recipes keep their relative layout for provenance.
    for folder in ('planning', 'requirements'):
        shutil.copytree(library / folder, output / 'sources' / folder)
    shutil.copytree(library / 'assemblies/chassis/early-frame/processes', output / 'sources/early-frame-processes')
    write(output, 'sources/library-index.json', json.loads((library / 'library.json').read_text()))
    write(output, 'sources/coverage.json', coverage)
    source_bindings = {}
    asset_roots = {'bindings.json': chassis / 'frame-hardware-rows',
                   'rail-carrier.json': Path(rail_root), 'rear-z.json': Path(rear_root)}
    if native_source_root is not None:
        asset_roots['native-branches.json'] = Path(native_source_root)
    for name, source_root in asset_roots.items():
        index = json.loads((library / 'assets' / name).read_text())
        write(output, 'sources/asset-indices/' + name, index)
        for item in index['geometry_bindings']:
            ref, variant, component = item['instance_ref'], item['variant_ref'], item['component_ref']
            require(ref not in source_bindings, 'duplicate occurrence binding')
            require(objects[ref]['row']['variant_ref'] == variant and
                    objects[ref]['row']['component_ref'] == component, 'source identity mismatch')
            reps = []
            if name != 'native-branches.json':
                mesh = item['world_mesh']
                reps.append({'id': 'source-world-mesh', 'kind': 'mesh', 'variant_ref': variant,
                             'component_ref': component, 'instance_ref': ref, 'units': mesh['units'],
                             'asset': store.import_file(source_root / mesh['path'], mesh['sha256'], 'STL'),
                             'frame': {'coordinates': 'world', 'transform_policy': 'world-mesh-identity',
                                       'to_component': None, 'basis': 'Source asset-index placement baked into world mesh'},
                             'qualification': {'geometry_model': 'source-occurrence-' + ref, 'coverage': 'whole-part',
                                               'status': 'source-display-tessellation',
                                               'limits': [mesh.get('qualification', 'No contact or fit qualification')]}})
            native = item.get('local_native')
            if native:
                asset = native['asset']
                reps.append({'id': 'source-native', 'kind': 'native-cad', 'variant_ref': variant,
                             'component_ref': component, 'units': native['units'],
                             'asset': store.import_file(source_root / asset['path'], asset['sha256'], native['format']),
                             'frame': {'coordinates': 'component-local', 'transform_policy': 'scale-then-rigid',
                                       'to_component': native['to_source_world'],
                                       'basis': 'Definition-local to this identity-placed occurrence component frame; apply once'},
                             'qualification': {'geometry_model': 'source-pd-' + str(item['source_pd']),
                                               'coverage': 'whole-part', 'status': 'source-native-reference',
                                               'limits': ['Source geometry only; no solved pose, contact, tool access or physical completion']}})
            result = bind(rows, variant_ref=variant, component_ref=component,
                          representations=reps, package_dir=output)
            result.update(instance_ref=ref, source_pd=item['source_pd'],
                          exact_math_binding_ref=None, material_binding_ref=None)
            if name == 'native-branches.json':
                require(native is not None, 'Missing local source solid')
                profile = item.get('analytic_profile')
                if profile:
                    asset = store.import_file(_file(source_root, profile), profile['sha256'], 'JSON')
                    result['analytic_profile_asset'] = asset
                    _check_profile(output, result)
            source_bindings[ref] = write(output, 'bindings/occurrences/' + key(ref) + '.json', result)
    require(set(source_bindings) == {r['name'] for r in rows['MechPartInstance']}, 'incomplete source bindings')

    # Reuse explicitly selected standalone candidate definitions and representations.
    # These are not installed source parts; do not match on dimensions or names.
    candidates = {}
    specs = [('representation-bindings', 'BEAM_BINDINGS.json', 'BEAM_ROWS.json'),
             ('representation-bindings', 'THREAD_BINDINGS.json', 'THREAD_ROWS.json'),
             ('shim-representations', 'BINDINGS.json', 'ROWS.json'),
             ('square-nut-representations', 'BINDINGS.json', 'ROWS.json'),
             ('nut-representations', 'BINDINGS.json', 'ROWS.json'),
             ('heat-insert-representations', 'BINDINGS.json', 'ROWS.json')]
    def import_candidate(source, data, candidate_rows):
        candidate_rows = candidate_rows.get('rows', candidate_rows)
        reps = copy.deepcopy(data['representations'])
        for rep in reps:
            asset = rep['asset']
            rep['asset'] = store.import_file(source / asset['path'], asset['sha256'], asset.get('format'))
            rep['qualification']['evidence'] = [store.import_file(source / e['path'], e['sha256'])
                                                for e in rep['qualification'].get('evidence', [])]
        result = bind(candidate_rows, variant_ref=data['variant_ref'], component_ref=data['component_ref'],
                      representations=reps, package_dir=output)
        identifier = data['variant_ref']
        candidates[identifier] = {
            'rows_ref': write(output, 'definitions/candidates/' + key(identifier) + '.json', candidate_rows),
            'binding_ref': write(output, 'bindings/candidates/' + key(identifier) + '.json', result),
            'source_occurrence_refs': [], 'installed': False,
            'status': 'representation-bound; source interchangeability unqualified'}
    for folder, binding_file, row_file in specs:
        source = chassis / folder
        import_candidate(source, json.loads((source / binding_file).read_text()),
                         json.loads((source / row_file).read_text()))

    # Two documented source-to-candidate correspondences are explicitly non-equivalent.
    # Bind their identities, asset hashes and datum transform without substitution.
    associations = {}
    source = chassis / 'printed-spacer-representations'
    spacer_index = json.loads((source / 'REPRESENTATIONS.json').read_text())
    for variant in spacer_index['variants']:
        data = variant['representations']
        import_candidate(source, data, variant['rows'])
        comparison = variant['source_comparison_asset']
        comparison_asset = store.import_file(source / comparison['path'], comparison['sha256'], 'STEP')
        for ref, path in source_bindings.items():
            occurrence = json.loads((output / path).read_text())
            if occurrence['source_pd'] != variant['source_pd']:
                continue
            native = next(r for r in occurrence['representations'] if r['kind'] == 'native-cad')
            require(native['asset']['sha256'] == comparison['sha256'], 'candidate source revision mismatch')
            relation = {'instance_ref': ref, 'candidate_variant_ref': variant['candidate_id'],
                        'source_native_asset': comparison_asset,
                        'candidate_to_source_definition': variant['source_comparison']['candidate_to_source_definition'],
                        'source_definition_to_occurrence': native['frame']['to_component'],
                        'coordinate_policy': 'scale candidate math cm to mm, then candidate-to-definition, then definition-to-occurrence',
                        'source_geometry_equivalent': False, 'automatic_substitution_allowed': False,
                        'limits': variant['limitations']}
            associations[ref] = write(output, 'bindings/source-candidate-associations/' + key(ref) + '.json', relation)

    # Explicit executable field definitions, independently of source-part availability.
    math_defs = {}
    for asset in coverage['math_assets']:
        source = chassis / asset['path']
        bundle = json.loads(source.read_text())
        if not bundle.get('field_ref') or not bundle.get('offset_ref'):
            continue
        stored = store.import_file(source, asset['sha256'], 'JSON')
        rep = {'units': bundle['shape_units'], 'final_field_ref': bundle['field_ref'], 'offset_ref': bundle['offset_ref']}
        _final_field(output / stored['path'], rep)
        identifier = 'math:' + digest(bundle['rows'])
        if identifier in math_defs:
            math_defs[identifier]['source_paths'].append(asset['path'])
            continue
        record = {'id': identifier, 'asset': stored, **rep,
                  'mm_per_shape_unit': bundle['mm_per_shape_unit'],
                  'source_paths': [asset['path']], 'source_occurrence_refs': [],
                  'status': 'field-dependency-validated', 'physical_fit_verified': False}
        math_defs[identifier] = record
    math_index = {ref: write(output, 'definitions/math/' + key(ref) + '.json', record)
                  for ref, record in math_defs.items()}
    from .assembly_recipe_bindings import attach
    detail_index = attach(output, store, rows, source_bindings, plan, tree,
                          native_binding_overlay=native_binding_overlay, detail_recipe_files=detail_recipe_files)
    tree['definition_binding_index_ref'] = 'model.json'
    revision = definition_revision(output)
    tree['definition_revision'] = revision
    write(output, 'workflows/plan.json', plan)
    write(output, 'workflows/assembly-tree.json', tree)
    preassembly_index = {}
    for node in tree['nodes']:
        scopes = node['source_scope_directory_refs']
        refs = node.get('candidate_member_refs') or [p['instance_ref'] for p in coverage['part_bindings'] if any(
            p['owner_directory_ref'] == scope or p['owner_directory_ref'].startswith(scope + '/') for scope in scopes)]
        folder = 'workflows/preassemblies/' if node.get('prepared_step_ref') else 'workflows/integrations/'
        preassembly_index[node['id']] = write(output, folder + key(node['id']) + '.json', {
            **node, 'source_scope_instance_refs': refs,
            'group_kind': 'preassembly' if node.get('prepared_step_ref') else 'integration-group',
            'exact_member_allocation_complete': False,
            'scope_binding_refs': [source_bindings[ref] for ref in refs],
            'definition_status': 'partial; detailed operation and exact member allocation pending'})
    run = AssemblyRun(tree, plan, run_id='voron-v02-unstarted')
    write(output, 'runs/voron-v02-unstarted/journal.json', run.snapshot())
    model = {'schema': SCHEMA, 'detailed_recipe_index': detail_index, 'object_index': object_index, 'occurrence_binding_index': source_bindings,
             'candidate_definition_index': candidates, 'math_definition_index': math_index,
             'source_candidate_association_index': associations,
             'workflow_definition_index': preassembly_index,
             'definition_revision': revision,
             'plan_ref': 'workflows/plan.json', 'tree_ref': 'workflows/assembly-tree.json',
             'source_records_sha256': coverage['library_records_sha256'],
             'source_ownership_authority': 'composition/nodes; existing CompositionNode.members_json',
             'math_binding_policy': 'Final composed fields use sidecars; never write a field ID into shape_ref',
             'physical_completion_verified': False}
    write(output, 'model.json', model)
    return model


def load_package(root):
    root = Path(root).resolve()
    model = json.loads((root / 'model.json').read_text())
    require(model['schema'] == SCHEMA, 'unsupported model package')
    require(model['definition_revision'] == definition_revision(root), 'definition revision changed; rebuild package and migrate run explicitly')
    def read(relative):
        require(isinstance(relative, str) and not Path(relative).is_absolute() and '..' not in Path(relative).parts,
                'invalid package reference')
        path = (root / relative).resolve()
        require(path.is_relative_to(root), 'package reference escapes root')
        return json.loads(path.read_text())
    rows = {}
    for ref, path in model['object_index'].items():
        obj = read(path)
        require(obj['id'] == ref, 'object index identity mismatch')
        require(obj['row']['name'] == ref, 'row identity mismatch')
        rows.setdefault(obj['class_name'], []).append(obj['row'])
    instances = {r['name']: r for r in rows['MechPartInstance']}
    require(set(instances) == set(model['occurrence_binding_index']), 'occurrence binding index incomplete')
    bindings = {}
    for ref, path in model['occurrence_binding_index'].items():
        data = read(path)
        require(data['instance_ref'] == ref and data['variant_ref'] == instances[ref]['variant_ref'] and
                data['component_ref'] == instances[ref]['component_ref'], 'occurrence binding mismatch')
        require(data['exact_math_binding_ref'] is None and data['material_binding_ref'] is None,
                'source math/material qualification not implemented in this revision')
        bind(rows, variant_ref=data['variant_ref'], component_ref=data['component_ref'],
             representations=data['representations'], package_dir=root)
        if 'analytic_profile_asset' in data:
            _check_profile(root, data)
        bindings[ref] = data
    for ref, item in model['candidate_definition_index'].items():
        data = read(item['binding_ref'])
        require(data['variant_ref'] == ref and item['installed'] is False and not item['source_occurrence_refs'],
                'candidate silently installed or identity mismatch')
        bind(read(item['rows_ref']), variant_ref=ref, component_ref=data['component_ref'],
             representations=data['representations'], package_dir=root)
    for ref, path in model['math_definition_index'].items():
        data = read(path)
        require(data['id'] == ref, 'math index identity mismatch')
        asset_path = _file(root, data['asset'])
        require(ref == 'math:' + digest(json.loads(asset_path.read_text())['rows']), 'math content identity mismatch')
        _final_field(asset_path, data)
    for ref, path in model['source_candidate_association_index'].items():
        data = read(path)
        require(data['instance_ref'] == ref and ref in bindings and
                data['candidate_variant_ref'] in model['candidate_definition_index'], 'unresolved candidate association')
        require(data['source_geometry_equivalent'] is False and data['automatic_substitution_allowed'] is False,
                'candidate association is not an exact-source substitution')
        _file(root, data['source_native_asset'])
        native = next(r for r in bindings[ref]['representations'] if r['kind'] == 'native-cad')
        require(data['source_native_asset']['sha256'] == native['asset']['sha256'] and
                data['source_definition_to_occurrence'] == native['frame']['to_component'],
                'source-candidate datum or source revision mismatch')
        from .representation_bindings import _rigid
        _rigid(data['candidate_to_source_definition'])
        _rigid(data['source_definition_to_occurrence'])
    plan, tree = read(model['plan_ref']), read(model['tree_ref'])
    require(tree['definition_revision'] == model['definition_revision'], 'tree definitions are stale')
    validate_tree(tree, plan)
    require(set(model['workflow_definition_index']) == {n['id'] for n in tree['nodes']}, 'workflow definition index incomplete')
    for node in tree['nodes']:
        definition = read(model['workflow_definition_index'][node['id']])
        require(all(definition[k] == value for k, value in node.items()), 'preassembly and tree disagree')
        refs = definition['source_scope_instance_refs']
        require(len(refs) == len(set(refs)) and set(refs) <= set(bindings), 'unresolved or repeated scope instance')
        require(definition['scope_binding_refs'] == [model['occurrence_binding_index'][ref] for ref in refs],
                'preassembly scope bindings disagree')
        require(definition['exact_member_allocation_complete'] is False, 'exact membership not implemented')
    from .assembly_recipe_bindings import check_details
    check_details(model, read, plan, tree, bindings)
    return model, bindings, plan, tree


def assess(root, run_snapshot=None, *, evidence_resolver=None):
    root = Path(root)
    model, bindings, plan, tree = load_package(root)
    if run_snapshot is None:
        run_snapshot = json.loads((root / 'runs/voron-v02-unstarted/journal.json').read_text())
    run = AssemblyRun.restore(tree, plan, run_snapshot, evidence_resolver)
    progress = {lane: run.progress(lane) for lane in ('review', 'simulation', 'observation')}
    groups = {}
    for node in tree['nodes']:
        definition = json.loads((root / model['workflow_definition_index'][node['id']]).read_text())
        refs = definition['source_scope_instance_refs']
        groups[node['id']] = {
            'definition_status': 'partial; scope references and milestones bound, exact member allocation and detailed recipes pending',
            'source_scope_occurrences_bound': len(refs),
            'scope_counts_are_not_additive': True,
            'lanes': {lane: states[node['id']] for lane, states in progress.items()}}
    variants = {}
    for ref, binding in bindings.items():
        entry = variants.setdefault(binding['variant_ref'], {
            'occurrence_refs': [], 'native_occurrences_bound': 0, 'exact_math_bound': False,
            'status': 'source geometry bound; full engineering definition incomplete'})
        entry['occurrence_refs'].append(ref)
        entry['native_occurrences_bound'] += any(r['kind'] == 'native-cad' for r in binding['representations'])
    return {'schema': 'polari.assembly-assessment.v2',
            'part_definitions': {
                'source_occurrences_bound': len(bindings),
                'source_variants': len({b['variant_ref'] for b in bindings.values()}),
                'source_mesh_bindings': sum(any(r['kind'] == 'mesh' for r in b['representations']) for b in bindings.values()),
                'source_native_bindings': sum(any(r['kind'] == 'native-cad' for r in b['representations']) for b in bindings.values()),
                'source_profile_recipe_bindings': sum('analytic_profile_asset' in b for b in bindings.values()),
                'source_exact_math_bindings': sum(bool(b['exact_math_binding_ref']) for b in bindings.values()),
                'standalone_candidate_definitions_bound': len(model['candidate_definition_index']),
                'source_to_candidate_study_associations': len(model['source_candidate_association_index']),
                'math_definitions_validated': len(model['math_definition_index']),
                'source_variant_assessments': variants,
                'status': 'source representations bound; exact math/material/interface definitions incomplete'},
            'preassemblies': {n['id']: groups[n['id']] for n in tree['nodes'] if n.get('prepared_step_ref')},
            'integration_groups': {n['id']: groups[n['id']] for n in tree['nodes']
                                   if not n.get('prepared_step_ref') and n['id'] != tree['root_ref']},
            'overall_assembly': {'root_ref': tree['root_ref'], 'run_id': run.run_id,
                'workflow_groups': len(tree['nodes']), 'planned_steps': len(plan['steps']),
                'definition_status': 'partial', 'complete_bom_verified': False,
                'lanes': {lane: states[tree['root_ref']] for lane, states in progress.items()},
                'physical_completion_verified': False},
            'criteria': {'representation_bound': 'identity, bytes, units/frame and field dependencies validated; not physical fit',
                         'preassembly_prepared': 'declared preparation step completed in the named lane',
                         'preassembly_installed': 'installation dependency steps completed in the named lane',
                         'overall_progress': 'derived from all required steps; review is never physical completion'}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('library', type=Path); p.add_argument('chassis', type=Path)
    p.add_argument('rail_root', type=Path); p.add_argument('rear_root', type=Path); p.add_argument('output', type=Path)
    a = p.parse_args()
    compile_package(a.library, a.chassis, a.rail_root, a.rear_root, a.output)
    result = assess(a.output)
    write(a.output, 'assessments/current.json', result)
    print(json.dumps({k: v for k, v in result['part_definitions'].items() if k != 'source_variant_assessments'}, indent=2))


if __name__ == '__main__':
    main()
