"""Source A/B idler layer recipes; washer/shim reconciliation stays unresolved."""
import copy
from . import axial_stack, process, rail_mounting
from .source_slider import require,number


def build(observation,assembly_ref):
    n=copy.deepcopy(observation);side=n['side'];require(side in ('A','B'),'Unknown idler side')
    refs=n['member_refs'];require(len(refs)==11 and len(set(refs))==11,'Eleven distinct source module parts required')
    by={b['instance_ref']:b for b in n['bindings']};require(set(by)==set(refs),'Missing member bindings')
    layers=n['layers'];require([l['role'] for l in layers]==['stack-shim','bearing','bearing','stack-shim'],'Unexpected source layer order')
    require(len({l['instance_ref'] for l in layers})==4,'Duplicate layer occurrence')
    for l in layers:
        require(l['instance_ref'] in by,'Unknown layer member')
        b=by[l['instance_ref']];require(l['source_pd']==b['source_pd'] and l['source_sha256']==b['local_native']['asset']['sha256'],'Stale layer source')
        require(l['solids']==(2 if l['role']=='bearing' else 1),'Bearing ring/part distinction changed')
        lo,hi=map(number,l['axial_interval_mm']);expected=4 if l['role']=='bearing' else .5
        require(abs(hi-lo-expected)<1e-7,'Source thickness mismatch')
    datum=layers[0]['axial_interval_mm'][0]
    # Reuse the existing observed four-layer envelope plan; source IDs stay explicit.
    plan,_=axial_stack.idler_scenarios()
    plan['scenario_id']='source-'+side.lower()+'-idler-two-washers'
    from .representation_bindings import _rigid
    _rigid(n['stack_frame_to_world'])
    plan['source_frame_to_world']=n['stack_frame_to_world']
    for measured,ideal in zip(layers,plan['layers']):
        require(max(abs((v-datum)-w) for v,w in zip(measured['axial_interval_mm'],ideal['interval_mm']))<1e-7,'Source layer intervals not contiguous nominal stack')
        ideal['source_instance_ref']=measured['instance_ref'];ideal['source_sha256']=measured['source_sha256']
        if measured['role']=='bearing':
            flange=[c for c in measured['cylinders'] if abs(number(c['radius_mm'])-5.85)<1e-7]
            expected_flange=[ideal['interval_mm'][0],ideal['interval_mm'][0]+1] if ideal['orientation']=='forward' else [ideal['interval_mm'][1]-1,ideal['interval_mm'][1]]
            require(flange and all(max(abs((number(v)-datum)-w) for v,w in zip(c['axial_interval_mm'],expected_flange))<1e-7 for c in flange),'Source bearing flange orientation differs')
    contacts=n['pairwise_contacts'];expected={frozenset((a['instance_ref'],b['instance_ref'])) for i,a in enumerate(layers) for b in layers[i+1:]}
    require(len(contacts)==6 and {frozenset((c['a'],c['b'])) for c in contacts}==expected,'Incomplete pairwise source observations')
    for c in contacts:require(number(c['common_mm3'])>=0 and number(c['distance_mm'])>=0,'Invalid native contact observation')
    prefix='idler-stack:'+side+':'+layers[0]['instance_ref'];gates=[];operations=[]
    def add(name,kind,parts,description,gate):
        oid=prefix+':'+name;eid=prefix+':evidence:'+gate;gates.append(dict(id=eid,status='unverified',report_ref=None))
        operations.append(dict(id=oid,kind=kind,requires=[operations[-1]['id']] if operations else [],part_refs=parts,
            preconditions={prefix+':stage':operations[-1]['id'] if operations else 'unstarted'},effects={prefix+':stage':oid},
            evidence=dict(description=description,native_revision=rail_mounting.digest(n),manual_page=84),required_evidence=[eid]))
    add('reconcile-washers','inspect',refs,'Resolve two source washers versus manual-based three-shim alternative; no missing shim invented.','washer-shim-reconciliation')
    add('verify-components','inspect',[l['instance_ref'] for l in layers],'Check two physical bearings, their retained ring solids and actual layer orientations.','source-stack-identities-orientation')
    for i,l in enumerate(layers):add('place-layer-'+str(i+1),'position',[l['instance_ref']],'Candidate layer positioning relative to observed stack datum; not an insertion path.','layer-'+str(i+1)+'-placement-access')
    add('inspect-prepared-stack','inspect',[l['instance_ref'] for l in layers],'Inspect stack alignment and rotation; printed body, cam-lock and frame installation remain separate.','stack-fit-preload-rotation')
    operations[-1]['effects'][prefix+':prepared_plan']=True
    recipe=dict(schema=process.SCHEMA,assembly_ref=assembly_ref,part_refs=refs,initial_facts={prefix+':stage':'unstarted',prefix+':prepared_plan':False,prefix+':installed':False},operations=operations);process.validate(recipe)
    return dict(schema='polari.idler-source-stack-recipe.v1',revision=rail_mounting.digest(dict(native=n,assembly_ref=assembly_ref)),inputs=dict(native=n,assembly_ref=assembly_ref),module_id=prefix,side=side,
        observed_stack=plan,source_stack_parts=4,bearing_occurrences=2,bearing_ring_solids=4,source_washers=2,
        manual_based_alternative=dict(shims=3,total_envelope_mm=9.5,accepted=False),source_stack_envelope_mm=9,
        recipe=recipe,evidence_requirements=gates,full_idler_module_prepared=False,prepared=False,installed=False,execution_ready=False,
        limits=['Source layer geometry only; no qualified bearing internals/contact model','Seven module members outside the four-layer stack still require their own seating/fastening/cam-lock operations','No approved extra shim, source replacement, torque or physical completion'])


def validate(definition):
    i=definition['inputs'];require(definition==build(i['native'],i['assembly_ref']),'Idler recipe changed; rebuild required')
