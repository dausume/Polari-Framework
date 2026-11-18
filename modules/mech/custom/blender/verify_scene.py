"""Independent reopened-file checks; optionally render the continuous study."""
import argparse
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector, Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import geometry_digest,read,fastener_plan,validate_playback_plan,check_spin


def main():
    p=argparse.ArgumentParser();p.add_argument('blend',type=Path);p.add_argument('--video',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    bpy.ops.wm.open_mainfile(filepath=str(args.blend))
    manifest=read(args.blend.with_name('MANIFEST.json'))
    gallery=bpy.data.scenes['01 Beam source comparison']
    beams=[o for o in gallery.objects if 'asset_id' in o]
    assert len(beams)==6 and len({o['asset_id'] for o in beams})==6
    errors=[]
    for scene in bpy.data.scenes:
        for o in scene.objects:
            if 'asset_id' not in o:continue
            assert o.type=='MESH' and o['unit_conversion_count']==1
            assert tuple(o.scale)==(1,1,1)
            coords=[tuple(v.co) for v in o.data.vertices]
            digest=geometry_digest(coords,[tuple(p.vertices) for p in o.data.polygons])
            assert digest==manifest['geometry_digests'][o['asset_id']]==o['geometry_digest'],o.name
            assert all(math.isfinite(c) for v in coords for c in v)
            box=[min(v[i] for v in coords)*1000 for i in range(3)]+[max(v[i] for v in coords)*1000 for i in range(3)]
            error=max(abs(a-b) for a,b in zip(box,o['expected_bounds_mm']))
            assert error<=.05,(o.name,error)
            errors.append(error)
            if 'fixture_placement' in o:
                expected=json.loads(o['fixture_placement'])
                assert (o.location-Vector(expected['origin'])*.001).length<1e-7
                assert o.rotation_quaternion.rotation_difference(Quaternion(expected['rotation'])).angle<1e-6
    scene=bpy.data.scenes['03 Fastener motion study'];bpy.context.window.scene=scene
    plan=json.loads(scene['playback_json'])
    validate_playback_plan(plan,fastener_plan(Path(__file__).resolve().parents[4]))
    screw=scene.objects['Screw datum (head underside)'];driver=scene.objects['2 mm hex driver datum']
    error=0
    for state in plan['states']:
        scene.frame_set(state['frame'])
        graph=bpy.context.evaluated_depsgraph_get()
        evaluated_screw=screw.evaluated_get(graph);evaluated_driver=driver.evaluated_get(graph)
        error=max(error,abs(evaluated_screw.location.z*1000-state['head_z_mm']))
        check_spin(evaluated_screw.rotation_euler.z,evaluated_driver.rotation_euler.z,state['angle_rad'])
        gap=(evaluated_driver.location.z-evaluated_screw.location.z)*1000-plan['screw']['k']+plan['screw']['t_min']*.5
        assert abs(gap-state['driver_gap_mm'])<1e-5
    assert error<1e-5
    report=dict(blender_version=bpy.app.version_string,reopened=True,beam_count=6,
        beam_geometry_max_error_mm=max(errors),fixture_transform_pass=True,
        animation_frames_checked=len(plan['states']),motion_max_error_mm=error,
        physics_scope='prescribed kinematics checked; no collision, contact or torque validation',
        source_geometry='both distinct FreeCAD exports preserved')
    args.blend.with_name('REOPEN-VALIDATION.json').write_text(json.dumps(report,indent=2)+'\n')
    print('REOPEN_PASS',json.dumps(report),flush=True)
    if args.video:
        scene.render.resolution_x=720;scene.render.resolution_y=540;scene.cycles.samples=6
        scene.render.image_settings.file_format='FFMPEG';scene.render.ffmpeg.format='MPEG4';scene.render.ffmpeg.codec='H264'
        scene.render.filepath=str(args.blend.with_name('fastener-motion.mp4'))
        bpy.ops.render.render(animation=True)


if __name__=='__main__':main()
