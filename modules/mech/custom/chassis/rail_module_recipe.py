"""Per-occurrence rail module candidate recipes using assembly-process.v1.

Native shaft samples select prescribed study poses only. External evidence gates
remain required; no tool, retention, contact, torque or installation is qualified.
"""
import copy
from . import process, rail_mounting, source_slider
from .source_slider import require, number


def build(mounting, slider, observation, scene_refs, assembly_ref):
    rail_mounting.validate(mounting);source_slider.validate(slider)
    n=copy.deepcopy(observation);rail=mounting['rail']['instance_ref']
    require(slider['source_measurement']['rail']['instance_ref']==rail==n['rail_ref'], 'Mixed rail identity')
    require(mounting['rail']['source_sha256']==slider['source_measurement']['rail']['local_native']['asset']['sha256'], 'Mixed rail source hash')
    require(mounting['observation']['rail_binding']['local_native']['to_source_world']==slider['source_measurement']['rail']['local_native']['to_source_world'], 'Mixed rail source frame')
    require(n['mounting_revision']==mounting['revision'] and n['slider_revision']==slider['revision'], 'Stale input revision')
    require(n['candidate_pattern']=='alternate_even', 'Unsupported candidate selection')
    carriage=slider['source_measurement']['carriage']['instance_ref'];require(n['carriage_ref']==carriage,'Wrong matched carriage')
    holes=[h for h in mounting['mounts'] if h['mount_id'] in mounting['pattern_candidates']['alternate_even']]
    host=mounting['host_interface']['host_instance_ref'];adapter=holes[0]['members']['adapter']['instance_ref']
    nuts={h['members']['nut']['instance_ref'] for h in mounting['mounts']}
    screws={h['members']['screw']['instance_ref'] for h in holes}
    parts=nuts|screws|{host,adapter,rail,carriage}
    scene=list(scene_refs);require(len(scene)==323 and len(set(scene))==323 and parts<=set(scene),'Complete source scene required')
    require(len(n['stage_member_refs'])==19 and set(n['stage_member_refs'])==parts,'Candidate module membership changed')
    require(len(n['excluded_source_refs'])==304 and set(n['excluded_source_refs'])==set(scene)-parts,'Stage exclusions incomplete')
    qs=n['q_samples_mm'];require(len(qs)==2 and len(set(qs))==2 and qs[0]==0,'Two distinct poses including source required')
    for q in qs:source_slider.pose(slider,q)
    require([c['q_mm'] for c in n['carriage_context_checks']]==qs,'Missing carriage context check')
    for c in n['carriage_context_checks']:
        for h in c['positive_intersections']:
            require(h['instance_ref'] in parts-{carriage} and number(h['common_mm3'])>0,'Invalid carriage intersection')
    samples=n['shaft_samples'];expected={(q,h['mount_id'],r) for q in qs for h in holes for r in (1.0,3.0)}
    require(len(samples)==20 and {(s['q_mm'],s['mount_id'],s['radius_mm']) for s in samples}==expected,'Incomplete shaft sampling grid')
    by_hole={h['mount_id']:h for h in holes}
    for s in samples:
        target=by_hole[s['mount_id']]['members']['screw']['instance_ref']
        require(s['target_screw_ref']==target and s['length_mm']==60,'Wrong target or probe length')
        require(set(s['aabb_candidate_refs'])<=parts-{target},'Invalid shaft obstacle refs')
        for hit in s['positive_intersections']:
            require(hit['instance_ref'] in s['aabb_candidate_refs'] and number(hit['common_mm3'])>0,'Invalid shaft intersection')
        if s['radius_mm']==3:
            require(any(h['instance_ref']==rail for h in s['positive_intersections']),'Missing enlarged rail-intersection control')
    center=sum(h['origin_local_mm'][2] for h in holes)/len(holes)
    order=sorted(holes,key=lambda h:(abs(h['origin_local_mm'][2]-center),h['origin_local_mm'][2]))
    sequence=[];q=0
    for hole in order:
        available=[s['q_mm'] for s in samples if s['mount_id']==hole['mount_id'] and s['radius_mm']==1 and not s['positive_intersections']]
        require(available,'No observed clear candidate shaft pose for '+hole['mount_id'])
        if q not in available:q=min(available,key=lambda x:(abs(x-q),x))
        sequence.append(dict(mount_id=hole['mount_id'],q_mm=q,screw_ref=hole['members']['screw']['instance_ref'],nut_ref=hole['members']['nut']['instance_ref']))
    prefix='rail-module:'+rail;ops=[];gates={}
    def add(name,kind,refs,description,evidence_keys=(),effects=None,extra=None):
        oid=prefix+':'+name;required=[prefix+':evidence:'+k for k in evidence_keys]
        for key in required:gates[key]=dict(id=key,status='unverified',report_ref=None)
        op=dict(id=oid,kind=kind,requires=[ops[-1]['id']] if ops else [],part_refs=sorted(refs),
                preconditions={prefix+':plan_stage':ops[-1]['id'] if ops else 'unstarted'},
                effects={prefix+':plan_stage':oid,**(effects or {})},evidence=dict(description=description,observation_revision=rail_mounting.digest(n)),required_evidence=required)
        if extra:op.update(extra)
        ops.append(op)
    add('verify-pair','inspect',{rail,carriage},'Verify existing matched pair identity; preserve source carriage.',('matched-pair-observation',))
    add('retain-carriage','prepare',{rail,carriage},'Establish actual temporary retention before handling.',('temporary-retention',))
    add('prepare-lubrication','prepare',{rail,carriage},'Prepare and lubricate matched rail using a separately qualified product procedure.',('product-lubrication-procedure',))
    add('approve-candidate','prepare',parts,'Confirm candidate even-hole pattern, all-ten-nut loading, strip orientation and isolated-stage membership.',('hole-selection','nut-strip-orientation','stage-membership'))
    add('load-nut-strip','insert',nuts|{adapter,host},'Load existing nuts/adapter into isolated host before rail engagement.',('nut-capture','continuous-strip-insertion','fixture-access'))
    add('align-rail','position',{host,rail,carriage},'Set rail centering and source nominal end offset using a qualified alignment method.',('rail-alignment','alignment-fixture'))
    current_q=0
    for phase in ('engage','tighten'):
        for entry in sequence:
            if current_q!=entry['q_mm']:
                add(phase+'-position-'+entry['mount_id'],'position',{rail,carriage},'Candidate prescribed carriage study pose; no physical motion approval.',('retained-carriage-motion',),extra=dict(prescribed_pose=dict(slider_revision=slider['revision'],q_mm=entry['q_mm'],mode='study-only')))
                current_q=entry['q_mm']
            add(phase+'-'+entry['mount_id'],'engage',{entry['screw_ref'],entry['nut_ref'],host,rail},'Loose engagement' if phase=='engage' else 'Center-out tightening after all selected screws are loosely engaged.',('thread-engagement','actual-driver-access', 'tightening-specification') if phase=='tighten' else ('thread-engagement','actual-driver-access'),extra=dict(interface_binding=entry,torque_nm=None))
    add('inspect-prepared-module','inspect',parts,'Inspect rail seating, retention and prescribed module preparation; installation into frame remains separate.',('seating-inspection','retention-inspection'),effects={prefix+':prepared_plan':True})
    recipe=dict(schema=process.SCHEMA,assembly_ref=assembly_ref,part_refs=sorted(parts),initial_facts={prefix+':plan_stage':'unstarted',prefix+':prepared_plan':False,prefix+':installed':False},operations=ops)
    process.validate(recipe)
    return dict(schema='polari.rail-module-candidate-recipe.v1',revision=rail_mounting.digest(dict(mounting=mounting['revision'],slider=slider['revision'],native=n,scene=sorted(scene),assembly_ref=assembly_ref)),
        inputs=dict(mounting=copy.deepcopy(mounting),slider=copy.deepcopy(slider),native=n,scene_refs=sorted(scene),assembly_ref=assembly_ref),
        module_id=prefix,source_ownership_policy='References existing physical occurrences; no duplicate BOM or ownership change',candidate_pattern='alternate_even',selection_approved=False,
        workflow_bindings=mounting['workflow_bindings'],center_out_access_sequence=sequence,recipe=recipe,evidence_requirements=list(gates.values()),
        external_resource_requirements=['actual driver/bit','rail centering fixture','temporary retention device or procedure','workholding'],
        prepared=False,installed=False,execution_ready=False,physical_motion=False)


def validate(definition):
    i=definition['inputs'];require(definition==build(i['mounting'],i['slider'],i['native'],i['scene_refs'],i['assembly_ref']),'Recipe changed; rebuild required')
