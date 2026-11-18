"""Import canonical123 once, link unchanged objects into four inspection scenes."""
import json,sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import sha,geometry_digest
from canonical_context import validate,group,GROUPS
from build_scenes import setup,material
from display_labels import label
ROOT=Path.home()/'collab/chassis-20261118/late-support-rows';OUT=ROOT.parent/'econ-canonical123'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])
def main():
 OUT.mkdir(exist_ok=True);contract,validation=validate(ROOT)
 bpy.ops.wm.read_factory_settings(use_empty=True)
 overview=setup('Canonical123 overview',.56,(0,0,.17),(.55,-.65,.55));overview.cycles.samples=8
 mats={name:material('Display '+name,color,metal,rough) for name,color,metal,rough in [('beam',(.31,.38,.46),.6,.4),('printed',(.05,.25,.38),0,.65),('hardware',(.55,.58,.63),.65,.4),('insert',(.65,.38,.08),.6,.4),('motor',(.12,.14,.18),.3,.5),('open',(.8,.12,.15),0,.6)]}
 records=[];objects={};bounds={}
 for index,row in enumerate(contract['geometry_bindings']):
  bpy.ops.import_mesh.stl(filepath=str(ROOT/row['world_mesh']['path']));o=bpy.context.object;o.name='Source %03d'%index
  for v in o.data.vertices:v.co*=.001
  o.data.update();o.location=(0,0,0);o.rotation_mode='QUATERNION';o.rotation_quaternion=(1,0,0,0)
  role=row['asset_role'];color='open' if row['world_mesh']['closed'] is False else 'beam' if role=='beam' else 'printed' if role.startswith('printed') else 'insert' if role=='heat-set-insert' else 'motor' if role=='motor-or-pulley-hardware' else 'hardware'
  o.data.materials.append(mats[color]);o['canonical_instance_ref']=row['instance_ref'];o['source_occurrence_key']=row['source_occurrence_key'];o['canonical_binding_json']=json.dumps(row,sort_keys=True);o['unit_conversion_count']=1;o['source_units']='mm';o['mesh_units']='m'
  o['collision_approved']=False;o['mesh_qualification']=row['qualification'];o['visual_role']=color
  records.append(dict(name=o.name,instance_ref=row['instance_ref'],source_occurrence_key=row['source_occurrence_key'],group=group(row),geometry_digest=digest(o),mesh_sha256=row['world_mesh']['sha256']))
  objects[row['instance_ref']]=o
  points=[v.co for v in o.data.vertices];bounds[row['instance_ref']]=([min(p[i] for p in points) for i in range(3)],[max(p[i] for p in points) for i in range(3)])
 label(overview,'CANONICAL SOURCE CONTEXT | 123 occurrences / 50 source PD variants\n15 beams + A/B drive and idler contexts; static snapshot, not complete physical chassis\n106 closed / 2 open (red) / 15 closure unqualified. No collision approval.',.56)
 membership={overview.name:[r['instance_ref'] for r in records]}
 for g in GROUPS:
  members=[r['instance_ref'] for r in records if r['group']==g];lo=[min(bounds[k][0][i] for k in members) for i in range(3)];hi=[max(bounds[k][1][i] for k in members) for i in range(3)];target=[(lo[i]+hi[i])/2 for i in range(3)];scale=max(hi[i]-lo[i] for i in range(3))*2.05
  direction=(.12 if g.startswith('A') else -.12,-.16,.11)
  scene=setup(g+' inspection',scale,target,[target[i]+direction[i] for i in range(3)]);scene.cycles.samples=8
  for ref in members:scene.collection.objects.link(objects[ref])
  membership[scene.name]=members
  label(scene,g.upper()+' | '+str(len(members))+' canonical source occurrences, identity poses\nRed = open visualization mesh; colors cosmetic. No joints, mass or fit inferred.',scale)
 for name in membership:
  s=bpy.data.scenes[name];s.view_settings.exposure=-1.5;s.frame_start=s.frame_end=1;s['scope']=contract['scope'];s['mesh_qualification_counts']=json.dumps(validation['mesh_closure'])
 bpy.context.window.scene=overview;bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'canonical123-context.blend'))
 (OUT/'BUILD.json').write_text(json.dumps(dict(validation=validation,canonical_rows_sha256=sha(ROOT/'ROWS.json'),blend_sha256=sha(OUT/'canonical123-context.blend'),records=records,scene_membership=membership,canonical_bindings=contract['geometry_bindings'],counts=contract['counts'],scope=contract['scope'],world_pose='identity; source matrices metadata only',import_count=123,linked_scene_objects=True),indent=2)+'\n');print('CANONICAL123_BUILD_PASS',flush=True)
if __name__=='__main__':main()
