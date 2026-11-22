"""Build disposable display LODs; source CAD and physical bindings stay immutable.
Run on assembly-tree-materials.blend: --python this.py -- PACKAGE
"""
import bpy,json,sys,hashlib,time,bmesh
from pathlib import Path
p=Path(sys.argv[sys.argv.index('--')+1]);out=p/'visualization';out.mkdir(exist_ok=True);assets=out/'low';assets.mkdir(exist_ok=True)
s=bpy.data.scenes['00 Continuous assembly tree'];bpy.context.window.scene=s;s.frame_set(0);bpy.context.view_layer.update();s.frame_set(5472);bpy.context.view_layer.update()
for other in list(bpy.data.scenes):
 if other!=s:bpy.data.scenes.remove(other)
for o in list(s.objects):
 if o.hide_render or (o.type=='CAMERA' and o!=s.camera):bpy.data.objects.remove(o,do_unlink=True)
 else:o.animation_data_clear()
s.timeline_markers.clear();s.frame_start=1;s.frame_end=1;s.frame_set(1)
bpy.data.orphans_purge(do_recursive=True)
cache=json.loads((out/'low-bindings.json').read_text()) if (out/'low-bindings.json').exists() else {}
if cache and cache['source_bindings_sha256']!=hashlib.sha256((p/'bindings/occurrences.json').read_bytes()).hexdigest():raise ValueError('stale cached LOD')
if cache.get('simplification_policy')!='low-v2-component-envelopes':cache={}
objects=[o for o in s.objects if o.get('instance_ref')];bindings={};total_before=0;total_after=0
for i,o in enumerate(objects):
 bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
 if o.data.users>1:o.data=o.data.copy()
 ref=o['instance_ref'];source_count=len(o.data.polygons)
 cached=cache.get('instances',{}).get(ref)
 if cached:
  path=p/cached['asset']['path']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=cached['asset']['sha256']:raise ValueError('changed cached LOD '+ref)
  bpy.ops.import_mesh.stl(filepath=str(path));temp=bpy.context.object
  for v in temp.data.vertices:v.co*=.001
  o.data=temp.data;bpy.data.objects.remove(temp,do_unlink=True)
  bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
  source_count=cached['source_triangles']
 before=len(o.data.polygons);role=o.get('appearance_ref','unassigned')
 target=32 if role in ('steel','brass','magnet') else (160 if role.startswith('printed_') else 128)
 if 'purchased' in ref:target=512
 if ref in ('voron-full-body-part-feature3059','voron-full-body-part-feature3061'):target=2048
 if before>target:
  mod=o.modifiers.new('Display LOD only','DECIMATE');mod.ratio=max(.00001,target/before);mod.use_collapse_triangulate=True
  bpy.ops.object.modifier_apply(modifier=mod.name)
 representation=cached.get('display_representation','decimated-source-surface') if cached else 'decimated-source-surface'
 if 'purchased' in ref and len(o.data.polygons)>target:
  bm=bmesh.new();bm.from_mesh(o.data);hull=bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False)
  garbage=list(set(hull.get('geom_interior',[])+hull.get('geom_unused',[])))
  if garbage:bmesh.ops.delete(bm,geom=garbage,context='VERTS')
  bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free()
  representation='purchased-component-convex-envelope'
 after=len(o.data.polygons);total_before+=source_count;total_after+=after
 o['geometry_role']='visualization-only';o['source_instance_ref']=ref;o['source_triangles']=source_count
 path=assets/(ref+'.stl')
 # Blender scene is meters; existing assembly builder expects STL coordinates in mm.
 bpy.ops.export_mesh.stl(filepath=str(path),use_selection=True,global_scale=1000,ascii=False)
 bindings[ref]={'asset':{'path':str(path.relative_to(p)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()},'source_instance_ref':ref,'triangles':after,'source_triangles':source_count,'display_representation':representation,'physical_geometry_usable':False}
 if i%50==0:print('LOD_PROGRESS',i,len(objects),total_after,flush=True)
# Cheap optical approximation for interaction, separate from physical optical presets.
for m in bpy.data.materials:
 if m.get('appearance_ref')=='glass':
  m.diffuse_color=(.7,.85,.9,.12);bsdf=m.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Transmission'].default_value=0;bsdf.inputs['Alpha'].default_value=.12
  m.blend_method='BLEND';m.shadow_method='NONE';m.use_screen_refraction=False
for a in bpy.context.screen.areas:
 if a.type=='VIEW_3D':a.spaces.active.shading.type='MATERIAL';a.spaces.active.region_3d.view_perspective='CAMERA'
s.render.engine='BLENDER_EEVEE';s.eevee.use_ssr=False;s.eevee.use_ssr_refraction=False;s.eevee.use_gtao=False;s.eevee.use_soft_shadows=False;s.eevee.taa_render_samples=8
s['geometry_role']='visualization-only';s['physical_geometry_usable']=False
bpy.data.orphans_purge(do_recursive=True)
(out/'low-bindings.json').write_text(json.dumps({'schema':'polari.visualization-bindings.v1','simplification_policy':'low-v2-component-envelopes','source_bindings_sha256':hashlib.sha256((p/'bindings/occurrences.json').read_bytes()).hexdigest(),'physical_geometry_usable':False,'instances':bindings},indent=2)+'\n')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'voron-low.blend'))
# Merge only the static browser overview, by material. Detail/animation uses per-part assets above.
groups={}
for o in objects:groups.setdefault(o.get('appearance_ref','unassigned'),[]).append(o)
for role,group in groups.items():
 bpy.ops.object.select_all(action='DESELECT')
 refs=[o['instance_ref'] for o in group]
 for o in group:o.select_set(True)
 bpy.context.view_layer.objects.active=group[0]
 bpy.ops.object.join();o=bpy.context.object;o.name='Overview / '+role;o['source_instance_refs']=refs;o['selection_scope']='material-group; request part detail for precise picking'
 for key in ('instance_ref','source_instance_ref','source_triangles','asset_sha256'):
  if key in o:del o[key]
bpy.ops.object.select_all(action='DESELECT')
for o in s.objects:
 if o.type=='MESH':o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/'voron-low.glb'),export_format='GLB',use_selection=True,export_extras=True,export_animations=False,export_cameras=False,export_lights=False,export_materials='EXPORT')
(out/'BUILD.json').write_text(json.dumps({'source_triangles':total_before,'preview_triangles':total_after,'units':len(bindings),'material_batches':len(groups),'source_geometry_changed':False,'physical_geometry_usable':False},indent=2)+'\n')
print('LOD_READY',total_before,total_after,len(groups),flush=True)
