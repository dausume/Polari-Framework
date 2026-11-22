"""Blender 3.6: build repeatable staged scenes from the assembly directory.
blender -b -t 2 --python this.py -- PACKAGE [TARGET_STAGE]
"""
import bpy
import json
import math
import os
import hashlib
from pathlib import Path
import sys
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT),str(ROOT/'modules')]
try:
    from mech.custom.chassis.staged_assembly import read, write, validate, replay, PrescribedAssemblyMotion
except ModuleNotFoundError:
    # Standalone delivery keeps the core module alongside this builder.
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from staged_assembly import read, write, validate, replay, PrescribedAssemblyMotion

args = sys.argv[sys.argv.index('--')+1:]
package = Path(args[0]).resolve()
index, stages = validate(package)
selection = replay(package,args[1] if len(args)>1 else None)
source = package/index['source_package_ref']
bindings = read(package/index['occurrences_ref'])
visual_quality=os.environ.get('POLARI_VISUALIZATION_LOD','balanced' if (package/'visualization/balanced-bindings.json').exists() else 'low' if (package/'visualization/low-bindings.json').exists() else 'source')
if visual_quality not in ('low','balanced','source'): raise ValueError('unknown visualization LOD')
preview_bindings={}
if visual_quality in ('low','balanced'):
    preview=read(package/('visualization/'+visual_quality+'-bindings.json'))
    if preview['source_bindings_sha256']!=hashlib.sha256((package/index['occurrences_ref']).read_bytes()).hexdigest():raise ValueError('stale visualization LOD')
    preview_bindings=preview['instances']
    if set(preview_bindings)!=set(bindings):raise ValueError('incomplete visualization LOD')
out = package/'demos'
if visual_quality in ('low','balanced'):out=out/('preview-'+visual_quality)
if len(args)>1: out = out/'branches'/args[1]
out.mkdir(parents=True,exist_ok=True)
selected = selection['stage_refs']
FPS = 24; LENGTH = 144
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
loading = bpy.context.scene
meshes = {}; bounds = {}
colors = [(0.12,.55,.64,1),(.93,.37,.12,1),(.59,.66,.73,1),(.28,.64,.42,1)]
materials = []
for k,c in enumerate(colors):
    m = bpy.data.materials.new('Review appearance '+str(k));m.diffuse_color=c;materials.append(m)
required=set(stages[selection['target_stage_ref']]['output_instance_refs'])
for k,(ref,b) in enumerate((r,b) for r,b in bindings.items() if r in required):
    asset=preview_bindings[ref]['asset'] if preview_bindings else b['asset']
    path=(package if preview_bindings else source)/asset['path']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=asset['sha256']:raise ValueError('changed mesh '+ref)
    bpy.ops.import_mesh.stl(filepath=str(path))
    obj = bpy.context.object
    for v in obj.data.vertices: v.co *= .001
    obj.data.update()
    if visual_quality=='balanced':
        obj.data.use_auto_smooth=True;obj.data.auto_smooth_angle=math.radians(30)
        for face in obj.data.polygons:face.use_smooth=True
    meshes[ref] = obj.data
    coords = [v.co for v in obj.data.vertices]
    bounds[ref] = ([min(v[i] for v in coords) for i in range(3)], [max(v[i] for v in coords) for i in range(3)])
    label = b['label'].lower()
    material = materials[2] if any(s in label for s in ('screw','nut','bearing','washer','1515')) else materials[k%2]
    obj.data.materials.clear();obj.data.materials.append(material)
    bpy.data.objects.remove(obj,do_unlink=True)


def bbox(refs):
    if not refs: return Vector((0,0,.15)), .25
    lo = Vector([min(bounds[r][0][i] for r in refs) for i in range(3)])
    hi = Vector([max(bounds[r][1][i] for r in refs) for i in range(3)])
    return (lo+hi)/2, max(.15,(hi-lo).length)


def scene_new(name):
    s=bpy.data.scenes.new(name);s.render.engine='BLENDER_WORKBENCH'
    s.render.resolution_x=1280;s.render.resolution_y=800;s.render.resolution_percentage=75
    s.render.fps=FPS;s.frame_end=LENGTH
    s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS'
    s.world=bpy.data.worlds.new(name+' world');s.world.color=(.025,.035,.05)
    sh=s.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.background_type='WORLD'
    sh.show_shadows=False;sh.show_cavity=False;s.display.render_aa='OFF'
    s['motion_type']='PrescribedMotion';s['physics_simulation']=False
    s['source_definition_revision']=index['source_definition_revision']
    s['physical_completion']=False;s['visualization_lod']=visual_quality
    return s


