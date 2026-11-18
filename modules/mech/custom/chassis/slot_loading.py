"""Opt-in two-body square-nut loading plan for one isolated exact B source.

Canonical rows describe planned bodies, never installed/procurement quantities.
The beam mesh is already world-space; the nut mesh is local and receives one
explicit composed placement. Translation is an animation sidecar; process v1
keeps its existing inspect/insert operations and evidence gates.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from .corner_rows import resolve_part_refs
from .process import validate, replay

ASSEMBLY = 'voron-v02-isolated-square-slot-loading'
BEAM = ASSEMBLY + '-planned-B003'
NUT = ASSEMBLY + '-planned-DIN562-M3'
SCHEMA = 'polari.square-slot-loading-plan.v1'
SOURCE_SHA = '4cf9dd7f381f56898acc0101c9ecffb2ea77c6b851e75689d3b4e31a18794972'
EXTRACTED_OCCURRENCE_SOURCE_SHA = '6ab5b2b759dd5f908153d04fcda0d8f2c024b94c45402668ec6927ea2ccf5257'
UPSTREAM_SHA = 'f53f595c547547cdfb0e1891052a855d045b08de872c0a5b1cdb92defba5d6bf'


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _j(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _finite(values, length, name):
    _require(isinstance(values, (list, tuple)) and len(values) == length, name+' has wrong size')
    _require(all(isinstance(x, (int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in values), name+' must be finite numeric')
    return list(values)


def _quaternion(value):
    q = _finite(value, 4, 'quaternion wxyz')
    _require(abs(sum(x*x for x in q)-1)<1e-8, 'quaternion must be normalized')
    return q


def _multiply(a,b):
    w,x,y,z=_quaternion(a);v,i,j,k=_quaternion(b)
    return _quaternion([w*v-x*i-y*j-z*k,w*i+x*v+y*k-z*j,w*j-x*k+y*v+z*i,w*k+x*j-y*i+z*v])


def _rotate(q,v):
    w,x,y,z=_quaternion(q);a,b,c=_finite(v,3,'vector')
    return [(1-2*y*y-2*z*z)*a+(2*x*y-2*w*z)*b+(2*x*z+2*w*y)*c,
            (2*x*y+2*w*z)*a+(1-2*x*x-2*z*z)*b+(2*y*z-2*w*x)*c,
            (2*x*z-2*w*y)*a+(2*y*z+2*w*x)*b+(1-2*x*x-2*y*y)*c]


def _matrix(q,t):
    axes=[_rotate(q,v) for v in ([1,0,0],[0,1,0],[0,0,1])]
    t=_finite(t,3,'translation')
    return [axes[0][0],axes[1][0],axes[2][0],t[0],axes[0][1],axes[1][1],axes[2][1],t[1],
            axes[0][2],axes[1][2],axes[2][2],t[2],0,0,0,1]


def _asset(root, relative, expected_sha=None):
    p=Path(relative)
    _require(not p.is_absolute() and '..' not in p.parts,'asset path must be relative without traversal')
    resolved=(root/p).resolve()
    _require(resolved.is_relative_to(root) and resolved.is_file(),'missing asset or path escapes root')
    digest=_sha(resolved)
    if expected_sha is not None:
        _require(digest==expected_sha,'changed asset '+p.as_posix())
    return {'path':p.as_posix(),'sha256':digest},resolved


def _member(root, folder, name):
    manifest_record,manifest_path=_asset(root,folder+'/MANIFEST.json')
    manifest=json.loads(manifest_path.read_text())
    _require(name in manifest['files'],'asset missing from manifest')
    record,path=_asset(root,folder+'/'+name,manifest['files'][name]['sha256'])
    return record,path,manifest_record,manifest


def _pose(motion,z):
    source=motion['source_definition_to_world']
    qs=_quaternion(source['quaternion_wxyz']);ts=_finite(source['origin_mm'],3,'source origin')
    qn=_quaternion(motion['nut_local_to_source_quaternion_wxyz'])
    local=[motion['fixed_source_x_mm'],motion['fixed_source_y_mm'],z]
    rotated=_rotate(qs,local)
    world=[a+b for a,b in zip(ts,rotated)]
    qworld=_multiply(qs,qn)
    return {'origin':world,'rotation':qworld,'placement_basis':'given',
            'nut_to_source_rowmajor':_matrix(qn,local),'nut_to_world_rowmajor':_matrix(qworld,world)}


def sample_motion(contract, source_z_mm, *, verified_evidence=(), roll_degrees=0, apply_source_pose_again=False):
    """Sample only the proved straight path after validate_contract verified files.

    Evidence IDs follow process.replay's explicit caller-verification contract.
    No rotation, extrapolation or additional source transform is authorized.
    """
    _require(contract['schema']==SCHEMA,'unsupported slot-loading contract')
    _finite([source_z_mm,roll_degrees],2,'motion arguments')
    _require(roll_degrees==0,'roll is outside the verified fixed-orientation path')
    _require(apply_source_pose_again is False,'source pose must not be applied twice')
    motion=contract['animation_plan']['bounded_translation']
    _require(motion['source_z_interval_mm']==[-97.,106.] and motion['start_source_z_mm']==106. and motion['end_source_z_mm']==-97.,'changed verified travel interval')
    _require(-97.<=source_z_mm<=106.,'translation outside verified sweep')
    _require(motion['fixed_source_x_mm']==-4.25 and motion['fixed_source_y_mm']==0,'changed fixed transverse pose')
    expected=[math.sqrt(.5),0,-math.sqrt(.5),0]
    q=_quaternion(motion['nut_local_to_source_quaternion_wxyz'])
    _require(max(abs(a-b) for a,b in zip(q,expected))<1e-12,'changed nut orientation')
    _require(bool(motion['required_evidence']) and set(motion['required_evidence'])==set(contract['evidence']),'missing or altered evidence gate')
    _require(set(motion['required_evidence'])<=set(verified_evidence),'verified sweep evidence required')
    bindings={b['instance_ref']:b for b in contract['geometry_bindings']}
    _require(bindings[BEAM]['asset']['coordinates']=='world' and bindings[NUT]['asset']['coordinates']=='local','asset frames changed; possible double transform')
    beam=next(r for r in contract['rows']['MechPartInstance'] if r['name']==BEAM)
    identity=json.loads(beam['placement_json'])
    _require(identity['origin']==[0,0,0] and identity['rotation']==[1,0,0,0],'world beam requires identity instance placement')
    result=_pose(motion,source_z_mm)
    result.update(source_z_mm=source_z_mm,physical_completion_verified=False,force_model=None,
                  coordinate_policy='local nut mesh receives returned world pose exactly once')
    return result


def build(root_path):
    root=Path(root_path).resolve()
    study_record,study_path,study_manifest,sm=_member(root,'slot-nut-study','REPORT.json')
    sweep_record,sweep_path,sweep_manifest,_=_member(root,'slot-nut-study/sweep','SWEEP_REPORT.json')
    _require(sm['supplemental_manifests']['sweep/MANIFEST.json']==sweep_manifest['sha256'],'changed supplemental manifest')
    study=json.loads(study_path.read_text());sweep=json.loads(sweep_path.read_text())
    source_record,source_path=_asset(root,'source/beam-definitions/1515_200mm - B003.step',SOURCE_SHA)
    _require(study['source']['sha256']==SOURCE_SHA and sweep['source_sha256']==SOURCE_SHA,'wrong source definition')
    _require(study['source']['object']=='Part__Feature009' and study['source']['product_definition']==2452808,'wrong source occurrence')
    _require(sweep['prior_sample_report_sha256']==study_record['sha256'],'sweep belongs to another study')
    _require(sweep['continuous_geometric_envelope_clearance_established'] is True and sweep['physical_installation_certified'] is False,'invalid sweep qualification')
    _require(sweep['start_z_mm']==106 and sweep['end_z_mm']==-97 and sweep['base_x_mm']==-4.25 and sweep['fixed_y_mm']==0,'unexpected sweep pose or interval')
    clearance=sweep['swept_minimum_distance_to_beam_mm'];_finite([clearance],1,'clearance')
    _require(clearance>.09 and sweep['swept_intersection_volume_mm3']==0,'swept clearance does not pass')
    _require(sweep['positive_shift_control']['intersection_mm3']>1 and sweep['positive_shift_control']['strict_interior_witnesses'],'missing positive control')
    _require(sweep['roll_control']['actual_nut_intersection_mm3']>0 and sweep['roll_control']['strict_interior_witnesses'],'missing roll obstruction control')
    _require(sweep['negative_control']['intersection_mm3']==0 and sweep['negative_control']['distance_mm']>1,'missing negative control')
    _require(len(sweep['source_uniformity']['end_caps'])==2 and all(x['inside_swept_box_bounds'] is True for x in sweep['containment_samples']),'missing containment/uniformity evidence')
    square=study['cases']['din562-M3']
    _require(square['standard_selected']=='DIN562' and square['Thread'] is True and square['height_mm']==1.8 and square['across_flats_mm']==5.5,'wrong selected square variant')
    native_record,_,nut_manifest,_=_member(root,'fasteners/square-nut','din562-M3.FCStd')
    mesh_record,_,_,_=_member(root,'fasteners/square-nut','din562-M3.stl')
    _require(native_record['sha256']==square['source_asset']['sha256']==sweep['nut_sha256'],'nut evidence hash mismatch')
    _require(nut_manifest['sha256']==square['source_asset']['manifest_sha256'],'nut manifest differs from studied asset')
    occ_record,occ_path=_asset(root,'source/OCCURRENCES.json')
    occurrences=json.loads(occ_path.read_text())
    _require(occurrences['source_sha256']==EXTRACTED_OCCURRENCE_SOURCE_SHA and occurrences['length_unit']=='mm','wrong extracted occurrence source units/hash')
    recon_record,recon_path=_asset(root,'source/BEAM_RECONCILIATION.json',study['source']['reconciliation_sha256'])
    _require(json.loads(recon_path.read_text())['source_sha256']==UPSTREAM_SHA,'wrong original upstream source hash')
    candidates=[x for x in occurrences['occurrences'] if x['name']=='Part__Feature009']
    _require(len(candidates)==1 and candidates[0]['valid'] is True,'ambiguous or invalid B003 occurrence')
    beam=candidates[0];pose=beam['placement_global'];xyzw=_finite(pose['quaternion_xyzw'],4,'source quaternion')
    qs=_quaternion([xyzw[3],*xyzw[:3]]);ts=_finite(pose['translation_mm'],3,'source translation')
    source_matrix=_matrix(qs,ts)
    for reference in [beam['matrix_global_rowmajor'],study['source']['definition_to_world_rowmajor']]:
        _finite(reference,16,'source matrix')
        _require(max(abs(a-b) for a,b in zip(source_matrix,reference))<1e-10,'source quaternion/matrix mismatch')
    bm=beam['mesh']
    _require(bm['units']=='mm' and bm['coordinates']=='whole-printer source frame; object global placement already applied','wrong beam asset frame')
    beam_record,_=_asset(root,'source/'+bm['path'],bm['sha256'])
    evidence={}
    for label,record in [('slot-samples',study_record),('square-sweep',sweep_record),('nut-manifest',nut_manifest),('source-occurrences',occ_record)]:
        evidence[label+':'+record['sha256']]=record
    required=list(evidence)
    motion={'instance_ref':NUT,'operation_id':'slide-square-nut','source_z_interval_mm':[-97.,106.],
        'start_source_z_mm':106.,'end_source_z_mm':-97.,'fixed_source_x_mm':-4.25,'fixed_source_y_mm':0,
        'nut_local_to_source_quaternion_wxyz':[math.sqrt(.5),0,-math.sqrt(.5),0],
        'source_definition_to_world':{'origin_mm':ts,'quaternion_wxyz':qs,'matrix_rowmajor':source_matrix},
        'required_evidence':required,'interpolation':'pure linear source-local Z translation; fixed orientation',
        'transformation_order':'nut local -> B definition local -> original source world, exactly once',
        'source_scope':'isolated B003 only; no adjacent parts or end blockers'}
    start_pose=_pose(motion,106.);end_pose=_pose(motion,-97.)
    rows={name:[] for name in ['MechAssembly','CompositionNode','PartComponentDefinition','MechPartVariant','MechPartInstance']}
    members=[];bindings=[]
    for name,variant,designation,asset,placement,notes in [
        (BEAM,ASSEMBLY+'-source-B003','Exact source B003 geometry',dict(beam_record,units='mm',coordinates='world'),
         {'origin':[0,0,0],'rotation':[1,0,0,0],'placement_basis':'given'},'World-space source mesh; identity only. Original source pose is metadata and must not be reapplied.'),
        (NUT,ASSEMBLY+'-candidate-DIN562-M3','Selected nominal DIN562 M3 square nut',dict(mesh_record,units='mm',coordinates='local'),
         {k:start_pose[k] for k in ['origin','rotation','placement_basis']},'Planned uncatalogued candidate; not an installed source nut or procurement quantity. Local mesh receives composed world pose once.')]:
        component='pc-'+name
        rows['MechPartVariant'].append(dict(name=variant,family_ref='',designation=designation,dims_json=_j({} if name==BEAM else {'P':.5,'across_flats_mm':5.5,'height_mm':1.8}),interfaces_json='[]',mass_g=-1,mass_g_basis='undetermined',item_ref='',notes=notes))
        rows['PartComponentDefinition'].append(dict(name=component,shape_ref='',shape_units='mm',material_ref='',quantity=1,notes='One planned scenario body only; no installed/procurement quantity implied.'))
        rows['MechPartInstance'].append(dict(name=name,assembly_ref=ASSEMBLY,variant_ref=variant,component_ref=component,placement_json=_j(placement),quantity_role='body',quantity=1,notes=notes))
        members.append({'ref':component,'kind':'component','quantity':1})
        binding={'instance_ref':name,'variant_ref':variant,'asset':asset,'placement_policy':notes,'quantity_scope':'planned scenario body'}
        if name==BEAM:
            binding.update(source_object_name='Part__Feature009',source_product_definition=2452808,source_occurrence_key=study['source']['occurrence_key'],source_pose_reference_only=pose,apply_source_pose_to_asset=False)
        else:
            binding.update(nominal_standard_selected='DIN562',catalogue_family_status='uncatalogued; family_ref intentionally empty',source_physical_occurrence_claim=False,
                native_asset=native_record,nut_to_source_at_start=start_pose['nut_to_source_rowmajor'],nut_to_world_at_start=start_pose['nut_to_world_rowmajor'])
        bindings.append(binding)
    rows['CompositionNode'].append(dict(name=ASSEMBLY+'-node',members_json=_j(members),notes='Exactly two planned bodies for this isolated scenario, not source inventory or procurement BOM.'))
    rows['MechAssembly'].append(dict(name=ASSEMBLY,kind='frame',node_ref=ASSEMBLY+'-node',ground_instance='',parameters_json=_j({'scenario_only':True,'source_frame_preserved':True}),notes='Isolated source beam and one planned nut. No ground, joint, force or full-assembly claim.'))
    recipe={'schema':'polari.assembly-process.v1','assembly_ref':ASSEMBLY,'part_refs':[BEAM,NUT],
        'initial_facts':{'isolated_source_scope':True,'nut_source_z_mm':106.,'nut_roll_deg':0.,'path_reviewed':False,'slot_loading_plan_complete':False},
        'operations':[
            {'id':'inspect-square-path','kind':'inspect','requires':[],'part_refs':[BEAM,NUT],
             'preconditions':{'isolated_source_scope':True,'nut_source_z_mm':106.,'nut_roll_deg':0.},'effects':{'path_reviewed':True},'evidence':required,'required_evidence':required},
            {'id':'slide-square-nut','kind':'insert','requires':['inspect-square-path'],'part_refs':[BEAM,NUT],
             'preconditions':{'path_reviewed':True,'nut_source_z_mm':106.,'nut_roll_deg':0.},
             'effects':{'nut_source_z_mm':-97.,'slot_loading_plan_complete':True},'evidence':required,'required_evidence':required}],
        'limitations':['Planned state replay only; bounded translation lives in animation_plan, not unsupported process motion.','No installed quantity, physical completion, joint, torque or retention-strength result.']}
    validate(recipe);resolve_part_refs(recipe,rows)
    hex_case=study['cases']['iso4032-M3'];hex_center=next(x for x in hex_case['axial_samples'] if x['z_mm']==0)
    _require(hex_center['strict_interior_witnesses'] and hex_center['raw_common']['volume_mm3']>0,'hex comparison evidence changed')
    result={'schema':SCHEMA,'assembly_ref':ASSEMBLY,'rows':rows,'geometry_bindings':bindings,'recipe':recipe,
        'animation_plan':{'bounded_translation':motion,'start_world_pose':start_pose,'end_world_pose':end_pose,'beam_static_identity':True,'rotate_or_tighten':False},
        'evidence':evidence,'qualification':{'basis':'Exact isolated-source conservative CAD swept envelope; not manufacturing tolerance or contact-force qualification',
            'continuous_envelope_minimum_clearance_mm':clearance,'bound_margin_mm':sweep['conservative_bound_margin_mm'],
            'swept_bounds_source_local_mm':sweep['swept_bounds_mm'],'containment':sweep['continuous_containment_basis'],
            'controls':{'positive_shift':sweep['positive_shift_control'],'roll':sweep['roll_control'],'negative':sweep['negative_control']},
            'source_step':source_record,'original_upstream_step_sha256':UPSTREAM_SHA,'extracted_occurrence_source_sha256':EXTRACTED_OCCURRENCE_SOURCE_SHA,'reconciliation':recon_record,'scope':sweep['limitations']},
        'hex_failed_comparison':{'standard':'ISO4032 M3 selected representative only','sample_report':study_record,'overlap_mm3':hex_center['raw_common']['volume_mm3'],
            'strict_interior_witnesses':hex_center['strict_interior_witnesses'],'general_hex_incompatibility_claim':False,'included_as_body':False},
        'quantity_scope':'Two planned bodies only. No installed source nut, procurement count or source inventory modification.',
        'physical_completion_verified':False}
    replay(recipe,verified_evidence=required)
    sample_motion(result,106.,verified_evidence=required)
    return result


def validate_contract(contract, root_path):
    """Rebuild from hashed evidence and reject altered membership/frame/path claims."""
    expected=build(root_path)
    _require(_j(contract)==_j(expected),'slot-loading contract differs from hash-verified canonical build')
    resolve_part_refs(contract['recipe'],contract['rows'])
    return list(expected['evidence'])


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--root',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();result=build(args.root)
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
