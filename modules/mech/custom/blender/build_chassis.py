"""Read canonical scene + planned operations, display source and access replay."""
import argparse
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Quaternion

sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import sha,read
from chassis_contracts import load_package,access_timeline
from build_scenes import setup,material,text,finish_view,SHAPES


def mesh(root,row,mat,ref):
    path=root/row['mesh']['path']
    if bpy.app.version>=(4,0,0):bpy.ops.wm.stl_import(filepath=str(path))
    else:bpy.ops.import_mesh.stl(filepath=str(path))
    obj=bpy.context.object;obj.name=ref
    for v in obj.data.vertices:v.co*=.001
    obj.data.update();obj.data.materials.append(mat)
    obj['source_metadata']=json.dumps(row,sort_keys=True);obj['mesh_sha256']=row['mesh']['sha256']
    obj['unit_conversion_count']=1;obj['PolariRow']='MechPartInstance:'+ref
    obj['final_pose_json']=json.dumps(row['final_pose'],sort_keys=True)
    obj['animation_offset_mm']=[0.,0.,0.]
    obj['scope']=row['status']
    obj.location=[x*.001 for x in row['final_pose']['origin_mm']]
    obj.rotation_mode='QUATERNION';obj.rotation_quaternion=Quaternion(row['final_pose']['quaternion_wxyz'])
    return obj


def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--render',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    source,states,datum,access=load_package(root);timeline=access_timeline(source,states,datum,access)
    center=[v*.001 for v in datum['datum_contact_boundary_mm']]
    scene=setup('Chassis - verified shaft access',.18,center,(center[0]+.18,center[1]-.20,center[2]+.13))
    silver=material('Source beam appearance',(.37,.49,.57),.75,.38)
    blue=material('Verified shaft envelope subset',(.05,.58,.38),.65,.28)
    red=material('Unverified head candidate',(.8,.11,.05),.65,.32)
    for row in source['objects']:mesh(root,row,silver,row['instance_ref'])
    t=access['tool'];length=15.
    # Same hex phase as the FreeCAD sweep: Y=r*cos(theta), Z=r*sin(theta).
    points,faces=SHAPES['axial_mesh']('cylinder',{'radius':t['shaft_across_flats_mm']/math.sqrt(3)/10,
        'height':length/10,'center':[length/20,0,0],'axis':'x'},n_lon=6,cap_base=True,cap_top=True)
    data=bpy.data.meshes.new('Driver shaft');data.from_pydata([[c*.01 for c in v] for v in points],[],faces);data.update()
    shaft=bpy.data.objects.new('Driver shaft - screw absent',data);scene.collection.objects.link(shaft);shaft.data.materials.append(blue)
    shaft['tool_report_sha256']=sha(root/'tool-access/TOOL_ACCESS.json')
    shaft['geometry_rule']='same cross-section and phase, 15mm segment wholly inside verified convex sweep'
    shaft['physical_scope']='shaft clearance only; no handle, screw or socket engagement'
    for state in timeline['frames']:
        shaft.location=[x*.001 for x in state['tip_mm']]
        shaft.keyframe_insert(data_path='location',frame=state['frame'])
    for fc in shaft.animation_data.action.fcurves:
        for key in fc.keyframe_points:key.interpolation='LINEAR'
    scene.frame_end=144;scene.render.fps=24;scene.frame_set(96)
    for name,frame in [('inspect-source-corner',1),('approach-shaft-only',25),('withdraw',97)]:scene.timeline_markers.new(name,frame=frame)
    scene['playback_json']=json.dumps(timeline,sort_keys=True)
    scene['physical_status']=source['physical_status'];scene['source_scene_sha256']=sha(root/'assembly/SCENE.json')
    # Candidate gets its own static diagnostic scene; never included in clear path.
    diagnostic=setup('Chassis - pending head fit',.045,center,(center[0]+.07,center[1]-.06,center[2]+.05))
    for row in source['objects']:mesh(root,row,silver,row['instance_ref']+' diagnostic')
    for row in source['candidates']:
        o=mesh(root,row,red,row['id']);o['PolariRow']='';o['installed']=False
    diagnostic['status']='CANDIDATE ONLY: head/fillet interference reported; no valid tightening state'
    diagnostic['source_scene_sha256']=sha(root/'assembly/SCENE.json')
    for current in (scene,diagnostic):
        bpy.context.window.scene=current;finish_view(current)
        if args.render:
            current.render.filepath=str(out/('shaft-access.png' if current==scene else 'head-fit-pending.png'))
            bpy.ops.render.render(write_still=True)
    bpy.context.window.scene=scene;finish_view(scene)
    path=out/'source-chassis-access.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path))
    (out/'PLAYBACK.json').write_text(json.dumps(timeline,indent=2)+'\n')
    (out/'BUILD.json').write_text(json.dumps(dict(blender_version=bpy.app.version_string,
        script_sha256=sha(__file__),scene_sha256=sha(root/'assembly/SCENE.json'),blend_sha256=sha(path),
        planned_operations=len(states['states']),frames=144,physical_completion_verified=False),indent=2)+'\n')
    print('CHASSIS_BUILD_PASS',path,flush=True)


if __name__=='__main__':main()