def camera(s,refs):
    center,size=bbox(refs)
    data=bpy.data.cameras.new(s.name+' camera');data.type='ORTHO';data.ortho_scale=max(.65,size*1.8)
    obj=bpy.data.objects.new(s.name+' camera',data);s.collection.objects.link(obj)
    obj.location=center+Vector((.8,-1.1,.7))*max(.6,size)
    obj.rotation_euler=(center-obj.location).to_track_quat('-Z','Y').to_euler();s.camera=obj
    return obj


def text(s,cam,name,body,y,size=.018,color=(.88,.92,.96,1)):
    data=bpy.data.curves.new(name,'FONT');data.body=body;data.size=size
    obj=bpy.data.objects.new(name,data);s.collection.objects.link(obj)
    obj.parent=cam;obj.location=(-cam.data.ortho_scale*.46,y,-1)
    material=bpy.data.materials.new(name+' ink');material.diffuse_color=color;data.materials.append(material)
    return obj


def visibility(obj,start,end,initial=True):
    for f,hidden in ((1,initial),(start,False),(end+1,True)):
        obj.hide_render=hidden;obj.hide_viewport=hidden
        obj.keyframe_insert('hide_render',frame=f);obj.keyframe_insert('hide_viewport',frame=f)
    if obj.animation_data:
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path in ('hide_render','hide_viewport'):
                for key in fc.keyframe_points:key.interpolation='CONSTANT'


def add_objects(s,refs):
    objects={}
    for ref in refs:
        obj=bpy.data.objects.new(bindings[ref]['label'].split(' / ')[-1][:35],meshes[ref]);s.collection.objects.link(obj)
        obj['instance_ref']=ref;obj['asset_sha256']=bindings[ref]['asset']['sha256']
        obj['source_world_mesh']=True;obj['motion_type']='PrescribedMotion'
        obj['visualization_lod']=visual_quality
        obj['physical_geometry_usable']=False
        if preview_bindings:obj['render_asset_sha256']=preview_bindings[ref]['asset']['sha256']
        objects[ref]=obj
    return objects


def animate(objects,stage,first):
    approach=read(package/stage['motion_approach_ref'])
    for record in approach['motions']:
        motion=PrescribedAssemblyMotion(**{k:tuple(record[k]) if k in ('moving_instance_refs','offset_mm') else record[k] for k in PrescribedAssemblyMotion.__dataclass_fields__})
        for ref in motion.moving_instance_refs:
            obj=objects[ref]
            times=sorted(set((0.,motion.start_seconds,motion.start_seconds+motion.duration_seconds,(LENGTH-1)/FPS)))
            for seconds in times:
                obj.location=Vector(motion.offset(seconds))*.001
                obj.keyframe_insert('location',frame=first+seconds*FPS)
    for obj in objects.values():
        if obj.animation_data:
            for fc in obj.animation_data.action.fcurves:
                if fc.data_path=='location':
                    keys=fc.keyframe_points
                    for k,key in enumerate(keys):
                        key.interpolation='BEZIER';key.handle_left_type='FREE';key.handle_right_type='FREE'
                        before=keys[k-1].co.x if k else key.co.x-1
                        after=keys[k+1].co.x if k+1<len(keys) else key.co.x+1
                        key.handle_left=(key.co.x-(key.co.x-before)/3,key.co.y)
                        key.handle_right=(key.co.x+(after-key.co.x)/3,key.co.y)


def caption(s,cam,stage,k,start=None):
    scale=cam.data.ortho_scale; top=scale*.625/2
    typ='PHASED / parts to module' if stage['kind']=='preassembly' else 'PHASED / child modules to parent'
    label=stage['label'].replace('xyz-movement-assemblies/','motion / ')
    if visual_quality in ('low','balanced'):label=label.replace('Complete pinned Voron 0.2 CAD snapshot','Voron 0.2 - '+visual_quality+' preview')
    lines=[('Stage %02d / %02d   %s'%(k+1,len(selected),typ),top*.88,.021),
           (label,top*.73,.024),
           ('%d geometry units | %d child stages | %d unbound branches'%(len(stage['output_instance_refs']),len(stage['child_stage_refs']),len(stage['unbound_branch_refs'])),-top*.72,.016),
           ('PHASED VISUALIZATION | '+('full pinned CAD; geometry unproved' if index.get('source_coverage')=='full-pinned-CAD-display' else 'partial source; geometry unproved'),-top*.84,.015),
           (('Display LOD; precision physics geometry retained separately.' if visual_quality in ('low','balanced') else 'Parts may phase through geometry. This is not a real assembly method.'),-top*.94,.012)]
    if not stage['output_instance_refs']:
        lines.append(('AWAITING PART DEFINITIONS / GEOMETRY',0,.026))
    for n,(body,y,size) in enumerate(lines):
        obj=text(s,cam,'stage caption '+str(k)+' '+str(n),body,y,size*scale)
        if start is not None: visibility(obj,start,start+LENGTH-1)


