"""Manual chassis joint planning, never an installed or physically completed assembly."""
import copy,json,hashlib
from pathlib import Path
from . import process
from .frame_hardware_rows import validate as validate_context


def build(context, audit):
    """Pure structural planning only; use build_pinned for file provenance."""
    validate_context(context)
    process.require(context['source']['upstream_master_sha256']==audit['source_sha256'],'source mismatch')
    bindings={x['source_occurrence_key']:x for x in context['geometry_bindings']}
    requirements={x['id']:x for x in context['manual_unplaced_requirements']}
    process.require(len(requirements)==14,'fourteen unplaced requirements required')
    if 'manual_sha256' in context['source']:
        process.require(context['source']['manual_sha256']==audit['manual_sha256'],'manual identity mismatch')
    joints=audit['manual_blind_corner_joints']
    process.require(len(joints)==14 and {j['id'] for j in joints}==set(requirements),'audit requirement identities mismatch')
    def pages(records):return [{'page':p['page'],'sha256':p['sha256']} for p in records]
    for joint in joints:
        req=requirements[joint['id']]
        process.require(joint['fastener']=='M3x10 BHCS' and type(joint['count']) is int and joint['count']==1,'audit requirement fastener/count mismatch')
        process.require(joint['fastener_source_occurrence'] is None and joint['proposed_pose'] is None and joint.get('planned_instance_ref') is None,'audit requirement was promoted')
        process.require(pages(joint['manual_pages'])==pages(req['manual_pages']) and joint['page_dependencies']==req['page_dependencies'],'audit requirement manual ordering/evidence mismatch')
        pairs={b['role']:b for b in req['beam_pair']}
        for role in ['threaded_end_beam','head_capture_and_access_beam']:
            beam=joint[role];existing=pairs[role]
            process.require(all(beam[key]==existing[key] for key in ['source_occurrence_key','source_pd','manual_designation']),'audit requirement beam pair mismatch')
    ops=[];facts={};used=set();physical=[];stages=[]
    ns='voron.v02.early-frame.'
    def ref(record):
        key=record['source_occurrence_key'];process.require(key in bindings and bindings[key]['source_pd']==record['source_pd'],'source part identity mismatch')
        result=bindings[key]['instance_ref'];used.add(result);return result
    def add(name,kind,depends,refs,pages,description,gates=(),requirement=None):
        id_=ns+name;state=id_+'.plan';facts[state]='unplanned'
        ids=[ns+'evidence.'+name+'.'+gate for gate in gates]
        physical.extend({'id':i,'status':'unverified','report_ref':None} for i in ids)
        evidence={'manual_sha256':audit['manual_sha256'],'manual_pages':copy.deepcopy(pages),'description':description}
        op={'id':id_,'kind':kind,'requires':[ns+d for d in depends],'part_refs':refs,
            'preconditions':{state:'unplanned'},'effects':{state:'planned'},'evidence':evidence,'required_evidence':ids}
        if requirement:op['unplaced_fastener_requirement_ref']=requirement
        ops.append(op);stages.append({'operation_id':id_,'illustration_mode':'source-context highlighting only',
            'part_refs':refs,'unplaced_requirement_ref':requirement,'animated_motion':None,'screw_angle_rad':None,
            'source_pose_is_initial_state':False,'physical_completion_verified':False})
    rear=audit['rear_source_slot_joints'];blind=audit['manual_blind_corner_joints']
    process.require(len(rear)==4 and len(blind)==14,'joint scope changed')
    rearrefs=sorted({ref(j[k]) for j in rear for k in ['B_beam','C_support','screw','nut']})
    add('prepare-rear-B','prepare',[],rearrefs,[27],
        'Plan four B-end M3x10 requirements and four existing M3x6/nut pairs; preload two extra lower-B nuts. Extra reserves are not these four fastening nuts.')
    lower=[];upper=[]
    for j in sorted(rear,key=lambda j:(j['manual_pages'][1]['page'],j['id'])):
        page=j['manual_pages'][1]['page'];name=j['id']
        if page==31 and not upper:
            add('preload-C-before-upper-B','prepare',lower,rearrefs,[30],
                'Plan C support slot reserve preloads before upperB closure;3+3baseline, optionalBowden2 separate.')
        depends=['prepare-rear-B'] if page==28 else ['preload-C-before-upper-B']
        refs=[ref(j[k]) for k in ['B_beam','C_support','screw','nut']]
        add(name,'engage',depends,refs,j['manual_pages'],
            'Plan original rear B/C source hardware joint; original source nut overlap remains, not a seated-fit pose.',
            ['source-pose-fit','slot-nut-preload','driver-access','thread-engagement'])
        (lower if page==28 else upper).append(name)
    add('intervening-preparation','inspect',upper,rearrefs,[30,32,34,52,53],
        'Boundary for Z-support nut preloads, temporary H squaring, bed/rail/tramming operations and H removal. Those operations are not simulated by this joint recipe.',
        ['intervening-assembly-state','temporary-H-removed','rear-slot-preloads'])
    ejoins=[]
    for j in blind:
        if j['manual_pages'][1]['page']!=54:continue
        name=j['id'];req=requirements[name]
        process.require(req['placement'] is None and req['new_canonical_instances']==0,'fastener requirement was promoted')
        refs=[ref(j[k]) for k in ['threaded_end_beam','head_capture_and_access_beam']]
        add(name,'engage',['intervening-preparation'],refs,j['manual_pages'],'Capture rear B-end screw head in E slot; four manual M3x10 requirements remain unplaced.',
            ['missing-fastener-instance-resolution','nut-preload-before-closure','seat-path','driver-access','thread-engagement'],name);ejoins.append(name)
    add('prepare-eight-E-end-screws','prepare',ejoins,sorted({ref(j['threaded_end_beam']) for j in blind if j['manual_pages'][0]['page']==55}),[55],
        'Plan eight E-end M3x10 requirements. No source screw instance, datum or rotation is supplied.')
    hjoins=[]
    for j in blind:
        if j['manual_pages'][1]['page']!=56:continue
        name=j['id'];refs=[ref(j[k]) for k in ['threaded_end_beam','head_capture_and_access_beam']]
        add(name,'engage',['prepare-eight-E-end-screws'],refs,j['manual_pages'],'Capture rear E-end heads in H slots; access through H transverse holes, with final source poses only as context.',
            ['missing-fastener-instance-resolution','nut-preload-before-closure','seat-path','driver-access','thread-engagement'],name);hjoins.append(name)
    add('preload-before-front-closure','prepare',hjoins,sorted(used),[57,58,59,60,61,63,64,65],
        'Plan remaining slot preloads and front-lower B end screws before D end closure. Audit totals37baseline or39with5V; optionalBowden2 separate. These are not added to canonical composition.',
        ['frame-offset-and-deck-state'])
    for j in blind:
        if j['manual_pages'][1]['page']!=66:continue
        name=j['id'];refs=[ref(j[k]) for k in ['threaded_end_beam','head_capture_and_access_beam']]
        add(name,'engage',['preload-before-front-closure'],refs,j['manual_pages'],'Capture front E or lower-front B screw heads in D slots; front closure requires verified slot preload and driver access.',
            ['missing-fastener-instance-resolution','nut-preload-before-closure','seat-path','driver-access','thread-engagement'],name)
    recipe={'schema':process.SCHEMA,'assembly_ref':context['rows']['MechAssembly'][0]['name'],
            'part_refs':sorted(used),'initial_facts':facts,'operations':ops}
    process.validate(recipe)
    all_joint_ids={j['id'] for j in rear+blind};process.require(all_joint_ids=={op['id'][len(ns):] for op in ops if op['kind']=='engage'},'joint coverage mismatch')
    return {'schema':'polari.frame-joint-plan.v1','recipe':recipe,'staging_illustrations':stages,
            'unplaced_fastener_requirements':copy.deepcopy(context['manual_unplaced_requirements']),
            'physical_evidence_requirements':physical,'manual_reserved_nuts':copy.deepcopy(audit['reserved_nuts_separate']),
            'tools':[{'id':'2mm-hex-driver','across_flats_mm':2,'manual_pages':[54,56,66],
                      'qualification':'Manual explicitly specifies2mm hex access; required reach, access trajectories and socket engagement unverified.'}],
            'counts':{'manual_blind_corner_joints':14,'source_rear_slot_joints':4,'new_canonical_instances':0,'existing_part_refs':len(used)},
            'source_pose_warning':context['source_pose_warning'],'physical_completion_verified':False,
            'limits':['This is an ordered joint-planning subset, not the entire manual chapter or a physical assembly simulation.',
                      'Source poses are final CAD context only; no source screw poses invented for fourteen requirements.',
                      'Preparation facts denote plans, never verified nut installation or closure readiness.',
                      'Evidence token replay remains planned-state; callers must qualify actual evidence separately.']}


def build_pinned(context_path, context_sha256, audit_path, audit_sha256):
    """Verify caller's context anchor AND its existing audit provenance link.

    A caller-supplied audit hash alone is not authority to replace the audit
    already used to construct the source context. Old frozen context packages
    carry this link in source_evidence; new builders also store it in source.
    """
    def read(path,pin):
        raw=Path(path).read_bytes();process.require(hashlib.sha256(raw).hexdigest()==pin,'input hash mismatch');return json.loads(raw)
    context=read(context_path,context_sha256)
    links=[r['sha256'] for r in context.get('source_evidence',[]) if Path(r['path']).name=='JOINT-AUDIT.json']
    if context.get('source',{}).get('joint_audit_sha256'):links.append(context['source']['joint_audit_sha256'])
    process.require(bool(links) and len(set(links))==1,'context requires one consistent trusted audit crosslink')
    process.require(audit_sha256==links[0],'audit hash differs from trusted context audit crosslink')
    out=build(context,read(audit_path,audit_sha256))
    out['input_pins']={'context_sha256':context_sha256,'audit_sha256':audit_sha256,'context_audit_crosslink_verified':True}
    return out
