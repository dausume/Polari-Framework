"""14 source-axis annotations, never screw placements; frozen131 geometry retained."""
import json,sys,math
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from build_scenes import setup,material
from engineering_display import caption,frozen_inventory,write
ROOT=Path.home()/'collab/chassis-20261118';SOURCE=ROOT/'missing-frame-screw-datum-audit';OUT=ROOT/'econ-frame-axis-review'
PIN='4dee3ee9eb92f28a6bafbca8d22317c67e5892de57796bb79cec49f2f4f2fe7e';NATIVE=OUT/'frame-axis-annotations.blend'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def load():
    assert sha(SOURCE/'AXIS-CONSTRAINTS.json')==PIN
    for name,pin in read(SOURCE/'MANIFEST.json')['files'].items():verified(SOURCE,name,pin)
    axes=read(SOURCE/'AXIS-CONSTRAINTS.json')['joint_constraints'];assert len(axes)==14
    source=read(ROOT/'frame-hardware-rows/ROWS.json');refs={r['instance_ref']:r for r in source['geometry_bindings']}
    assert {a['requirement_id'] for a in axes}=={r['id'] for r in source['manual_unplaced_requirements']}
    for axis in axes:
        for key in ['threaded_end_beam','capture_beam']:
            b=axis[key];ref=b['canonical123_instance_ref'];assert refs[ref]['source_occurrence_key']==b['source_occurrence_key'] and refs[ref]['source_pd']==b['source_pd']
        f=axis['constraint_frame'];assert f['units']=='mm'
        assert all(f[k] is None for k in ['axial_underhead_coordinate_mm','clock_angle_rad','thread_phase_rad','rigid_transform'])
        assert abs(sum(v*v for v in f['axis_head_to_tip_world'])-1)<1e-10
    return axes

def paths(axis):
    f=axis['constraint_frame'];anchor=Vector(f['source_world_axis_point_mm']);direction=Vector(f['axis_head_to_tip_world'])
    normal=direction.cross(Vector((0,0,1)))
    if normal.length<.1:normal=direction.cross(Vector((0,1,0)))
    normal.normalize();tail=anchor-direction*40;tip=anchor-direction*22
    return [[list(tail),list(anchor)],[list(tip-direction*5+normal*3),list(tip),list(tip-direction*5-normal*3)]]

