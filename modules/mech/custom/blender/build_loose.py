"""Render canonical five-operation loose chassis study; never tighten."""
import argparse,json,math,sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,verified,sha,geometry_digest
from chassis_contracts import replay
from build_chassis import mesh
from build_scenes import setup,material,finish_view

def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--render',action='store_true');p.add_argument('--video',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root.resolve();out=args.out.resolve();out.mkdir(exist_ok=True)
    study=read(root/'assembly/LOOSE-STUDY.json');bound=read(root/'econ-loose-tool/REPORT.json')
    if not bound['passed'] or bound['study_sha256']!=sha(root/'assembly/LOOSE-STUDY.json'):raise ValueError('Independent tool bounds absent/stale')
    for e in study['evidence'].values():verified(root,e['path'],e['sha256'])
    states=replay(study['recipe'],verified_evidence=study['evidence'])
    refs=set(study['recipe']['part_refs']);rows=study['rows']['MechPartInstance']
    if {r['name'] for r in rows}!=refs or len(rows)!=4:raise ValueError('Scenario quantity mismatch')
    for row in rows:
        pose=json.loads(row['placement_json'])
        if row['assembly_ref']!=study['assembly_ref'] or pose['origin']!=[0,0,0] or pose['rotation']!=[1,0,0,0]:raise ValueError('World-mesh pose mismatch')
    plan=study['animation_plan'];t=plan['tools_separate'][0];y,z=t['axis_yz_mm'];center=[.102,y*.001,z*.001]
    scene=setup('Loose chassis sequence - conditional',.145,center,(.25,-.07,.36))
    beam=material('Anodized appearance only',(.12,.19,.24),.8,.34);steel=material('Steel appearance only',(.55,.57,.61),.85,.23)
    objects={}
    for binding in study['geometry_bindings']:
        asset=binding['asset'];verified(root,asset['path'],asset['sha256'])
        if asset['units']!='mm' or asset['coordinates']!='world':raise ValueError('Unknown mesh units/frame')
        row=dict(binding,final_pose=dict(origin_mm=[0,0,0],quaternion_wxyz=[1,0,0,0]),status='conditional planning scenario')
        objects[binding['instance_ref']]=mesh(root,row,steel if 'planned-WB' in binding['instance_ref'] else beam,binding['instance_ref'])
    length=bound['shaft_length_mm'];radius=t['across_flats_mm']/math.sqrt(3)
    vertices=[(x*.001,radius*math.cos(i*math.pi/3)*.001,radius*math.sin(i*math.pi/3)*.001) for x in (0,length) for i in range(6)]
    faces=[tuple(reversed(range(6))),tuple(range(6,12))]+[(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)]
    data=bpy.data.meshes.new('2mm hex shaft');data.from_pydata(vertices,[],faces);data.update()
    tool=bpy.data.objects.new('Separate tool - no BOM quantity',data);scene.collection.objects.link(tool);data.materials.append(steel)
    tool['scope']='25mm shaft only; no handle'; frames=[]
    # Timing is presentation metadata; operation order/facts come from the canonical recipe.
    durations=[24,72,24,24,72]; cursor=1
    if len(states['states'])!=len(durations):raise ValueError('Unsupported operation count')
    e=objects[plan['E_slide']['instance_ref']];upright=objects[plan['rear_upright']['instance_ref']]
    for index,(state,duration) in enumerate(zip(states['states'],durations)):
        scene.timeline_markers.new(state['operation_id'],frame=cursor)
        for j in range(duration):
            f=cursor+j;u=j/(duration-1)
            offset=[a+(b-a)*(u if index==1 else int(index>1)) for a,b in zip(plan['E_slide']['start_offset_mm'],plan['E_slide']['end_offset_mm'])]
            e.location=[v*.001 for v in offset];e.keyframe_insert(data_path='location',frame=f)
            upright.hide_render=index<2;upright.hide_viewport=index<2
            upright.keyframe_insert(data_path='hide_render',frame=f);upright.keyframe_insert(data_path='hide_viewport',frame=f)
            tool.hide_render=index<3;tool.keyframe_insert(data_path='hide_render',frame=f)
            tip=t['far_x_mm']+(t['near_x_mm']-t['far_x_mm'])*(u if index==4 else 0)
            roll=t['roll_degrees']*(u if index==3 else int(index>3))
            tool.location=[tip*.001,y*.001,z*.001];tool.rotation_euler=[math.radians(roll),0,0]
            tool.keyframe_insert(data_path='location',frame=f);tool.keyframe_insert(data_path='rotation_euler',frame=f)
            frames.append(dict(frame=f,operation_id=state['operation_id'],E_offset_mm=offset,rear_visible=index>=2,tool_visible=index>=3,tip_x_mm=tip,roll_degrees=roll))
        cursor+=duration
    for obj in (e,upright,tool):
        for fc in obj.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='CONSTANT' if 'hide_' in fc.data_path else 'LINEAR'
    scene.frame_end=cursor-1;scene.render.fps=24;scene.frame_set(cursor-1)
    scene['study_sha256']=sha(root/'assembly/LOOSE-STUDY.json');scene['limitations']=json.dumps(study['geometry_status']);scene['physical_completion_verified']=False
    finish_view(scene);bpy.ops.wm.save_as_mainfile(filepath=str(out/'loose-chassis-sequence.blend'))
    manifest=dict(study_sha256=scene['study_sha256'],tool_bound_sha256=sha(root/'econ-loose-tool/REPORT.json'),canonical_states=states,frames=frames,geometry_status=study['geometry_status'],physical_completion_verified=False)
    (out/'LOOSE-PLAYBACK.json').write_text(json.dumps(manifest,indent=2)+'\n')
    if args.render:
        scene.render.filepath=str(out/'loose-chassis.png');bpy.ops.render.render(write_still=True)
    if args.video:
        scene.render.resolution_x=640;scene.render.resolution_y=480;scene.cycles.samples=4
        scene.render.image_settings.file_format='FFMPEG';scene.render.ffmpeg.format='MPEG4';scene.render.ffmpeg.codec='H264';scene.render.filepath=str(out/'loose-chassis.mp4');bpy.ops.render.render(animation=True)
    print('LOOSE_BUILD_PASS',len(frames),flush=True)
if __name__=='__main__':main()
