"""Reopen actual geometry; reconstruct every pose with canonical sample_motion."""
import sys,json,argparse,math
from pathlib import Path
import bpy,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from slot_adapter import canonical_helper,timeline,refusal_checks


def digest(obj):return geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])
def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--canonical-helper',type=Path)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root;out=args.out
    helper=canonical_helper(args.canonical_helper);contract=read(root/'assembly/SLOT-LOADING.json');evidence=helper.validate_contract(contract,root);expected=timeline(contract,helper,evidence)
    report=read(out/'LOADING-BUILD.json');blend=out/'square-slot-loading.blend'
    if report['contract_sha256']!=sha(root/'assembly/SLOT-LOADING.json') or report['canonical_helper_sha256']!=sha(helper.__file__) or report['blend_sha256']!=sha(blend):raise ValueError('Stale build inputs')
    if report['frames']!=expected or len(expected)!=144:raise ValueError('Missing/changed playback frames')
    bpy.ops.wm.open_mainfile(filepath=str(blend));scene=bpy.context.scene
    if scene.frame_end!=144 or scene.render.fps!=24:raise ValueError('Changed playback timing')
    refs={r['instance_ref'] for r in report['source_records']}
    if len(refs)!=2 or refs!={b['instance_ref'] for b in contract['geometry_bindings']}:raise ValueError('Planned body membership changed')
    objects={}
    for row in report['source_records']:
        obj=bpy.data.objects[row['name']];objects[row['role']]=obj
        if digest(obj)!=row['geometry_digest'] or obj['Polari_instance_ref']!=row['instance_ref'] or tuple(obj.scale)!=(1,1,1):raise ValueError('Changed geometry/reference/scale')
        a=row['source_asset'];path=verified(root,a['path'],a['sha256']);bpy.ops.import_mesh.stl(filepath=str(path));reference=bpy.context.object
        for v in reference.data.vertices:v.co*=.001
        reference.data.update()
        if digest(reference)!=digest(obj):raise ValueError('Source mesh changed or converted twice')
        bpy.data.objects.remove(reference,do_unlink=True)
    nut=objects['nut'];beam=objects['beam'];vertices=np.array([tuple(v.co) for v in nut.data.vertices],dtype=float);hom=np.column_stack((vertices,np.ones(len(vertices))))
    motion=contract['animation_plan']['bounded_translation'];source=np.array(motion['source_definition_to_world']['matrix_rowmajor']).reshape(4,4);inverse=np.linalg.inv(source)
    bounds=np.array(contract['qualification']['swept_bounds_source_local_mm']);max_pose_error=0.;max_quat_error=0.;escape=0.
    for row in expected:
        scene.frame_set(row['frame']);deps=bpy.context.evaluated_depsgraph_get();ev=nut.evaluated_get(deps);eb=beam.evaluated_get(deps);pose=helper.sample_motion(contract,row['source_z_mm'],verified_evidence=evidence)
        if tuple(eb.location)!=(0,0,0) or tuple(eb.rotation_quaternion)!=(1,0,0,0) or eb.hide_render or ev.hide_render:raise ValueError('Beam identity/body visibility changed')
        max_pose_error=max(max_pose_error,max(abs(ev.location[i]*1000-pose['origin'][i]) for i in range(3)))
        max_quat_error=max(max_quat_error,max(abs(ev.rotation_quaternion[i]-pose['rotation'][i]) for i in range(4)))
        world=hom@np.array(ev.matrix_world).T;world[:,:3]*=1000
        local=world@inverse.T;lo=local[:,:3].min(axis=0);hi=local[:,:3].max(axis=0)
        escape=max(escape,float(np.max(bounds[:3]-lo)),float(np.max(hi-bounds[3:])))
    # Explicit float32 display error budget, never a manufacturing clearance.
    display_budget_mm=4*float(np.finfo(np.float32).eps)*max(1.,float(np.max(np.abs(source))),float(np.max(np.abs(bounds))))
    if max_pose_error>display_budget_mm or max_quat_error>2e-7 or escape>display_budget_mm:raise ValueError('Displayed path leaves quantified precision budget')
    continuous_margin=contract['qualification']['continuous_envelope_minimum_clearance_mm']
    if continuous_margin<=display_budget_mm:raise ValueError('Display precision exceeds certified nominal gap')
    result=dict(frames_checked=len(expected),source_meshes_reimported=2,nut_vertices_checked_per_frame=len(vertices),max_world_pose_error_mm=max_pose_error,max_quaternion_error=max_quat_error,max_envelope_escape_mm=escape,strict_rendered_containment=escape<=0,display_precision_budget_mm=display_budget_mm,conservative_clearance_lower_bound_mm=continuous_margin-math.sqrt(3)*display_budget_mm,endpoint_extrema_continuous_basis='Canonical translation is affine with fixed orientation; native sweep proof covers all intermediate positions. Display evaluated at every rendered frame.',negative_controls=refusal_checks(contract,root,helper,evidence),blend_sha256=sha(blend),contract_sha256=sha(root/'assembly/SLOT-LOADING.json'),physical_completion_verified=False,scope=contract['qualification']['scope'])
    (out/'LOADING-REOPEN.json').write_text(json.dumps(result,indent=2)+'\n');print('SLOT_REOPEN_PASS',json.dumps(result),flush=True)
if __name__=='__main__':main()
