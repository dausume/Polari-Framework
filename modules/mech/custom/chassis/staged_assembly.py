"""Repeatable bottom-up assembly review, bound to authoritative composition.

This is an executable presentation approach, not a physical assembly solver.
Composition membership and the manual checklist remain independent authorities.
"""
from dataclasses import dataclass, asdict
from pathlib import Path
import argparse
import hashlib
import json
import math


def read(path):
    return json.loads(Path(path).read_text())


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@dataclass(frozen=True)
class PrescribedAssemblyMotion:
    """Rigid translation of one component or completed child output, in mm.

    p(t) = p_source + offset * (1 - smoothstep(t/duration)).
    Source orientation is retained. Offset is an exploded-view presentation
    choice; it is NOT an insertion axis, collision-free path or solver output.
    """
    name: str
    moving_instance_refs: tuple
    offset_mm: tuple
    start_seconds: float
    duration_seconds: float

    def __post_init__(self):
        if not self.moving_instance_refs or len(set(self.moving_instance_refs)) != len(self.moving_instance_refs):
            raise ValueError('unique nonempty moving set required')
        if len(self.offset_mm) != 3 or not all(math.isfinite(v) for v in self.offset_mm):
            raise ValueError('finite xyz offset required')
        if not math.isfinite(self.start_seconds) or self.start_seconds < 0 or not math.isfinite(self.duration_seconds) or self.duration_seconds <= 0:
            raise ValueError('invalid motion times')

    def offset(self, seconds):
        if not math.isfinite(seconds):
            raise ValueError('nonfinite sample time')
        u = max(0., min(1., (seconds-self.start_seconds)/self.duration_seconds))
        f = 1-u*u*(3-2*u)
        return tuple(v*f for v in self.offset_mm)

    def record(self):
        return dict(asdict(self), schema='polari.prescribed-assembly-motion.v1',
                    object_type='PrescribedMotion', motion_kind='rigid-exploded-translation',
                    time_law='smoothstep', coordinates='source-world', units='mm,s',
                    path_qualification='presentation-only', simulation_result_ref=None,
                    physical_step_completion_effects={})


