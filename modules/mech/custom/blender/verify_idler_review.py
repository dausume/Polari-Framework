"""Reopen static scenes and independently reimport every source mesh."""
import json,sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
ROOT=Path.home()/'collab';SRC=ROOT/'voron-20261117/cad-extract';OUT=ROOT/'chassis-20261118/econ-idler-review'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])
def main():
 report=read(OUT/'STACK-INVENTORY.json');blend=OUT/'idler-stack-inspection.blend';assert sha(blend)==report['blend_sha256']
 for path,h in report['inputs'].items():assert sha(Path(path))==h
 source={r['name']:r for r in read(SRC/'OCCURRENCES.json')['occurrences']};assert len(source)==13
 bpy.ops.wm.open_mainfile(filepath=str(blend));expected={}
 for key,row in source.items():
  bpy.ops.import_mesh.stl(filepath=str(verified(SRC,row['mesh']['path'],row['mesh']['sha256'])));o=bpy.context.object
  for v in o.data.vertices:v.co*=.001
  o.data.update();expected[key]=digest(o);bpy.data.objects.remove(o,do_unlink=True)
 counts={};max_error=0.
 for row in report['objects']:
  o=bpy.data.objects[row['name']];scene=bpy.data.scenes[row['scene']];assert o.name in scene.objects
  assert digest(o)==expected[row['occurrence_key']]==row['digest'];assert o['source_occurrence_key']==row['occurrence_key']
  assert tuple(o.scale)==(1,1,1) and tuple(o.rotation_quaternion)==(1,0,0,0)
  assert tuple(o['true_pose_origin_mm'])==(0,0,0) and o['conversion_count']==1 and o['source_units']=='mm'
  assert not o.animation_data and not o.constraints and not o.modifiers and not o.parent
  assert not o.hide_render and scene.frame_start==scene.frame_end==1
  assert list(o['display_offset_mm'])==row['offset_mm']
  error=max(abs(o.location[i]*1000-row['offset_mm'][i]) for i in range(3));max_error=max(max_error,error);assert error<1e-5
  if row['scene']=='Idler source':assert tuple(o.location)==(0,0,0)
  counts[row['scene']]=counts.get(row['scene'],0)+1
 assert counts=={'Idler source':13,'Idler exploded':6}
 for name,count in counts.items():assert len([o for o in bpy.data.scenes[name].objects if o.type=='MESH'])==count
 result={'passed':True,'blend_sha256':sha(blend),'inventory_sha256':sha(OUT/'STACK-INVENTORY.json'),'exact_source_mesh_reimports':13,'verified_objects':counts,'max_display_offset_rounding_mm':max_error,'true_source_pose':'identity: global placements already in vertices','motion_present':False,'scope':'No geometry substitution, no missing center shim synthesized; source tessellation preserved.'}
 (OUT/'REOPEN.json').write_text(json.dumps(result,indent=2)+'\n');print('IDLER_REOPEN_PASS')
 if '--render' in sys.argv:
  for mode in ['source','exploded']:
   scene=bpy.data.scenes['Idler '+mode];bpy.context.window.scene=scene;scene.render.filepath=str(OUT/('idler-'+mode+'.png'));bpy.ops.render.render(write_still=True)
if __name__=='__main__':main()
