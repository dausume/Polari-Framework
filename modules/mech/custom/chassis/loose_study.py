"""Separate hypothetical loose corner scenario; never changes source-installed BOM.

Four planned bodies, no ground or joints. World meshes use identity placements;
process animation offsets are separate from final geometry. Thread references
are nominal/planned features, not evidence of tapped source B or mating fit.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from .corner_rows import build as source_rows, resolve_part_refs, ASSEMBLY as SOURCE_ASSEMBLY
from .process import validate

ASSEMBLY='voron-v02-corner-loose-study'
SCREW=ASSEMBLY+'-planned-WB-M3x10'
B=ASSEMBLY+'-Part__Feature011'
E=ASSEMBLY+'-Part__Feature010'
UPRIGHT=ASSEMBLY+'-Part__Feature001'


def _j(x):return json.dumps(x,sort_keys=True,allow_nan=False)
def _sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def _require(c,m):
    if not c:raise ValueError(m)


def build(root):
    root=Path(root).resolve();base=source_rows(root/'source');fitdir=root/'joint-fit'
    hashes=json.loads((fitdir/'SHA256.json').read_text())
    def verified(name):
        p=fitdir/name;_require(_sha(p)==hashes[name],'Changed fit evidence '+name);return p
    fitpath=verified('CONTINUOUS_BOUND.json');fit=json.loads(fitpath.read_text())
    mesh=verified('WB_M3x10_loose_insertion_common_frame.stl')
    step=verified('WB_M3x10_loose_insertion_common_frame.step')
    _require(fit['setback_from_lip_plane_mm']==.3,'Study requires explicit0.3mm loose setback')
    bound=next(x for x in fit['continuous_bounds'] if x['path']=='manual-front-entry')
    _require(bound['head_envelope_E_overlap_mm3']==0 and bound['WB_head_outside_envelope_mm3']==0,'Head continuous bound does not pass')
    _require(bound['head_envelope_E_distance_mm']==0,'Reassess changed clearance evidence')
    samples=fit['loose_insertion_actual_samples']
    _require(samples[0]['E_offset_Y_mm']==-35 and samples[-1]['E_offset_Y_mm']==0,'Unexpected slide endpoints')
    _require(all(s['head_overlap_mm3']==0 and s['shaft_overlap_mm3']==0 for s in samples),'Sampled slide interference')
    socketpath=root/'socket-access/REPORT.json';socket=json.loads(socketpath.read_text())
    _require(socket['source_fit_sha256']==_sha(fitpath) and socket['source_screw_sha256']==_sha(step),'Socket evidence belongs to other fit/screw')
    selected=next(c for c in socket['cases'] if c['roll_degrees']==socket['selected_roll_degrees'])
    _require(selected['total_overlap_mm3']==0,'Socket insertion collides')
    # Clone scenario namespace, keep original source variant identity in sidecar.
    rows=copy.deepcopy(base['rows']);bindings=copy.deepcopy(base['geometry_bindings'])
    variants={v['name']:ASSEMBLY+'-'+v['name'] for v in rows['MechPartVariant']}
    for cls,records in rows.items():
        for r in records:
            for key,value in list(r.items()):
                if isinstance(value,str):r[key]=value.replace(SOURCE_ASSEMBLY,ASSEMBLY)
            if cls=='MechPartVariant':r['name']=variants[r['name']]
            if cls=='MechPartInstance':r['variant_ref']=variants[r['variant_ref']]
    for b in bindings:
        b['source_variant_ref']=b['variant_ref'];b['variant_ref']=variants[b['variant_ref']]
        b['instance_ref']=b['instance_ref'].replace(SOURCE_ASSEMBLY,ASSEMBLY)
        b['scenario_role']='source beam in hypothetical loose assembly plan'
    variant=ASSEMBLY+'-derived-WB-M3x10';component='pc-'+SCREW
    rows['MechPartVariant'].append(dict(name=variant,family_ref='',designation='Derived WB ISO7380-1 M3x10 loose common-frame geometry',
         dims_json=_j({'d':3,'P':.5,'L':10}),interfaces_json='[]',mass_g=-1,mass_g_basis='undetermined',item_ref='',
         notes='Scenario geometry only; absent from source corner. Nominal catalogue counterpart iso7380-1-M3x10.'))
    rows['PartComponentDefinition'].append(dict(name=component,shape_ref='',shape_units='mm',material_ref='',quantity=1,
         notes='Planned candidate quantity1 in this hypothetical scenario only; not source-installed or procurement quantity.'))
    rows['MechPartInstance'].append(dict(name=SCREW,assembly_ref=ASSEMBLY,variant_ref=variant,component_ref=component,
         placement_json=_j({'origin':[0,0,0],'rotation':[1,0,0,0],'placement_basis':'given'}),quantity_role='body',quantity=1,
         notes='Unconstrained planned fourth body, no fastening joint; world mesh includes derived loose placement.'))
    node=rows['CompositionNode'][0];members=json.loads(node['members_json']);members.append(dict(ref=component,kind='component',quantity=1));node['members_json']=_j(members)
    node['notes']='Scenario BOM:3source beams+1planned screw. Never merge counts into source corner BOM.'
    rows['MechAssembly'][0]['notes']='Hypothetical loose kinematic planning snapshot; no physical completion, ground, joint or tight seat asserted.'
    rows['MechAssembly'][0]['parameters_json']=_j({'scenario_only':True,'loose_setback_mm':.3,'source_assembly_ref':SOURCE_ASSEMBLY})
    bindings.append(dict(instance_ref=SCREW,variant_ref=variant,source_status='derived planned candidate; not present in source corner',
       mesh_absolute_path=str(mesh),mesh={'path':str(mesh.relative_to(root)),'units':'mm','coordinates':'whole-printer source frame; derived loose placement already applied','sha256':_sha(mesh)},
       placement_policy='world mesh + identity instance; no additional placement',nominal_catalogue_variant='iso7380-1-M3x10',
       evidence={'fit_sha256':_sha(fitpath),'step_sha256':_sha(step)},underhead_point_mm=fit['underhead_point_mm'],screw_tip_direction=fit['screw_tip_direction']))
    # One portable root-relative asset contract for every world-space mesh.
    for binding in bindings:
        asset_path=Path(binding.pop('mesh_absolute_path')).resolve()
        _require(asset_path.is_relative_to(root),'Asset escapes artifact root')
        relative=asset_path.relative_to(root).as_posix()
        binding['asset']={'path':relative,'sha256':_sha(asset_path),'units':'mm','coordinates':'world'}
        binding['mesh']['path']=relative
    bv=next(i['variant_ref'] for i in rows['MechPartInstance'] if i['name']==B)
    datum=json.loads((root/'source/corner/DATUMS.json').read_text())
    features=[]
    for name,v,role,origin in [('screw-thread',variant,'male',fit['underhead_point_mm']),('planned-B-end-thread',bv,'female',datum['datum_contact_boundary_mm'])]:
        features.append(dict(name=ASSEMBLY+'-'+name,variant_ref=v,kind='thread',key='M3x0.5',role=role,
             origin_json=_j(origin),axis_json=_j(fit['screw_tip_direction']),extent_mm=-1,
             dims_json=_j({'pitch':.5,'nominal_diameter_mm':3,'handedness':'RH','thread_geometry_verified_in_source':False,
                          'engagement_available_mm':None,
                          'axis_convention':'feature axis follows screw tip -worldX; WB local +Z maps +worldX',
                          'wb_local_positive_z_world':[1,0,0],
                          'rh_phase_convention':'RH phase about WB local +Z (+worldX); rotation expressed about tip axis -worldX changes sign. No helical joint is asserted.'}),dof_free_json='["tz","rz"]',load_rating_json='{}',basis='knob',
             notes='Planned nominal thread reference in world-mesh frame; B source bore is untapped geometry. No source tapping, fit, actual engagement length or retention claim.'))
    rows['MechFeature']=features
    for v in rows['MechPartVariant']:v['interfaces_json']=_j([f['name'] for f in features if f['variant_ref']==v['name']])
    fitid='loose-head-bound:'+_sha(fitpath);socketid='socket-insertion:'+_sha(socketpath)
    def op(id,kind,requires,refs,pre,effects,evidence,required=()):return dict(id=id,kind=kind,requires=requires,part_refs=refs,preconditions=pre,effects=effects,evidence=evidence,required_evidence=list(required))
    recipe={'schema':'polari.assembly-process.v1','assembly_ref':ASSEMBLY,'part_refs':[B,E,UPRIGHT,SCREW],
       'initial_facts':{'rear_upright_present':False,'E_offset_Y_mm':-35,'screw_loose_setback_mm':.3,'E_slide_complete':False,'tool_aligned':False,'tool_inserted':False,'tight_seat_verified':False},
       'operations':[
        op('inspect-loose-start','inspect',[],[B,E,SCREW],{'rear_upright_present':False,'screw_loose_setback_mm':.3},{'loose_start_reviewed':True},[fitid]),
        op('slide-E-to-source-datum','insert',['inspect-loose-start'],[B,E,SCREW],{'rear_upright_present':False,'loose_start_reviewed':True,'E_offset_Y_mm':-35},{'E_offset_Y_mm':0,'E_slide_complete':True},['manual:p54',fitid],[fitid]),
        op('position-rear-upright','position',['slide-E-to-source-datum'],[UPRIGHT],{'E_slide_complete':True,'rear_upright_present':False},{'rear_upright_present':True},['manual:p56; final pose presentation only, insertion path unverified']),
        op('tool-align','position',['position-rear-upright'],[SCREW],{'rear_upright_present':True},{'tool_aligned':True},[socketid],[socketid]),
        op('tool-insert','insert',['tool-align'],[SCREW],{'tool_aligned':True,'tight_seat_verified':False},{'tool_inserted':True},[socketid],[socketid])],
       'limitations':['No tightening operation. No rotation/contact/preload/torque dynamics.','Rear upright appears after slide; its insertion swept clearance remains unverified.']}
    validate(recipe);resolve_part_refs(recipe,rows)
    animation={'coordinate_frame':'whole-printer mm; offsets added to world meshes only during display',
       'E_slide':{'instance_ref':E,'operation_id':'slide-E-to-source-datum','offset_axis':[0,1,0],'start_offset_mm':[0,-35,0],'end_offset_mm':[0,0,0],
                  'sampled_offsets_Y_mm':[s['E_offset_Y_mm'] for s in samples],'interpolation':'linear presentation; continuous proof head only','screw_fixed_at_loose_setback_mm':.3},
       'rear_upright':{'instance_ref':UPRIGHT,'visible_before_slide':False,'show_after_operation':'slide-E-to-source-datum','presentation':'final source pose appears; no insertion path claimed'},
       'tools_separate':[{'tool_id':'hex-driver-2mm-AF','part_quantity':None,'across_flats_mm':socket['tool_across_flats_mm'],
            'axis':socket['axis_direction'],'roll_degrees':socket['selected_roll_degrees'],'near_x_mm':socket['near_x_mm'],'far_x_mm':socket['far_x_mm'],
            'axis_yz_mm':fit['underhead_point_mm'][1:],'socket_insertion_depth_mm':socket['socket_insertion_depth_mm'],'rotate_or_tighten':False,
            'scope':'straight convex shaft insertion envelope only; no handle/rotating sweep'}]}
    return {'schema':'polari.corner-loose-study.v1','assembly_ref':ASSEMBLY,'rows':rows,'geometry_bindings':bindings,'recipe':recipe,'animation_plan':animation,
       'evidence':{fitid:{'path':fitpath.relative_to(root).as_posix(),'sha256':_sha(fitpath)},socketid:{'path':socketpath.relative_to(root).as_posix(),'sha256':_sha(socketpath)}},
       'source_rows_snapshot_sha256':_sha(root/'assembly/ROWS.json') if (root/'assembly/ROWS.json').exists() else None,
       'geometry_status':{'head':'continuous nominal zero-overlap bound, minimum distance0; no positive clearance','shaft':'12sampled actual poses clear; conservative continuous bound intersects and is inconclusive','tight_seat':'not verified; original lip-plane head intersects source fillets'},
       'physical_completion_verified':False,'quantity_scope':'Only this hypothetical scenario has four planned bodies; source corner remains3beams.'}


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    result=build(a.root);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
