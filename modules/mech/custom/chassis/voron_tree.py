"""Voron workflow hierarchy: process grouping only; original BOM remains authoritative."""
import argparse
import json
from pathlib import Path
from .assembly_inventory import audit, sha, library_digest
from .assembly_tree import SCHEMA, AssemblyRun, validate
from .checklist import digest
from .voron_checklist import build


def build_tree(plan, library):
    library = Path(library)
    nodes = []
    def node(name, label, steps, children=(), prepared=None, installed=(), directories=()):
        nodes.append({'id': name, 'label': label, 'step_refs': steps.split(),
                      'children': list(children), 'prepared_step_ref': prepared,
                      'installed_step_refs': list(installed),
                      'source_scope_directory_refs': ['directory:' + d for d in directories],
                      'binding_role': 'scope only; not an exclusive instance allocation',
                      'composition_node_ref': None})
    node('printer', 'Complete Voron 0.2 build',
         'prepare-base-parts prepare-rails mechanical-build-review commissioning',
         ['structure', 'motion', 'bed', 'toolhead', 'enclosure'])
    node('structure', 'Frame integration',
         'join-side-frame deck-panel front-preclosure-check front-frame-closure',
         ['rear-z', 'y-rails'], directories=['chassis'])
    node('rear-z', 'Rear frame and moving Z carrier',
         'rear-b-preload rear-frame-loose temporary-square bed-carrier-on-rails tram-z z-endstop-mechanical release-h',
         ['z-rails', 'carrier'], 'tram-z', ['join-side-frame'],
         ['chassis/early-frame', 'chassis/z-endstop', 'xyz-movement-assemblies/z'])
    node('z-rails', 'Z rail support pair', 'z-rail-modules', prepared='z-rail-modules',
         installed=['rear-frame-loose'], directories=['xyz-movement-assemblies/z/rails-carriages', 'chassis/early-frame'])
    node('carrier', 'Stock bed carrier and mount preparation', 'bed-carrier-prep bed-mount-fit',
         prepared='bed-mount-fit', installed=['bed-carrier-on-rails'], directories=['xyz-movement-assemblies/z/bed-carrier'])
    node('y-rails', 'Y rail beam pair', 'y-rail-modules', prepared='y-rail-modules',
         installed=['join-side-frame'], directories=['xyz-movement-assemblies/xy/rails-carriages', 'chassis/early-frame'])
    node('motion', 'Drive, gantry and belt integration', 'lower-nut-check-and-feet z-drive-install',
         ['drives', 'idlers', 'gantry', 'belts'], directories=['xyz-movement-assemblies'])
    node('drives', 'A/B drive pair', 'drive-preassemblies mount-drives', prepared='drive-preassemblies',
         installed=['mount-drives'], directories=['xyz-movement-assemblies/xy/a-drive', 'xyz-movement-assemblies/xy/b-drive'])
    node('idlers', 'A/B idler pair', 'idler-preassemblies mount-idlers', prepared='idler-preassemblies',
         installed=['mount-idlers'], directories=['xyz-movement-assemblies/xy/a-idler', 'xyz-movement-assemblies/xy/b-idler'])
    node('gantry', 'X/XY gantry and braces', 'xy-preassembly xy-integration upper-braces',
         prepared='xy-preassembly', installed=['xy-integration'],
         directories=['xyz-movement-assemblies/xy/x-gantry', 'chassis/upper-braces'])
    node('belts', 'Belt carriage and CoreXY routing', 'belt-carriage-prep route-belts tension-and-travel',
         prepared='belt-carriage-prep', installed=['route-belts'], directories=['xyz-movement-assemblies/xy/belts'])
    node('bed', 'Build plate and cable chain integration',
         'bed-plate-prep bed-functional-integration bed-install bed-chain-travel', prepared='bed-functional-integration',
         installed=['bed-install'], directories=['printing-bed', 'xyz-movement-assemblies/z/drag-chain'])
    node('toolhead', 'Toolhead integration', 'toolhead-functional-integration toolhead-install', ['extruder'],
         'toolhead-functional-integration', ['toolhead-install'], ['toolhead'])
    node('extruder', 'Extruder mechanism', 'extruder-preassembly', prepared='extruder-preassembly',
         installed=['toolhead-functional-integration'], directories=['toolhead/extruder'])
    node('enclosure', 'Mounts, external electrical integration and enclosure',
         'electronics-mounts electrical-integration skirts-and-panels top-hat-install', ['top-hat'], directories=['enclosures'])
    node('top-hat', 'Top hat bench assembly', 'top-hat-preassembly', prepared='top-hat-preassembly',
         installed=['top-hat-install'], directories=['enclosures/device/top-hat'])
    dirs = {json.loads(p.read_text())['id'] for p in library.rglob('assembly.json')}
    for n in nodes:
        for ref in n['source_scope_directory_refs']:
            if ref not in dirs:
                raise ValueError('unknown source directory ' + ref)
    tree = {'schema': SCHEMA, 'root_ref': 'printer', 'plan_sha256': digest(plan),
            'source_library_sha256': sha(library / 'library.json'), 'nodes': nodes,
            'source_records_sha256': library_digest(library),
            'ownership_authority': 'Existing CompositionNode.members_json and source instance owners',
            'scope': 'Workflow projection, not a replacement product BOM or installed configuration',
            'granularity': 'A/B drives, idlers and rail pairs remain grouped until separate recipes are bound'}
    return validate(tree, plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('math_root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    plan = build(args.library)
    tree = build_tree(plan, args.library)
    inventory = audit(args.library, args.math_root)
    run = AssemblyRun(tree, plan, run_id='voron-v02-unstarted')
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in [('plan', plan), ('assembly-tree', tree), ('inventory', inventory), ('progress-current', run.snapshot())]:
        (args.output / (name + '.json')).write_text(json.dumps(data, indent=2) + '\n')
    lines = ['Voron 0.2 assembly workflow tree',
             'Current run: no physical work or simulation completion recorded.',
             'Indented groups describe work, not part ownership; cross-branch dependencies remain in plan.json.', '']
    def show(ref, indent=''):
        n = run.nodes[ref]
        lines.append(indent + n['label'] + ' [' + ref + ']')
        for step in n['step_refs']:
            lines.append(indent + '  [ ] ' + step)
        for child in n['children']:
            show(child, indent + '  ')
    show('printer')
    (args.output / 'ASSEMBLY-TREE.txt').write_text('\n'.join(lines) + '\n')
    graph = ['flowchart TD']
    for step in plan['steps']:
        key = step['id'].replace('-', '_')
        graph.append(f'  {key}["{step["label"]}"]')
        for dep in step['requires']:
            graph.append(f'  {dep.replace("-", "_")} --> {key}')
    (args.output / 'assembly-steps.mmd').write_text('\n'.join(graph) + '\n')
    print(json.dumps({'tree_nodes': len(tree['nodes']), 'steps': len(plan['steps']),
                      'objects': inventory['object_counts'], 'math_asset_files': len(inventory['math_assets']),
                      'unique_named_math_row_contents': inventory['distinct_named_math_row_contents'],
                      'shape_bound_parts': inventory['parts_with_shape_ref'],
                      'material_bound_parts': inventory['parts_with_material_ref'],
                      'solved_placements': inventory['parts_with_solved_placement']}, indent=2))


if __name__ == '__main__':
    main()
