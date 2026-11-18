"""Apply reviewed occurrence membership without inventing temporary poses."""
import copy
from contracts import read,sha,verified
from stage_contracts import validate_stage


def apply_resolutions(plan,review):
    result=copy.deepcopy(plan);known=set(plan['final_source_instances']);by_stage={}
    for row in review['resolutions']:
        refs=set(row['resolved_instances'])
        if not refs<=known or len(refs)!=len(row['resolved_instances']):raise ValueError('Unknown/duplicate resolved occurrence')
        if refs & set(row.get('excluded_instances',[])):raise ValueError('Conflicting membership')
        temporary='temporary' in row['membership_status']
        if temporary and (row.get('temporary_pose') is not None or row.get('trajectory') is not None or row.get('may_use_final_source_pose_as_temporary_placement') is not False):raise ValueError('Temporary pose not established')
        if not temporary and row['membership_status']!='resolved final-source occurrence membership':raise ValueError('Unknown membership resolution')
        for ident in row['stage_ids']:
            if ident in by_stage:raise ValueError('Duplicate stage review')
            by_stage[ident]=row
    if not set(by_stage)<={s['id'] for s in result['stages']}:raise ValueError('Unknown reviewed stage')
    added=set()
    for stage in result['stages']:
        row=by_stage.get(stage['id'])
        if row:
            stage['membership_review']=copy.deepcopy(row);stage['ambiguous_membership']=[]
            if 'temporary' in row['membership_status']:
                stage['unresolved_poses']=[dict(instance_ref=ref,temporary_pose=None,trajectory=None) for ref in row['resolved_instances']]
            else:
                added.update(row['resolved_instances']);stage['prepared_inventory_instances']=row['resolved_instances']
                stage['appearance_basis']='Reviewed preparation-group membership shown at final source poses; not actual installation timing'
            stage['external_prerequisites'].append('Rails, carriers, hardware and physical assembly completion remain outside this display')
        stage['visible_source_instances']=sorted(set(stage['visible_source_instances'])|added)
        validate_stage(stage,known)
    result['schema']='polari.blender-chassis-stages/2';return result


def reviewed_plan(root,manual,plan):
    path=root/'stage-membership-review.json';review=read(path)
    if review['schema']!='polari.chassis-stage-membership-review.v1' or review['units']!='mm' or sha(manual)!=review['manual']['sha256']:raise ValueError('Stage membership provenance mismatch')
    for relative,e in review['sources'].items():verified(root,relative,e['sha256'])
    for e in review['manual_visual_evidence']:verified(root,e['image'],e['image_sha256'])
    result=apply_resolutions(plan,review);result['source_hashes']['membership_review']=sha(path)
    result['review_evidence']=dict(sources=review['sources'],manual_images=review['manual_visual_evidence'])
    return result
