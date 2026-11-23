"""Appearance-only manual roadmap timeline; all meshes keep final source poses."""
import sys,argparse,json
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from display_labels import label
from contracts import sha,geometry_digest
from stage_contracts import load_frame,stage_plan
from stage_membership import reviewed_plan
from build_chassis import mesh
from build_scenes import setup,material,finish_view

def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('manual',type=Path);p.add_argument('out',type=Path);p.add_argument('--membership-review',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=args.out;out.mkdir(parents=True,exist_ok=True)
    package,_=load_frame(args.root);plan=stage_plan(args.root,args.manual)
    if args.membership_review:plan=reviewed_plan(args.root,args.manual,plan)
    scene=setup('Manual stages - appearance only',.49,(0,0,.17),(.48,-.64,.46))
    mats=[material('Early beam display',(.12,.22,.30),.7,.4),material('Late brace display',(.55,.28,.06),.65,.35),material('Support display',(.2,.05,.04),0,.65)]
    records=[]
    for b in package['geometry_bindings']:
        row=dict(b,final_pose=dict(origin_mm=[0,0,0],quaternion_wxyz=[1,0,0,0]),status='appearance at final source pose; no physical assembly')
        mat=mats[0 if b['assembly_stage']=='early-frame' else 1 if b['assembly_stage']=='late-stationary-upper-brace' else 2]
        obj=mesh(args.root/'frame-source',row,mat,b['instance_ref'])
        for stage in plan['stages']:
            obj.hide_render=obj.hide_viewport=b['instance_ref'] not in stage['visible_source_instances']
            obj.keyframe_insert(data_path='hide_render',frame=stage['frame']);obj.keyframe_insert(data_path='hide_viewport',frame=stage['frame'])
        for fc in obj.animation_data.action.fcurves:
            for key in fc.keyframe_points:key.interpolation='CONSTANT'
        records.append(dict(name=obj.name,instance_ref=b['instance_ref'],digest=geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])))
    for stage in plan['stages']:
        scene.timeline_markers.new(stage['id'],frame=stage['frame'])
        caption=label(scene,stage['id']+' | appearance only\nFinal source poses; installation and clearance unverified',.49)
        for other in plan['stages']:
            caption.hide_render=caption.hide_viewport=other['id']!=stage['id']
            caption.keyframe_insert(data_path='hide_render',frame=other['frame']);caption.keyframe_insert(data_path='hide_viewport',frame=other['frame'])
        for fc in caption.animation_data.action.fcurves:
            for key in fc.keyframe_points:key.interpolation='CONSTANT'
    scene['plan_json']=json.dumps(plan,sort_keys=True);scene['scope']='Visibility only; unknown memberships withheld; no collision-verified assembly';scene.frame_end=plan['stages'][-1]['frame']+23
    scene.frame_set(plan['stages'][-1]['frame']);finish_view(scene);scene.cycles.use_denoising=False
    target=out/'chassis-stage-overview.blend';bpy.ops.wm.save_as_mainfile(filepath=str(target))
    (out/'STAGES.json').write_text(json.dumps(plan,indent=2)+'\n')
    bpy.ops.wm.open_mainfile(filepath=str(target));scene=bpy.context.scene
    for r in records:
        obj=bpy.data.objects[r['name']]
        if geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])!=r['digest']:raise ValueError('Stage geometry changed on reopen')
    for frame in range(1,scene.frame_end+1):
        scene.frame_set(frame);stage=plan['stages'][(frame-1)//24];deps=bpy.context.evaluated_depsgraph_get()
        visible_count=0
        for r in records:
            obj=bpy.data.objects[r['name']].evaluated_get(deps)
            visible_count+=not obj.hide_render
            if obj.hide_render!=(r['instance_ref'] not in stage['visible_source_instances']) or tuple(obj.location)!=(0,0,0) or tuple(obj.rotation_quaternion)!=(1,0,0,0):raise ValueError('Stage pose or visibility changed')
        if visible_count!=len(stage['visible_source_instances']):raise ValueError('Stage occurrence visibility count mismatch')
    (out/'STAGES-REOPEN.json').write_text(json.dumps(dict(frames_checked=scene.frame_end,source_objects=19,geometry=records,source_hashes=plan['source_hashes'],blend_sha256=sha(target),physical_completion_verified=False),indent=2)+'\n')
    for ident in ['side-members','close-frame','late-upper-braces']:
        stage=next(s for s in plan['stages'] if s['id']==ident);scene.frame_set(stage['frame']);scene.render.filepath=str(out/(ident+'.png'));bpy.ops.render.render(write_still=True)
    print('STAGES_PASS',len(plan['stages']),flush=True)
if __name__=='__main__':main()
