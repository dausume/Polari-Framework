"""Source-observed idler seating and drive stacks using the existing process engine.

Coaxial surfaces identify candidates, never thread engagement or a qualified fit.
"""
import copy
import itertools
from . import axial_stack, process, rail_mounting
from .source_slider import require, number
from .representation_bindings import _rigid

SCHEMA = 'polari.xy-module-candidate-recipe.v1'


def coaxial(left, right):
    axis=right['axis']; delta=[x-y for x,y in zip(left['center_mm'],right['center_mm'])]
    dot=sum(x*y for x,y in zip(delta,axis))
    return abs(abs(sum(x*y for x,y in zip(left['axis'],axis)))-1)<1e-7 and sum((x-dot*y)**2 for x,y in zip(delta,axis))<1e-12


def build(observation, assembly_ref):
    n = copy.deepcopy(observation)
    kind, side = n['kind'], n['side']
    require(kind in ('idler', 'drive') and side in ('A', 'B'), 'Unknown XY module')
    members = n['members']; by = {m['instance_ref']: m for m in members}
    require(len(by) == len(members) == (11 if kind == 'idler' else 43), 'Source membership mismatch')
    for m in members:
        require(len(m['source_sha256']) == 64 and all(c in '0123456789abcdef' for c in m['source_sha256']), 'Invalid source pin')
        for c in m['cylinders']:
            require(number(c['radius_mm']) > 0, 'Invalid cylinder')
            require(len(c['axis']) == len(c['center_mm']) == 3, 'Invalid axis frame')
            require(abs(sum(number(x)**2 for x in c['axis'])-1) < 1e-7, 'Nonunit axis')
            for x in c['center_mm']: number(x)
    expected_pairs = {frozenset((a['instance_ref'], b['instance_ref'])) for a,b in itertools.combinations(members,2)
                      if kind == 'idler' or any(m['role'] in ('bearing','stack-shim','printed-spacer') for m in (a,b))}
    require(len(n['pairs']) == len(expected_pairs) and {frozenset((p['a'],p['b'])) for p in n['pairs']} == expected_pairs, 'Incomplete contact observations')
    for p in n['pairs']:
        require(number(p['common_mm3']) >= 0 and number(p['distance_mm']) >= 0, 'Invalid contact observation')
    require(len(n['stacks']) == (1 if kind == 'idler' else 3), 'Missing source stacks')
    plans=[]; seen=set()
    for stack in n['stacks']:
        _rigid(stack['frame_to_world']); layers=stack['layers']
        require([l['role'] for l in layers] == ['stack-shim','bearing','bearing','stack-shim'], 'Unexpected source layers')
        for l in layers:
            ref=l['instance_ref']; require(ref in by and ref not in seen, 'Unknown or repeated layer'); seen.add(ref)
            require(l['role']==by[ref]['role'] and l['source_sha256']==by[ref]['source_sha256'], 'Stale layer binding')
            require(l['solids']==by[ref]['solids']==(2 if l['role']=='bearing' else 1), 'Ring/occurrence mismatch')
        ideal=axial_stack.plan(scenario_id=stack['id'],units='mm',bottom_datum_mm=number(layers[0]['axial_interval_mm'][0]),
            layers=[dict(id=l['instance_ref'],thickness_mm=4 if l['role']=='bearing' else .5,orientation='forward') for l in layers])
        for l,p in zip(layers,ideal['layers']):
            require(len(l['axial_interval_mm'])==2 and max(abs(number(x)-y) for x,y in zip(l['axial_interval_mm'],p['interval_mm']))<1e-6, 'Noncontiguous or changed source stack')
        # Envelope orientation is not a measured flange orientation.
        ideal['source_frame_to_world']=stack['frame_to_world']; ideal['flange_orientation_qualified']=False
        matches=stack['coaxial_members']; require(len({m['instance_ref'] for m in matches})==len(matches), 'Duplicate coaxial member')
        for match in matches:
            require(match['instance_ref'] in by and match['role']==by[match['instance_ref']]['role'], 'Unknown coaxial member')
            cylinders={c['face_index']:c for c in by[match['instance_ref']]['cylinders']}
            require(bool(match['coaxial_face_indices']) and set(match['coaxial_face_indices'])<=set(cylinders), 'Missing coaxial face')
            origin=[row[3] for row in stack['frame_to_world'][:3]]; axis=[row[2] for row in stack['frame_to_world'][:3]]
            for index in match['coaxial_face_indices']:
                c=cylinders[index]; delta=[x-y for x,y in zip(c['center_mm'],origin)]; dot=sum(x*y for x,y in zip(delta,axis))
                require(abs(abs(sum(x*y for x,y in zip(c['axis'],axis)))-1)<1e-7 and sum((x-dot*y)**2 for x,y in zip(delta,axis))<1e-12, 'Noncoaxial candidate')
        axis_record=dict(center_mm=[row[3] for row in stack['frame_to_world'][:3]],axis=[row[2] for row in stack['frame_to_world'][:3]])
        expected={m['instance_ref']: [c['face_index'] for c in m['cylinders'] if coaxial(c,axis_record)] for m in members if m['instance_ref'] not in {l['instance_ref'] for l in layers}}
        expected={ref:faces for ref,faces in expected.items() if faces}
        require({m['instance_ref']:m['coaxial_face_indices'] for m in matches}==expected,'Incomplete coaxial mapping')
        plans.append(ideal)
    require(seen=={m['instance_ref'] for m in members if m['role'] in ('bearing','stack-shim')}, 'Unmapped stack member')
    interfaces=[]
    for a,b in itertools.combinations(members,2):
        faces=[dict(a_face=x['face_index'],b_face=y['face_index'],a_radius_mm=x['radius_mm'],b_radius_mm=y['radius_mm']) for x in a['cylinders'] for y in b['cylinders'] if coaxial(x,y)]
        if faces: interfaces.append(dict(a=a['instance_ref'],b=b['instance_ref'],coaxial_faces=faces,qualification='candidate only; axial engagement unverified'))
    stack_mappings=[]
    for stack in n['stacks']:
        axles=[m['instance_ref'] for m in stack['coaxial_members'] if m['role']=='long-screw']
        require(len(axles)==1,'Source stack needs one mapped axle candidate')
        stack_mappings.append(dict(stack_id=stack['id'],axle_ref=axles[0],receiver_refs=[m['instance_ref'] for m in stack['coaxial_members'] if m['role']=='nut-receiver'],spacer_refs=[m['instance_ref'] for m in stack['coaxial_members'] if m['role']=='printed-spacer']))
    axle_groups={}
    for mapping in stack_mappings:axle_groups.setdefault(mapping['axle_ref'],[]).append(mapping['stack_id'])
    seating=[p for p in n['pairs'] if p['distance_mm']<1e-6 and ((by[p['a']]['role'].startswith('printed-') and by[p['b']]['role'] in ('stack-shim','printed-spacer','printed-upper')) or (by[p['b']]['role'].startswith('printed-') and by[p['a']]['role'] in ('stack-shim','printed-spacer','printed-upper')))]
    receiver_fasteners=[];cam_fasteners=[]
    for pair in interfaces:
        a,b=by[pair['a']],by[pair['b']]
        if {a['role'],b['role']}=={'long-screw','nut-receiver'}:receiver_fasteners.append(dict(screw_ref=a['instance_ref'] if a['role']=='long-screw' else b['instance_ref'],receiver_ref=a['instance_ref'] if a['role']=='nut-receiver' else b['instance_ref']))
        if {a['role'],b['role']}=={'printed-cam-lock','brace-end-screw-candidate'}:cam_fasteners.append(dict(cam_ref=a['instance_ref'] if a['role']=='printed-cam-lock' else b['instance_ref'],screw_ref=a['instance_ref'] if a['role']=='brace-end-screw-candidate' else b['instance_ref']))
    if kind=='idler':
        require(len(receiver_fasteners)==len(cam_fasteners)==1,'Idler receiver/cam mapping incomplete')
        require(receiver_fasteners[0]['screw_ref'] not in axle_groups,'Receiver screw must remain distinct from bearing axle')
    else:
        require(sorted(map(len,axle_groups.values()))==[1,2], 'Drive source two-axle topology changed')
        require(sum(bool(m['spacer_refs']) for m in stack_mappings)==1,'Drive printed spacer mapping changed')
    prefix='xy-module:' +kind+':'+side; ops=[]; gates=[]
    def refs(*roles): return [m['instance_ref'] for m in members if m['role'] in roles]
    def add(name, opkind, parts, description):
        require(bool(parts), 'Operation has no source members')
        oid=prefix+':'+name; eid=oid+':evidence'
        ops.append(dict(id=oid,kind=opkind,requires=[ops[-1]['id']] if ops else [],part_refs=parts,
            preconditions={prefix+':stage':ops[-1]['id'] if ops else 'unstarted'},effects={prefix+':stage':oid},
            evidence=dict(description=description,native_revision=rail_mounting.digest(n)),required_evidence=[eid]))
        gates.append(dict(id=eid,status='unverified',report_ref=None))
    add('reconcile-source','inspect',list(by),'Resolve source two-washer 9 mm stack versus three-shim 9.5 mm alternative; no extra occurrence or accepted substitute.')
    if kind=='idler':
        add('prepared-stack','inspect',refs('bearing','stack-shim'),'Require separately prepared source stack, flange orientation and washer/shim decision.')
        add('receiver','position',refs('nut-receiver','printed-lower','printed-upper'),'Verify mapped receiver, capture orientation and insertion access before body closure.')
        add('lower-seat','position',refs('printed-lower','bearing','stack-shim'),'Position stack at source lower-body seat; qualify actual clearance and seating independently of nominal contact.')
        add('axle','insert',list(axle_groups)+refs('printed-lower','printed-upper','bearing'),'Insert mapped bearing axle candidate; no source hex-nut receiver lies on this axis. Qualify body receiver, path and actual tool.')
        add('receiver-fastener','engage',[receiver_fasteners[0]['screw_ref'],receiver_fasteners[0]['receiver_ref']],'Engage the separate mapped long screw and hex nut; qualify capture, actual thread engagement and tool access.')
        add('upper-seat','close',refs('printed-upper','printed-lower'),'Close source upper/lower bodies; verify retained stack and no binding.')
        add('cam-position','position',refs('printed-cam-lock','brace-end-screw-candidate'),'Identify cam pivot/fastener and open pose; source pose alone does not establish cam motion.')
        add('cam-engage','engage',refs('printed-cam-lock','brace-end-screw-candidate','long-screw'),'Qualify actual cam sweep, engagement, tool access and locking against frame; no angle or torque inferred.')
    else:
        for i,stack in enumerate(n['stacks']):
            add('stack-'+str(i+1),'position',[l['instance_ref'] for l in stack['layers']],'Prepare observed four-layer stack; verify flange orientation, axle/receiver, insertion and rotation.')
        add('spacer-seat','position',refs('printed-spacer','printed-lower','printed-upper'),'Verify source printed spacer interfaces independently of bearing washers; do not substitute non-equivalent mathematical spacer.')
        add('stack-seats','inspect',refs('bearing','stack-shim','printed-spacer','long-screw','nut-receiver'),'Qualify all three stack seats and axle/receiver candidates; other drive hardware and motor/tensioner assembly remain separate.')
    add('inspect-module','inspect',list(by),'Verify seating, retention, preload and free rotation with actual tools and physical evidence; candidate remains uninstalled.')
    ops[-1]['effects'][prefix+':prepared_plan']=True
    recipe=dict(schema=process.SCHEMA,assembly_ref=assembly_ref,part_refs=list(by),initial_facts={prefix+':stage':'unstarted',prefix+':prepared_plan':False,prefix+':installed':False},operations=ops)
    process.validate(recipe)
    return dict(schema=SCHEMA,module_id=prefix,side=side,kind=kind,inputs=dict(native=n,assembly_ref=assembly_ref),revision=rail_mounting.digest(dict(native=n,assembly_ref=assembly_ref)),
                stack_plans=plans,interface_candidates=interfaces,stack_hardware_mapping=stack_mappings,axle_stack_groups=axle_groups,receiver_fasteners=receiver_fasteners,cam_fasteners=cam_fasteners,nominal_seating_pairs=seating,recipe=recipe,evidence_requirements=gates,execution_ready=False,installed=False,prepared=False,
                washer_shim_resolution='unresolved',manual_based_alternative=dict(shims=3,total_envelope_mm=9.5,accepted=False),
                limits=['Coaxial faces and nominal source contacts are candidate interfaces only','No physical fit, insertion, thread engagement, cam sweep, preload or rotation qualification','Drive motor, tensioner and full module assembly remain separate'])


def validate(definition):
    i=definition['inputs']
    require(definition==build(i['native'],i['assembly_ref']), 'Changed XY module definition; rebuild required')
