"""23 discrete color-highlight steps; existing geometry stays at source final poses."""
import sys,json
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,geometry_digest
from frame_staging_contracts import load
from build_scenes import setup
from display_labels import label
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-frame-staging';BASE=ROOT/'econ-canonical131'
SELECTED=(.85,.32,.035,1);BACKGROUND=(.055,.085,.12,1)
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def main():
 OUT.mkdir(exist_ok=True);plan,bundle,qualification=load(ROOT);base=read(BASE/'BUILD.json');base_blend=BASE/'canonical131-context.blend';assert sha(base_blend)==base['blend_sha256']
 refs={r['instance_ref']:r for r in bundle['geometry_bindings']};records={r['instance_ref']:r for r in base['records']};path=OUT/'frame-staging-highlights.blend'
 if '--verify' not in sys.argv:
  bpy.ops.wm.open_mainfile(filepath=str(base_blend));objects=[o for o in bpy.data.objects if o.type=='MESH'];assert len(objects)==131
  scene=setup('Manual frame highlights',.56,(0,0,.17),(.55,-.65,.55));scene.cycles.samples=8;scene.view_settings.exposure=-1;scene.frame_start=1;scene.frame_end=23;scene.render.fps=1
  for o in objects:scene.collection.objects.link(o)
  for old in list(bpy.data.scenes):
   if old!=scene:bpy.data.scenes.remove(old)
  for o in list(bpy.data.objects):
   if o.name not in scene.objects:bpy.data.objects.remove(o,do_unlink=True)
  mat=bpy.data.materials.new('Presentation highlight only');mat.use_nodes=True;nodes=mat.node_tree.nodes;bs=nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=.48;bs.inputs['Metallic'].default_value=.25;info=nodes.new('ShaderNodeObjectInfo');mat.node_tree.links.new(info.outputs['Color'],bs.inputs['Base Color'])
  captions=[]
  for index,(op,stage) in enumerate(zip(plan['recipe']['operations'],plan['staging_illustrations']),1):
   highlighted=set(stage['part_refs'])
   for o in objects:
    o.data.materials.clear();o.data.materials.append(mat);o.color=SELECTED if o['canonical_instance_ref'] in highlighted else BACKGROUND;o.keyframe_insert('color',frame=index)
   pages=op['evidence']['manual_pages'];pages=', '.join(str(p['page'] if isinstance(p,dict) else p) for p in pages)
   req=stage['unplaced_requirement_ref'];callout=('M3x10 requirement UNPLACED: '+req) if req else 'No missing screw installed; highlights show existing source parts only'
   body=f'{index:02d}/23 | '+op['id'].split('.')[-1]+f' | manual pages {pages}\n'+callout+'\nSource-final-pose context only; no physical motion or completed assembly\n90 physical gates unresolved; known source interference retained.'
   text=label(scene,body,.56);text.name=f'Caption {index:02d}';text['operation_id']=op['id'];text['unplaced_requirement_ref']=req or '';captions.append(text)
  for index,text in enumerate(captions,1):
   for frame in range(1,24):text.hide_render=frame!=index;text.hide_viewport=frame!=index;text.keyframe_insert('hide_render',frame=frame);text.keyframe_insert('hide_viewport',frame=frame)
  for o in [*objects,*captions]:
   if o.animation_data:
    for fc in o.animation_data.action.fcurves:
     for key in fc.keyframe_points:key.interpolation='CONSTANT'
  scene['scope']='Manual dependency order shown as discrete highlighting, not physical replay';scene.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(path))
  (OUT/'BUILD.json').write_text(json.dumps(dict(qualification=qualification,plan=plan,base_blend_sha256=sha(base_blend),base_build_sha256=sha(BASE/'BUILD.json'),blend_sha256=sha(path),source_records=base['records'],caption_names=[o.name for o in captions],geometry_poses='Identity at all23 steps; color/annotation visibility only',missing_screw_geometry_created=False),indent=2)+'\n');print('FRAME_STAGING_BUILD_PASS')
 else:
  report=read(OUT/'BUILD.json');assert report['plan']==plan and report['base_blend_sha256']==sha(base_blend) and report['base_build_sha256']==sha(BASE/'BUILD.json') and report['blend_sha256']==sha(path)
  bpy.ops.wm.open_mainfile(filepath=str(path));scene=bpy.context.scene;objects=[o for o in scene.objects if o.type=='MESH'];assert len(objects)==131 and {o['canonical_instance_ref'] for o in objects}==set(refs)
  if '--render-only' not in sys.argv:
   for o in objects:
    ref=o['canonical_instance_ref'];assert digest(o)==records[ref]['geometry_digest'];assert json.loads(o['canonical_binding_json'])==refs[ref]
    assert not o.parent and not o.constraints and not o.modifiers and not o.hide_render
    assert all(fc.data_path=='color' and all(k.interpolation=='CONSTANT' for k in fc.keyframe_points) for fc in o.animation_data.action.fcurves)
   checks=[]
   for frame,stage in enumerate(plan['staging_illustrations'],1):
    scene.frame_set(frame);highlighted=[]
    for o in objects:
     assert tuple(o.location)==(0,0,0) and tuple(o.rotation_quaternion)==(1,0,0,0) and tuple(o.scale)==(1,1,1)
     if max(abs(o.color[i]-SELECTED[i]) for i in range(4))<1e-6:highlighted.append(o['canonical_instance_ref'])
     else:assert max(abs(o.color[i]-BACKGROUND[i]) for i in range(4))<1e-6
    assert set(highlighted)==set(stage['part_refs']) and len(highlighted)==len(stage['part_refs'])
    visible=[bpy.data.objects[n] for n in report['caption_names'] if not bpy.data.objects[n].hide_render];assert len(visible)==1 and visible[0]['operation_id']==stage['operation_id'] and visible[0]['unplaced_requirement_ref']==(stage['unplaced_requirement_ref'] or '')
    if stage['unplaced_requirement_ref']:assert 'UNPLACED' in visible[0].data.body
    checks.append(dict(frame=frame,operation_id=stage['operation_id'],highlighted_refs=highlighted,unplaced_requirement_ref=stage['unplaced_requirement_ref']))
   assert scene.frame_start==1 and scene.frame_end==23
   (OUT/'REOPEN.json').write_text(json.dumps(dict(passed=True,blend_sha256=sha(path),build_sha256=sha(OUT/'BUILD.json'),source_mesh_digests_checked=131,step_checks=checks,unplaced_requirements=14,physical_motion=False,new_source_objects=0),indent=2)+'\n');print('FRAME_STAGING_REOPEN_PASS',flush=True)
  else:
   gate=read(OUT/'REOPEN.json');assert gate['passed'] and gate['blend_sha256']==sha(path) and gate['build_sha256']==sha(OUT/'BUILD.json')
  if '--frame' in sys.argv:
   frame=int(sys.argv[sys.argv.index('--frame')+1]);assert 1<=frame<=23;scene.frame_set(frame);scene.cycles.use_denoising=True;scene.render.resolution_percentage=75;scene.render.filepath=str(OUT/f'stage-{frame:02d}.png');bpy.ops.render.render(write_still=True)
if __name__=='__main__':main()
