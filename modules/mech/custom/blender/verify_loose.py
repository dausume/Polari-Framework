"""Reopen loose study and independently reconstruct source geometry and all poses."""
import argparse,json,math,sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from chassis_contracts import validate_loose_bound,replay

def digest(obj):return geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(p.vertices) for p in obj.data.polygons])
def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root;out=args.out
    study=read(root/'assembly/LOOSE-STUDY.json');bound=validate_loose_bound(root,read(root/'econ-loose-tool/REPORT.json'))
    for e in study['evidence'].values():verified(root,e['path'],e['sha256'])
    replay(study['recipe'],verified_evidence=study['evidence'])
    bpy.ops.wm.open_mainfile(filepath=str(out/'loose-chassis-sequence.blend'));scene=bpy.context.scene
    if scene.frame_end!=216 or scene.render.fps!=24 or scene['study_sha256']!=sha(root/'assembly/LOOSE-STUDY.json'):raise ValueError('Scene timing/provenance mismatch')
    originals={r['instance_ref']:bpy.data.objects[r['instance_ref']] for r in study['geometry_bindings']}
    for binding in study['geometry_bindings']:
        a=binding['asset'];path=verified(root,a['path'],a['sha256'])
        bpy.ops.import_mesh.stl(filepath=str(path));reference=bpy.context.object
        for v in reference.data.vertices:v.co*=.001
        reference.data.update()
        if digest(reference)!=digest(originals[binding['instance_ref']]):raise ValueError('Reopened source geometry changed')
        bpy.data.objects.remove(reference,do_unlink=True)
    plan=study['animation_plan'];t=plan['tools_separate'][0];tool=bpy.data.objects['Separate tool - no BOM quantity']
    radius=t['across_flats_mm']/math.sqrt(3)
    expected_vertices=[(x*.001,radius*math.cos(i*math.pi/3)*.001,radius*math.sin(i*math.pi/3)*.001) for x in (0,bound['shaft_length_mm']) for i in range(6)]
    expected_faces=[tuple(reversed(range(6))),tuple(range(6,12))]+[(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)]
    if digest(tool)!=geometry_digest(expected_vertices,expected_faces):raise ValueError('Physical shaft geometry changed')
    durations=[24,72,24,24,72];cursor=1;maximum=0.
    for index,(op,duration) in enumerate(zip(study['recipe']['operations'],durations)):
        if scene.timeline_markers[op['id']].frame!=cursor:raise ValueError('Wrong operation marker')
        for j in range(duration):
            frame=cursor+j;u=j/(duration-1);scene.frame_set(frame);deps=bpy.context.evaluated_depsgraph_get()
            for ref,obj in originals.items():
                evaluated=obj.evaluated_get(deps);expected=[0,0,0]
                if ref==plan['E_slide']['instance_ref']:
                    expected=[(a+(b-a)*(u if index==1 else int(index>1)))*.001 for a,b in zip(plan['E_slide']['start_offset_mm'],plan['E_slide']['end_offset_mm'])]
                maximum=max(maximum,max(abs(evaluated.location[k]-expected[k]) for k in range(3)))
                if max(abs(evaluated.rotation_quaternion[k]-[1,0,0,0][k]) for k in range(4))>1e-7:raise ValueError('Unexpected body rotation')
                expected_hidden=ref==plan['rear_upright']['instance_ref'] and index<2
                if evaluated.hide_render!=expected_hidden:raise ValueError('Wrong body visibility')
            ev=tool.evaluated_get(deps);tip=t['far_x_mm']+(t['near_x_mm']-t['far_x_mm'])*(u if index==4 else 0)
            target=[tip*.001]+[v*.001 for v in t['axis_yz_mm']]
            maximum=max(maximum,max(abs(ev.location[k]-target[k]) for k in range(3)))
            roll=math.radians(t['roll_degrees'])*(u if index==3 else int(index>3))
            if abs(ev.rotation_euler.x-roll)>1e-7 or abs(ev.rotation_euler.y)+abs(ev.rotation_euler.z)>1e-7 or ev.hide_render!=(index<3):raise ValueError('Tool pose/visibility mismatch')
            # Every vertex must remain within the checked outside cylinder or translation prism.
            if index>=3:
                for v in ev.data.vertices:
                    q=ev.matrix_world@v.co;x=q.x*1000;y=q.y*1000-t['axis_yz_mm'][0];z=q.z*1000-t['axis_yz_mm'][1]
                    if index==3:
                        if not t['far_x_mm']-1e-4<=x<=t['far_x_mm']+bound['shaft_length_mm']+1e-4 or y*y+z*z>(t['across_flats_mm']/math.sqrt(3)+1e-4)**2:raise ValueError('Outside roll leaves bound')
                    else:
                        if not t['near_x_mm']-1e-4<=x<=t['far_x_mm']+bound['shaft_length_mm']+1e-4:raise ValueError('Tail leaves bound')
                        for k in range(6):
                            a=math.radians(t['roll_degrees'])+(k+.5)*math.pi/3
                            if y*math.cos(a)+z*math.sin(a)>t['across_flats_mm']/2+1e-4:raise ValueError('Shaft leaves hex bound')
        cursor+=duration
    if maximum>1e-7:raise ValueError('Pose drift')
    result=dict(frames_checked=216,source_meshes_checked=4,max_position_error_m=maximum,source_geometry_exact=True,visibility_and_tool_bounds_pass=True,physical_completion_verified=False,limitations=study['geometry_status'])
    (out/'LOOSE-REOPEN.json').write_text(json.dumps(result,indent=2)+'\n');print('LOOSE_REOPEN_PASS',json.dumps(result),flush=True)
if __name__=='__main__':main()
