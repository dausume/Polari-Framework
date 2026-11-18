"""Independent source-STL versus reopened scene and full shaft path checks."""
import argparse
import json
import math
from pathlib import Path
import struct
import sys
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from chassis_contracts import load_package
from contracts import sha


def stl_bounds(path):
    data=Path(path).read_bytes();count=struct.unpack_from('<I',data,80)[0]
    if len(data)!=84+50*count:raise ValueError('Expected binary STL')
    lo=[float('inf')]*3;hi=[float('-inf')]*3
    for i in range(count):
        pts=struct.unpack_from('<9f',data,84+50*i+12)
        for k,v in enumerate(pts):
            if not math.isfinite(v):raise ValueError('Nonfinite source STL')
            j=k%3;lo[j]=min(lo[j],v);hi[j]=max(hi[j],v)
    return lo+hi


def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('blend',type=Path);p.add_argument('--video',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    source,states,datum,access=load_package(args.root)
    bpy.ops.wm.open_mainfile(filepath=str(args.blend))
    scene=bpy.data.scenes['Chassis - verified shaft access'];bpy.context.window.scene=scene
    errors=[]
    for row in source['objects']:
        obj=scene.objects[row['instance_ref']]
        assert obj['mesh_sha256']==row['mesh']['sha256'] and obj['unit_conversion_count']==1
        assert tuple(obj.location)==(0,0,0) and tuple(obj.scale)==(1,1,1)
        coords=[obj.matrix_world@v.co for v in obj.data.vertices]
        actual=[min(v[i] for v in coords)*1000 for i in range(3)]+[max(v[i] for v in coords)*1000 for i in range(3)]
        expected=stl_bounds(args.root/row['mesh']['path'])
        error=max(abs(a-b) for a,b in zip(actual,expected));assert error<.001
        errors.append(error)
    tool=scene.objects['Driver shaft - screw absent']
    plan=json.loads(scene['playback_json']);t=access['tool'];axis=datum['datum_contact_boundary_mm']
    max_error=0
    for state in plan['frames']:
        scene.frame_set(state['frame']);evaluated=tool.evaluated_get(bpy.context.evaluated_depsgraph_get())
        max_error=max(max_error,(evaluated.location-Vector(state['tip_mm'])*.001).length*1000)
        pts=[evaluated.matrix_world@v.co for v in evaluated.data.vertices]
        assert min(v.x for v in pts)*1000>=t['near_x_mm']-.001
        assert max(v.x for v in pts)*1000<=t['far_x_mm']+.001
        # Convex hex half-planes at each flat-normal direction, exactly matching sweep phase.
        for v in pts:
            y,z=v.y*1000-axis[1],v.z*1000-axis[2]
            for k in range(6):
                normal=math.pi/6+k*math.pi/3
                assert y*math.cos(normal)+z*math.sin(normal)<=t['shaft_across_flats_mm']/2+.001
    assert max_error<.001
    report=dict(reopened=True,blender_version=bpy.app.version_string,source_object_count=len(errors),
        source_bound_error_mm=max(errors),frames_checked=len(plan['frames']),motion_error_mm=max_error,
        all_shaft_vertices_inside_verified_sweep=True,source_scene_sha256=sha(args.root/'assembly/SCENE.json'),
        physical_completion_verified=False,limits=access['limits'])
    args.blend.with_name('CHASSIS-REOPEN.json').write_text(json.dumps(report,indent=2)+'\n')
    print('CHASSIS_REOPEN_PASS',json.dumps(report),flush=True)
    if args.video:
        scene.render.resolution_x=960;scene.render.resolution_y=720;scene.cycles.samples=8
        scene.render.image_settings.file_format='FFMPEG';scene.render.ffmpeg.format='MPEG4';scene.render.ffmpeg.codec='H264'
        scene.render.filepath=str(args.blend.with_name('chassis-shaft-access.mp4'))
        bpy.ops.render.render(animation=True)


if __name__=='__main__':main()