scene_map={}; render_checks=[]
for k,ref in enumerate(selected):
    stage=stages[ref]
    s=scene_new('%02d %s'%(k+1,stage['label'].split('/')[-1]))
    s['stage_ref']=ref;s['checklist_step_refs']=json.dumps(stage['checklist_step_refs'])
    s['unbound_branch_refs']=json.dumps(stage['unbound_branch_refs'])
    objects=add_objects(s,stage['output_instance_refs']);cam=camera(s,stage['output_instance_refs'])
    animate(objects,stage,1);caption(s,cam,stage,k)
    s.timeline_markers.new('Parts / child outputs staged',frame=1)
    s.timeline_markers.new('Assembly motions',frame=25)
    s.timeline_markers.new('Source pose / review only',frame=120)
    s.frame_set(1);scene_map[ref]=s.name
    render_checks.append({'scene':s.name,'stage_ref':ref,'parts':len(objects),'final_frame':LENGTH})

# Continuous replay visits each prerequisite once and then its parent.
whole=scene_new('00 Continuous assembly tree')
whole.frame_end=len(selected)*LENGTH
objects=add_objects(whole,stages[selection['target_stage_ref']]['output_instance_refs'])
for obj in objects.values():
    obj.hide_render=True;obj.hide_viewport=True
    obj.keyframe_insert('hide_render',frame=1);obj.keyframe_insert('hide_viewport',frame=1)
for k,ref in enumerate(selected):
    stage=stages[ref];first=1+k*LENGTH
    cam=camera(whole,stage['output_instance_refs'])
    marker=whole.timeline_markers.new('%02d %s'%(k+1,stage['label']),frame=first);marker.camera=cam
    caption(whole,cam,stage,k,first)
    subset={r:objects[r] for r in stage['output_instance_refs']}
    # Preserve earlier visibility keys: only add the active interval here.
    for obj in subset.values():
        for f,hide in ((first,False),(first+LENGTH,True)):
            obj.hide_render=hide;obj.hide_viewport=hide
            obj.keyframe_insert('hide_render',frame=f);obj.keyframe_insert('hide_viewport',frame=f)
    animate(subset,stage,first)
for obj in objects.values():
    for fc in obj.animation_data.action.fcurves:
        if fc.data_path in ('hide_render','hide_viewport'):
            for key in fc.keyframe_points:key.interpolation='CONSTANT'
whole['stage_order']=json.dumps(selected)
whole['replay_selection']=json.dumps(selection)
for filename in ('index.json','bindings/occurrences.json','workflow/assembly-tree.json','workflow/plan.json'):
    txt=bpy.data.texts.new(filename);txt.write((package/filename).read_text())
for ref in selected:
    txt=bpy.data.texts.new('stage:'+ref);txt.write(json.dumps(stages[ref],indent=2))
    txt=bpy.data.texts.new('approach:'+ref);txt.write((package/stages[ref]['motion_approach_ref']).read_text())
bpy.data.scenes.remove(loading)
bpy.context.window.scene=whole;whole.frame_set(0);bpy.context.view_layer.update();whole.frame_set(1)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.color_type='MATERIAL'
            area.spaces.active.clip_start=.001
if (package/'appearance/materials.json').exists():
    import importlib.util
    appearance_spec=importlib.util.spec_from_file_location('assembly_appearance',Path(__file__).with_name('assembly_appearance.py'))
    appearance_module=importlib.util.module_from_spec(appearance_spec);appearance_spec.loader.exec_module(appearance_module)
    appearance_module.apply(package,quality=visual_quality)
filename='assembly-tree.blend' if len(args)==1 else args[1]+'.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(out/filename))
write(out/('scene-index.json' if len(args)==1 else args[1]+'-scene-index.json'),{'blend':filename,'continuous_scene':whole.name,'stage_scenes':scene_map,'checks':render_checks,'replay':selection})
# Review images at the final pose of representative parent/leaf stages.
for ref in selected:
    if ref.endswith(('xy-a-drive','xy-a-idler','z-bed-carrier','-chassis','-root')):
        s=bpy.data.scenes[scene_map[ref]];bpy.context.window.scene=s;s.frame_set(0);bpy.context.view_layer.update();s.frame_set(LENGTH);bpy.context.view_layer.update()
        s.render.filepath=str(out/(ref+'.png'))
        bpy.ops.render.render(write_still=True)
print('STAGED_ASSEMBLY_READY',out/filename, len(selected),'stages')
