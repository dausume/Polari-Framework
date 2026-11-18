"""Independent mesh reimport and pose checks, then optional static still renders."""
import sys,json,math
from pathlib import Path
import bpy
from mathutils import Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,geometry_digest
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-heat-insert-review'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def main():
 report=read(OUT/'REPRESENTATIONS.json');blend=OUT/'heat-insert-inspection.blend';assert sha(blend)==report['blend_sha256']
 for path,h in report['inputs'].items():assert sha(Path(path))==h
 bpy.ops.wm.open_mainfile(filepath=str(blend));counts={};source_refs=set();max_error=0
 for row in report['objects']:
  o=bpy.data.objects[row['name']];scene=bpy.data.scenes[row['scene']];assert o.name in scene.objects and not o.hide_render
  assert o['representation_ref']==row['representation_ref'] and o['source_units']=='mm' and o['unit_conversion_count']==1
  assert not o.animation_data and not o.parent and not o.modifiers and not o.constraints;assert tuple(o.scale)==(1,1,1)
  path=Path(row['asset']);assert sha(path)==row['sha256'];bpy.ops.import_mesh.stl(filepath=str(path));reference=bpy.context.object
  for v in reference.data.vertices:v.co*=.001
  reference.data.update();assert digest(reference)==digest(o)==row['geometry_digest'];bpy.data.objects.remove(reference,do_unlink=True)
  if row['scene'].startswith('Source '):
   origin=(0,0,0);q=(1,0,0,0);source_refs.add(row['representation_ref'])
  else:
   if row['representation_ref']=='step-pd-2452904':origin=(-.008,0,0);q=tuple(Quaternion((1,0,0),math.pi/2))
   elif row['representation_ref']=='step-pd-2452933':origin=(0,0,0);q=tuple(Quaternion((1,0,0),math.pi/2))
   else:assert row['representation_ref']=='IUT-style-M3x5x4-candidate';origin=(.008,0,0);q=(1,0,0,0)
  error=max(abs(o.location[i]-origin[i]) for i in range(3));max_error=max(error,max_error);assert error<1e-9
  assert max(abs(o.rotation_quaternion[i]-q[i]) for i in range(4))<1e-7
  assert scene.frame_start==scene.frame_end==1;counts[scene.name]=counts.get(scene.name,0)+1
 assert source_refs=={r['source_occurrence_key'] for r in report['source_occurrences']}
 assert counts=={'Insert comparison':3,'Source A pockets':9,'Source B pockets':9}
 for name,count in counts.items():assert len([o for o in bpy.data.scenes[name].objects if o.type=='MESH'])==count
 result=dict(passed=True,blend_sha256=sha(blend),inventory_sha256=sha(OUT/'REPRESENTATIONS.json'),exact_mesh_reimports=21,scene_counts=counts,source_insert_occurrences=8,max_display_translation_error_mm=max_error*1000,source_poses_identity=True,candidate_bound_to_source=False,fit_thermal_retention_validated=False)
 (OUT/'REOPEN.json').write_text(json.dumps(result,indent=2)+'\n');print('HEAT_INSERT_REOPEN_PASS',flush=True)
 if '--render' in sys.argv:
  for name,filename in [('Insert comparison','comparison'),('Source A pockets','source-A'),('Source B pockets','source-B')]:
   if '--scene' in sys.argv and name!=sys.argv[sys.argv.index('--scene')+1]:continue
   scene=bpy.data.scenes[name];bpy.context.window.scene=scene
   if name.startswith('Source '):scene.cycles.samples=8;scene.render.resolution_percentage=75;scene.cycles.use_denoising=True
   scene.render.filepath=str(OUT/(filename+'.png'));bpy.ops.render.render(write_still=True)
if __name__=='__main__':main()