def compile_package(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    model = read(source/'model.json')
    tree = read(source/model['tree_ref'])
    nodes = {}
    for p in (source/'composition/nodes').glob('*.json'):
        n = read(p); nodes[n['id']] = n
    bindings = {}
    components = {}
    for p in (source/'bindings/occurrences').glob('*.json'):
        b = read(p); mesh = next(r for r in b['representations'] if r['kind'] == 'mesh')
        if sha(source/mesh['asset']['path']) != mesh['asset']['sha256']:
            raise ValueError('asset hash mismatch')
        if mesh['frame']['transform_policy'] != 'world-mesh-identity':
            raise ValueError('unsupported mesh frame')
        bindings[b['instance_ref']] = {'instance_ref': b['instance_ref'], 'component_ref': b['component_ref'],
                                     'asset': mesh['asset'], 'source_binding_ref': str(p.relative_to(source))}
        components[b['component_ref']] = b['instance_ref']
    labels = {}
    for p in (source/'sources/asset-indices').glob('*.json'):
        for b in read(p).get('geometry_bindings', []):
            labels[b['instance_ref']] = ' / '.join(b.get('source_label_path', []))
    for ref, b in bindings.items():
        b['label'] = labels.get(ref, ref)
    stages = {}; visiting = set(); order = []; assigned = []
    def visit(ref):
        if ref in visiting:
            raise ValueError('composition cycle')
        if ref in stages:
            raise ValueError('shared composition node needs explicit occurrence identity')
        visiting.add(ref)
        n = nodes[ref]; row = n['row']; members = json.loads(row['members_json'])
        children = []; direct = []; motion_groups = []
        for m in members:
            if m['quantity'] != 1:
                raise ValueError('quantity expansion requires explicit occurrence identities')
            if m['kind'] == 'node':
                visit(m['ref']); children.append(m['ref'])
                if stages[m['ref']]['output_instance_refs']:
                    motion_groups.append(stages[m['ref']]['output_instance_refs'])
            elif m['kind'] == 'component':
                inst = components[m['ref']]; direct.append(inst); assigned.append(inst)
                motion_groups.append([inst])
            else:
                raise ValueError('unknown composition member kind')
        output = direct + [i for child in children for i in stages[child]['output_instance_refs']]
        if len(output) != len(set(output)):
            raise ValueError('duplicate occurrence in stage output')
        directory = row['display_name']
        scopes = [w for w in tree['nodes'] if 'directory:'+directory in w['source_scope_directory_refs']]
        if ref.endswith('-root'):
            scopes = [w for w in tree['nodes'] if w['id'] == 'printer']
        gaps = ([ref] if not members else []) + [g for c in children for g in stages[c]['unbound_branch_refs']]
        motions = []
        for k, group in enumerate(motion_groups):
            angle = k * math.pi * (3-math.sqrt(5))
            # Parent stages move completed child modules rigidly; leaves move parts.
            radius = 90 if children else 35
            offset = (radius*math.cos(angle), radius*math.sin(angle), 35+12*(k%3))
            start = .6 + (k/max(1,len(motion_groups)-1))*2.4
            motions.append(PrescribedAssemblyMotion(ref+':motion:'+str(k), tuple(group), offset, start, 1.8).record())
        stage = {'schema':'polari.assembly-review-stage.v1', 'id':ref,
                 'label':directory, 'kind':'integration' if children else 'preassembly',
                 'composition_node_ref':ref, 'child_stage_refs':children,
                 'direct_instance_refs':direct, 'output_instance_refs':output,
                 'workflow_node_refs':[w['id'] for w in scopes],
                 'checklist_step_refs':list(dict.fromkeys(s for w in scopes for s in w['step_refs'])),
                 'unbound_branch_refs':gaps, 'geometry_status':'unbound' if not output else ('partial' if gaps else 'bound-source-snapshot'),
                 'physical_readiness':'unqualified', 'visualization_phase':'phased-composition',
                 'real_assembly_method_ref':None, 'geometry_proof_status':'not-assessed', 'duration_seconds':6,
                 'motion_approach_ref':'approaches/'+ref+'.json',
                 'source_definition_revision':model['definition_revision']}
        stages[ref] = stage
        write(destination/('stages/integrations' if children else 'stages/preassemblies')/(ref+'.json'),stage)
        write(destination/'approaches'/(ref+'.json'), {'schema':'polari.assembly-review-approach.v1',
              'stage_ref':ref,'motions':motions, 'physical_step_completion_effects':{},
              'simulation_result_refs':[], 'checklist_policy':'References only; playback never completes checklist steps.'})
        visiting.remove(ref); order.append(ref)
    root = tree.get('composition_root_ref','voron-v02-directory-root')
    visit(root)
    if set(assigned) != set(bindings) or len(assigned) != len(bindings):
        raise ValueError('composition must allocate each bound occurrence exactly once')
    import os
    index = {'schema':'polari.repeatable-assembly-review.v1','root_stage_ref':root,
             'source_package_ref':os.path.relpath(source,destination),
             'source_model_sha256':sha(source/'model.json'),
             'source_definition_revision':model['definition_revision'],
             'workflow_tree_ref':'workflow/assembly-tree.json','checklist_ref':'workflow/plan.json',
             'stage_index':{r:('stages/integrations/' if stages[r]['kind']=='integration' else 'stages/preassemblies/')+r+'.json' for r in order},
             'bottom_up_order':order,'occurrences_ref':'bindings/occurrences.json',
             'physical_completion_verified':False,
             'visualization_phase':'phased-composition', 'real_assembly_method_ref':None,
             'source_coverage':'full-pinned-CAD-display' if model['schema']=='polari.source-display-package.v1' else 'partial-source-snapshot',
             'limits':['Source CAD coverage does not establish complete manufacturing hardware or physical assemblability.',
                       'Exploded translations are presentation choices, not verified installation paths.',
                       'Composition order is not a substitute for checklist dependency order.']}
    write(destination/'workflow/assembly-tree.json',tree)
    write(destination/'workflow/plan.json',read(source/model['plan_ref']))
    write(destination/'bindings/occurrences.json',bindings)
    write(destination/'index.json',index)
    validate(destination)
    return index


def validate(package):
    package = Path(package); index = read(package/'index.json')
    source = (package/index['source_package_ref']).resolve()
    if sha(source/'model.json') != index['source_model_sha256']:
        raise ValueError('stale source package')
    bindings = read(package/index['occurrences_ref']); stages = {}; done = set()
    source_model = read(source/'model.json')
    component_instances = {b['component_ref']: ref for ref,b in bindings.items()}
    known_steps = {s['id'] for s in read(package/index['checklist_ref'])['steps']}
    for ref in index['bottom_up_order']:
        s = read(package/index['stage_index'][ref]); stages[ref] = s
        if s.get('visualization_phase','phased-composition') != 'phased-composition' or s.get('real_assembly_method_ref') is not None:
            raise ValueError('phased visualization cannot claim a real assembly method')
        if s['id'] != ref or s['source_definition_revision'] != source_model['definition_revision']:
            raise ValueError('stage identity or revision mismatch')
        canonical = read(source/source_model['object_index'][ref])
        members = json.loads(canonical['row']['members_json'])
        canonical_children = [m['ref'] for m in members if m['kind']=='node']
        canonical_direct = [component_instances[m['ref']] for m in members if m['kind']=='component']
        if s['child_stage_refs'] != canonical_children or s['direct_instance_refs'] != canonical_direct:
            raise ValueError('stage diverges from authoritative composition')
        if not set(s['checklist_step_refs']) <= known_steps:
            raise ValueError('unknown checklist reference')
        if not set(s['child_stage_refs']) <= done:
            raise ValueError('stage dependency order violated')
        expected = s['direct_instance_refs'] + [i for c in s['child_stage_refs'] for i in stages[c]['output_instance_refs']]
        if expected != s['output_instance_refs'] or len(expected) != len(set(expected)):
            raise ValueError('stage output membership mismatch')
        a = read(package/s['motion_approach_ref'])
        if a['stage_ref'] != ref:
            raise ValueError('approach belongs to another stage')
        if a['physical_step_completion_effects'] or a['simulation_result_refs']:
            raise ValueError('review cannot assert simulation/physical effects')
        moving = []
        for record in a['motions']:
            motion = PrescribedAssemblyMotion(**{k:tuple(record[k]) if k in ('moving_instance_refs','offset_mm') else record[k] for k in PrescribedAssemblyMotion.__dataclass_fields__})
            if json.loads(json.dumps(motion.record())) != record:
                raise ValueError('motion semantics changed')
            moving.extend(motion.moving_instance_refs)
        expected_groups = [[r] for r in s['direct_instance_refs']] + [stages[c]['output_instance_refs'] for c in s['child_stage_refs'] if stages[c]['output_instance_refs']]
        actual_groups = [m['moving_instance_refs'] for m in a['motions']]
        if sorted(tuple(sorted(g)) for g in expected_groups) != sorted(tuple(sorted(g)) for g in actual_groups):
            raise ValueError('child output must move as one rigid group')
        if sorted(moving) != sorted(expected):
            raise ValueError('motion coverage mismatch')
        done.add(ref)
    if set(stages[index['root_stage_ref']]['output_instance_refs']) != set(bindings):
        raise ValueError('root coverage mismatch')
    for b in bindings.values():
        if sha(source/b['asset']['path']) != b['asset']['sha256']:
            raise ValueError('asset changed')
    return index, stages


def definition_digest(package):
    package = Path(package)
    paths = [package/'index.json']
    for directory in ('stages','approaches','bindings','workflow'):
        paths.extend((package/directory).rglob('*.json'))
    payload = [(str(p.relative_to(package)),sha(p)) for p in sorted(paths)]
    return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def start_run(package, run_id, target=None):
    """Create an isolated replay request; never overwrite an earlier run."""
    if not run_id or not all(c.isalnum() or c in '-_' for c in run_id):
        raise ValueError('run_id must contain only letters, numbers, - or _')
    request = replay(package,target)
    directory = Path(package)/'runs'/run_id
    directory.mkdir(parents=True,exist_ok=False)
    write(directory/'replay.json',dict(request,run_id=run_id))
    write(directory/'progress.json',{'run_id':run_id,'definition_digest':request['definition_digest'],
          'lane':'presentation','events':[], 'reviewed_stage_refs':[],
          'physical_step_completion_effects':{},'simulation_result_refs':[]})
    return request


def load_run(package, run_id):
    if not run_id or not all(c.isalnum() or c in '-_' for c in run_id):
        raise ValueError('invalid run id')
    validate(package)
    request = read(Path(package)/'runs'/run_id/'replay.json')
    if request['definition_digest'] != definition_digest(package):
        raise ValueError('run definitions changed; explicit new run required')
    return request


def replay(package, target=None):
    """Select a complete prerequisite subtree; never mutate a physical build run."""
    index, stages = validate(package)
    target = target or index['root_stage_ref']
    if target not in stages:
        raise ValueError('unknown target stage')
    needed = set()
    def visit(ref):
        for child in stages[ref]['child_stage_refs']: visit(child)
        needed.add(ref)
    visit(target)
    return {'schema':'polari.assembly-review-replay.v1', 'target_stage_ref':target,
            'stage_refs':[r for r in index['bottom_up_order'] if r in needed],
            'source_definition_revision':index['source_definition_revision'],
            'definition_digest':definition_digest(package),
            'lane':'presentation', 'physical_step_completion_effects':{},
            'simulation_result_refs':[], 'reviewed_stage_refs':[]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['compile','validate','replay','start'])
    parser.add_argument('--run-id'); parser.add_argument('package'); parser.add_argument('--source'); parser.add_argument('--target'); parser.add_argument('--output')
    args = parser.parse_args()
    if args.action == 'compile':
        result = compile_package(args.source,args.package)
    elif args.action == 'validate':
        result = {'valid':True,'stages':len(validate(args.package)[1])}
    elif args.action == 'start':
        result = start_run(args.package,args.run_id,args.target)
    else:
        result = replay(args.package,args.target)
    if args.output: write(args.output,result)
    else: print(json.dumps(result,indent=2))
