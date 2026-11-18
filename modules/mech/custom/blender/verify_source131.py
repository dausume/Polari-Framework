"""Reimport123 independently, verify exact membership/identity, render gated stills."""
import json,sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,geometry_digest
from canonical_context import group,GROUPS
from source131_contracts import validate
ROOT=Path.home()/'collab/chassis-20261118/frame-hardware-rows';OUT=ROOT.parent/'econ-canonical131'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def main():
 contract,validation=validate(ROOT);report=read(OUT/'BUILD.json');blend=OUT/'canonical131-context.blend'
 assert sha(blend)==report['blend_sha256'] and sha(ROOT/'ROWS.json')==report['canonical_rows_sha256']
 assert report['manual_unplaced_requirements']==contract['manual_unplaced_requirements'];assert report['canonical_bindings']==contract['geometry_bindings'];assert report['validation']==validation
 bpy.ops.wm.open_mainfile(filepath=str(blend))
 if '--render-only' not in sys.argv:
  rows={r['instance_ref']:r for r in contract['geometry_bindings']};objects=[o for o in bpy.data.objects if o.type=='MESH'];assert len(objects)==131
  refs=[o['canonical_instance_ref'] for o in objects];assert len(set(refs))==131 and set(refs)==set(rows)
  records={r['instance_ref']:r for r in report['records']};assert len(records)==131
  for o in objects:
   ref=o['canonical_instance_ref'];row=rows[ref];record=records[ref]
   assert o.name==record['name'] and o['source_occurrence_key']==row['source_occurrence_key']
   assert json.loads(o['canonical_binding_json'])==row and o['mesh_qualification']==row['qualification'] and o['collision_approved']==False
   assert o['unit_conversion_count']==1 and o['source_units']=='mm' and o['mesh_units']=='m'
   assert tuple(o.location)==(0,0,0) and tuple(o.rotation_quaternion)==(1,0,0,0) and tuple(o.scale)==(1,1,1)
   assert not o.parent and not o.constraints and not o.modifiers and not o.animation_data and not o.hide_render
   bpy.ops.import_mesh.stl(filepath=str(ROOT/row['world_mesh']['path']));fresh=bpy.context.object
   for v in fresh.data.vertices:v.co*=.001
   fresh.data.update();assert digest(fresh)==digest(o)==record['geometry_digest'];bpy.data.objects.remove(fresh,do_unlink=True)
  memberships={}
  for name in ['Canonical131 overview','Rear source joint inspection']+[g+' inspection' for g in GROUPS]:
   scene=bpy.data.scenes[name];actual=[o['canonical_instance_ref'] for o in scene.objects if o.type=='MESH'];expected=[ref for ref,row in rows.items() if name in ('Canonical131 overview','Rear source joint inspection') or group(row)+' inspection'==name]
   assert len(actual)==len(set(actual)) and set(actual)==set(expected)==set(report['scene_membership'][name]);assert scene.frame_start==scene.frame_end==1
   memberships[name]=len(actual)
  result=dict(passed=True,blend_sha256=sha(blend),build_sha256=sha(OUT/'BUILD.json'),rows_sha256=sha(ROOT/'ROWS.json'),manifest_sha256=validation['manifest_sha256'],manifest_files_verified=201,independent_mesh_reimports=131,unique_mesh_objects=131,scene_memberships=memberships,world_poses='identity',unplaced_requirements_preserved=14,collision_approved=False)
  (OUT/'REOPEN.json').write_text(json.dumps(result,indent=2)+'\n');print('SOURCE131_REOPEN_PASS',flush=True)
 else:
  gate=read(OUT/'REOPEN.json');assert gate['passed'] is True and gate['blend_sha256']==sha(blend) and gate['build_sha256']==sha(OUT/'BUILD.json') and gate['rows_sha256']==sha(ROOT/'ROWS.json')
 if '--scene' in sys.argv:
  name=sys.argv[sys.argv.index('--scene')+1];assert name in report['scene_membership'];scene=bpy.data.scenes[name];bpy.context.window.scene=scene
  scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.render.resolution_percentage=75
  scene.render.filepath=str(OUT/(name.replace(' ','-')+'.png'));bpy.ops.render.render(write_still=True)
if __name__=='__main__':main()