def main():
    OUT.mkdir(exist_ok=True);before=frozen_inventory(ROOT);axes=load();base=read(ROOT/'econ-canonical131/BUILD.json');records={r['instance_ref']:r for r in base['records']}
    if '--verify' not in sys.argv and '--render' not in sys.argv:
        path=ROOT/'econ-canonical131/canonical131-context.blend';assert sha(path)==base['blend_sha256'];bpy.ops.wm.open_mainfile(filepath=str(path))
        objects=[o for o in bpy.data.objects if o.type=='MESH'];assert len(objects)==131
        overview=setup('Fourteen axis constraints',.62,(0,0,.145),(.55,-.65,.5));overview.view_settings.exposure=-1
        for o in objects:overview.collection.objects.link(o)
        for scene in list(bpy.data.scenes):
            if scene!=overview:bpy.data.scenes.remove(scene)
        for o in list(bpy.data.objects):
            if o.name not in overview.objects:bpy.data.objects.remove(o,do_unlink=True)
        gray=material('Static source context',(.09,.12,.16),.25,.5)
        for o in objects:o.data.materials.clear();o.data.materials.append(gray)
        mat=material('Axis annotation only',(.02,.8,.9),0,.3);arrows=[]
        for index,axis in enumerate(axes):
            data=bpy.data.curves.new('Axis annotation','CURVE');data.dimensions='3D';data.bevel_depth=.00065;data.bevel_resolution=2
            for line in paths(axis):
                spline=data.splines.new('POLY');spline.points.add(len(line)-1)
                for point,xyz in zip(spline.points,line):point.co=(*[v*.001 for v in xyz],1)
            obj=bpy.data.objects.new('Axis %02d %s'%(index+1,axis['requirement_id']),data);overview.collection.objects.link(obj);data.materials.append(mat)
            obj['axis_constraint_json']=json.dumps(axis,sort_keys=True);obj['requirement_id']=axis['requirement_id'];obj['annotation_only']=True;arrows.append(obj)
        point=Vector(axes[0]['constraint_frame']['source_world_axis_point_mm'])*.001
        detail=setup('Beam-end axis detail',.11,point,point+Vector((-.08,-.09,.065)));detail.view_settings.exposure=-1
        for obj in objects+arrows:detail.collection.objects.link(obj)
        for scene in [overview,detail]:
            scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.render.resolution_percentage=75;scene.frame_start=scene.frame_end=1
            caption(scene,scene.name+' | 14 missing fasteners remain UNPLACED\nCyan arrows: source beam-end axis and inward direction ONLY\nBeam END anchor is NOT underhead/zero engagement; seat, clock and phase UNKNOWN\nArrow lengths are display choices; no screw geometry, fit or physical completion',scene.camera.data.ortho_scale)
        bpy.context.window.scene=overview;bpy.ops.wm.save_as_mainfile(filepath=str(NATIVE))
        write(OUT/'BUILD.json',dict(blend_sha256=sha(NATIVE),base_blend_sha256=base['blend_sha256'],axis_sha256=PIN,axes=axes,display_paths_mm={a['requirement_id']:paths(a) for a in axes},arrow_dimensions_mm={'tail_outside_anchor':40,'arrowhead_outside_anchor':22,'head_length':5,'head_half_width':3},source_records=base['records'],new_screw_meshes=0))
        print('FRAME_AXIS_BUILD_PASS',flush=True)
    else:
        build=read(OUT/'BUILD.json');assert build['axis_sha256']==PIN and build['axes']==axes and sha(NATIVE)==build['blend_sha256'];bpy.ops.wm.open_mainfile(filepath=str(NATIVE))
        if '--verify' in sys.argv:
            objects=[o for o in bpy.data.objects if o.type=='MESH'];assert len(objects)==131 and {o['canonical_instance_ref'] for o in objects}==set(records)
            for o in objects:
                assert digest(o)==records[o['canonical_instance_ref']]['geometry_digest']
                assert tuple(o.location)==(0,0,0) and tuple(o.scale)==(1,1,1) and tuple(o.rotation_quaternion)==(1,0,0,0)
                assert not o.animation_data and not o.constraints and not o.modifiers
            arrows=[o for o in bpy.data.objects if o.get('annotation_only')];assert len(arrows)==14
            byid={a['requirement_id']:a for a in axes}
            for o in arrows:
                axis=byid[o['requirement_id']];assert json.loads(o['axis_constraint_json'])==axis
                for spline,expected in zip(o.data.splines,paths(axis)):
                    assert len(spline.points)==len(expected)
                    for p,xyz in zip(spline.points,expected):assert max(abs(p.co[i]*1000-xyz[i]) for i in range(3))<.00003
            for scene in bpy.data.scenes:
                assert len([o for o in scene.objects if o.type=='MESH'])==131 and len([o for o in scene.objects if o.get('annotation_only')])==14
            write(OUT/'REOPEN.json',dict(passed=True,blend_sha256=sha(NATIVE),build_sha256=sha(OUT/'BUILD.json'),source_digests_checked=131,axis_records_and_paths_checked=14,source_poses='identity',new_screw_meshes=0,physical_completion=False))
            print('FRAME_AXIS_REOPEN_PASS',flush=True)
        if '--render' in sys.argv:
            gate=read(OUT/'REOPEN.json');assert gate['passed'] and gate['blend_sha256']==sha(NATIVE) and gate['build_sha256']==sha(OUT/'BUILD.json')
            name=sys.argv[sys.argv.index('--render')+1];scene=bpy.data.scenes[name];bpy.context.window.scene=scene;scene.render.filepath=str(OUT/(name.replace(' ','-')+'.png'));bpy.ops.render.render(write_still=True)
    assert frozen_inventory(ROOT)==before
    write(OUT/'FROZEN-PRESERVATION.json',dict(passed=True,files=before))
if __name__=='__main__':main()
