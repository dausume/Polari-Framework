"""Adapt the validated Voron mechanical package to the shelf assembly and routing rows.

POLARI_VORON_PACKAGE_DIR identifies an administrator-selected local package.
The package owns source identities. Imported rows belong to a new, immutable
build revision; the STEP transform lives on the occurrence, exactly once.
"""
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path


VERSION = 'voron-build-1'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def package_root():
    root = os.environ.get('POLARI_VORON_PACKAGE_DIR')
    if not root:
        raise ValueError('Set POLARI_VORON_PACKAGE_DIR to the mechanical assembly package')
    return Path(root).resolve(strict=True)


def asset_path(asset):
    ext = {'FreeCAD': '.fcstd', 'STEP': '.step'}[asset['format']]
    sha = asset['sha256']
    if len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
        raise ValueError('Invalid native asset digest')
    root = package_root()
    path = (root/'assets'/(sha+ext)).resolve(strict=True)
    if not path.is_relative_to(root/'assets') or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError('Native asset is outside the package or its digest has changed')
    return path


def project(root):
    from mech.custom.chassis.assembly_package import load_package
    from mech.custom.parametric_assembly import quaternion
    from mech.custom.assembly_steps import routing_name
    model, bindings, plan, tree = load_package(root)
    def read(relative):
        return json.loads((root/relative).read_text())
    revision = digest([VERSION,model['definition_revision'],plan,tree])
    prefix = 'voron-v02@' + revision[:16]
    rows = defaultdict(list)
    objects = {ref:read(path)['row'] for ref,path in model['object_index'].items()}
    def name(kind, ref):
        return prefix+'/'+kind+'/'+ref
    source_assemblies = {objects[i]['assembly_ref'] for i in bindings}
    if len(source_assemblies) != 1:
        raise ValueError('Expected a single mechanical package assembly')
    assembly = objects[source_assemblies.pop()]
    for ref,row in objects.items():
        if 'members_json' in row:
            members = json.loads(row['members_json'])
            for m in members:
                if m['ref'] not in objects:
                    raise ValueError('Unresolved composition member '+m['ref'])
                m['ref'] = name('node' if m['kind']=='node' else 'component',m['ref'])
            rows['CompositionNode'].append(dict(row,name=name('node',ref),members_json=encoded(members)))
    rows['MechAssembly'].append(dict(assembly,name=prefix,kind='printer',node_ref=name('node',assembly['node_ref']),
        display_name='Voron 0.2 mechanical build',generator=VERSION,generator_version=VERSION,
        parameters_json=encoded(dict(source_revision=model['definition_revision'],source_parameters=json.loads(
            assembly['parameters_json']), workflow_root=tree['root_ref'], method_status='source-checklist')),
        provenance_id=revision))
    variants = {}
    for ref,b in bindings.items():
        native = next(rep for rep in b['representations'] if rep['kind']=='native-cad')
        if native['unit_scale_to_component'] != 1 or native['frame']['transform_policy'] != 'scale-then-rigid':
            raise ValueError('Unsupported native frame for '+ref)
        source = objects[ref]
        source_pose = json.loads(source['placement_json'])
        if source_pose['origin'] != [0,0,0] or source_pose['rotation'] != [1,0,0,0]:
            raise ValueError('Expected identity source-world occurrence '+ref)
        spec = dict(format=native['asset']['format'],sha256=native['asset']['sha256'],object_ref=native.get('object_ref',''))
        var = name('variant', b['variant_ref']+'-'+digest(spec)[:12])
        dims = dict(native=spec)
        if b.get('analytic_profile_asset'):
            profile = read(b['analytic_profile_asset']['path'])
            dims.update(profile_asset=b['analytic_profile_asset'], extrusion=profile['recipe']['extrusion'],
                        profile_scope=profile['comparison']['scope'])
        variants[var] = dict(objects[b['variant_ref']],name=var,source_kind='library',
            source_ref='voron-native:'+b['variant_ref'],dims_json=encoded(dims),
            notes='Pinned source geometry. Material, purchased identity and mechanical interfaces unresolved.')
        comp = name('component',b['component_ref'])
        rows['PartComponentDefinition'].append(dict(objects[b['component_ref']],name=comp))
        transform = native['frame']['to_component']
        pose = dict(origin=[row[3] for row in transform[:3]],rotation=quaternion([row[:3] for row in transform[:3]]),
                    placement_basis='given')
        rows['MechPartInstance'].append(dict(source,name=name('part',ref),assembly_ref=prefix,
            component_ref=comp,variant_ref=var,placement_json=encoded(pose),notes=encoded(dict(
                source_occurrence=ref,source_variant=b['variant_ref'],binding=model['occurrence_binding_index'][ref]))))
    rows['MechPartVariant'] = list(variants.values())

    routes = {n['id']:routing_name(prefix,n['id'],revision[:12]) for n in tree['nodes']}
    steps = {s['id']:s for s in plan['steps']}
    milestones = {s:routes[n['id']]+'/milestone/'+s for n in tree['nodes'] for s in n['step_refs']}
    parent = {c:n['id'] for n in tree['nodes'] for c in n['children']}
    def operation(rn, key, seq, title, kind, inputs, source, deps, gaps):
        rows['RoutingOperation'].append(dict(name=key,display_name=title,routing_ref=rn,sequence=seq,kind=kind,
            summary=title,join_inputs_json=encoded(inputs),provenance_id=revision,is_prior=True,
            notes=encoded(dict(source=source,requires_operations=deps))))
        rows['MechAssemblyOperation'].append(dict(name=key,routing_operation_ref=key,proof_ref='',
            checks_json=encoded(dict(level='source-plan',grade='unverified',checks=[
                dict(name=k,verdict='gap') for k in ('path','fit','mobility','stability')],source_requirements=gaps)),
            provenance_id=revision,is_prior=True))

    for node in tree['nodes']:
        uid = node['id']
        rn = routes[uid]
        rows['RoutingDefinition'].append(dict(name=rn,display_name=node['label'],variant_ref=prefix,per_unit='assembly',
            provenance_id=revision,is_prior=True,notes=encoded(dict(source_node=uid,
                parent=routes.get(parent.get(uid)),children=[routes[c] for c in node['children']],
                scope_directory_refs=node['source_scope_directory_refs'],scope_is_exclusive=False))))
        seq = 0
        detail = node.get('detailed_recipe_ref')
        ops = []
        if detail:
            ops = read(model['detailed_recipe_index'][detail])['definition']['recipe']['operations']
        local = {op['id']:rn+'/detail/'+op['id'] for op in ops}
        detail_deps = [milestones[k] for sid in node['step_refs'] for k in steps[sid]['requires']]
        for op in ops:
            seq += 1
            inputs = [name('part',i) for i in op['part_refs']]
            if not set(op['part_refs']) <= bindings.keys():
                raise ValueError('Unresolved detailed step input '+op['id'])
            operation(rn,local[op['id']],seq,op['evidence'].get('description',op['id']),
                      {'engage':'join','insert':'join','close':'join'}.get(op['kind'],op['kind']),inputs,op,
                      [local[i] for i in op['requires']] or detail_deps,op.get('required_evidence',[]))
        for sid in node['step_refs']:
            seq += 1
            step = steps[sid]
            deps = [milestones[k] for k in step['requires']]
            if ops:
                deps += list(local.values())
            operation(rn,milestones[sid],seq,step['label'],'milestone',[],step,deps,step.get('qualification_needed',[]))
    report = dict(revision=revision,assembly=prefix,counts={k:len(v) for k,v in rows.items()},
                  source_product_definitions=len({b['variant_ref'] for b in bindings.values()}),
                  analytic_profile_occurrences=sum(bool(b.get('analytic_profile_asset')) for b in bindings.values()),
                  source_milestones=len(steps), geometry_status='source geometry referenced',
                  method_status='source checklist; physical joint graph and qualified step proofs pending',
                  open_inputs=['purchased BOM reconciliation','material and manufacturing routes','mass and cost',
                               'joint features and grounding','tool access, tolerance and load cases'])
    return rows, report


def record_build(manager, **_):
    from mech.custom.library_rows import _persist, _put
    from composition.node_basis import CompositionNode
    from composition.component_basis import PartComponentDefinition
    from composition.routing_basis import RoutingDefinition, RoutingOperation
    from mech.mech_assembly_basis import MechAssembly, MechPartInstance
    from mech.mech_catalog_basis import MechPartVariant
    from mech.mech_route_basis import MechAssemblyOperation
    classes = {c.__name__:c for c in (CompositionNode,PartComponentDefinition,RoutingDefinition,RoutingOperation,
                                       MechAssembly,MechPartInstance,MechPartVariant,MechAssemblyOperation)}
    try:
        rows,report = project(package_root())
    except (OSError,ValueError,KeyError) as exc:
        return dict(ok=False,error=str(exc))
    for cls, records in rows.items():
        for row in records:
            _put(manager,classes[cls],row)
    _persist(manager,'mech-voron-build')
    return dict(ok=True,**report)
