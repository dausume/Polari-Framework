"""Import canonical131 once, link unchanged objects into four inspection scenes."""
import json,sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import sha,geometry_digest
from canonical_context import group,GROUPS
from source131_contracts import validate,root_helper
from build_scenes import setup,material
from display_labels import label
ROOT=Path.home()/'collab/chassis-20261118/frame-hardware-rows';OUT=ROOT.parent/'econ-canonical131'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])
def main():
 OUT.mkdir(exist_ok=True);contract,validation=validate(ROOT)
 bpy.ops.wm.read_factory_settings(use_empty=True)
 overview=setup('Canonical131 overview',.56,(0,0,.17),(.55,-.65,.55));overview.cycles.samples=8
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
 label(overview,'CANONICAL SOURCE CONTEXT | 131 source occurrences / 52 PD variants\n14 M3x10 requirements UNPLACED; incomplete physical chassis / no fit approval\n114 closed / 2 open (red) / 15 closure unqualified; source interference preserved.',.56)
 membership={overview.name:[r['instance_ref'] for r in records]}
 for g in GROUPS:
  members=[r['instance_ref'] for r in records if r['group']==g];lo=[min(bounds[k][0][i] for k in members) for i in range(3)];hi=[max(bounds[k][1][i] for k in members) for i in range(3)];target=[(lo[i]+hi[i])/2 for i in range(3)];scale=max(hi[i]-lo[i] for i in range(3))*2.05
  direction=(.12 if g.startswith('A') else -.12,-.16,.11)
  scene=setup(g+' inspection',scale,target,[target[i]+direction[i] for i in range(3)]);scene.cycles.samples=8
  for ref in members:scene.collection.objects.link(objects[ref])
  membership[scene.name]=members
  label(scene,g.upper()+' | '+str(len(members))+' canonical source occurrences, identity poses\nRed = open visualization mesh; colors cosmetic. No joints, mass or fit inferred.',scale)
 rear=setup('Rear source joint inspection',.05,(-.034498,.064,.2417),(-.0045,-.026,.2717));rear.cycles.samples=8
 for o in objects.values():rear.collection.objects.link(o)
 membership[rear.name]=list(objects)
 label(rear,'''REAR SOURCE JOINT | original M3x6 / nut / beam poses
Known B/nut overlap 12.324013974 mm3 remains; not certified seated fit
14 missing M3x10 placements remain null; no candidates inserted.''',.05)
 # Camera-parented curve panel is presentation only, not an assembly mesh.
 curve=bpy.data.curves.new('Rear caption backdrop','CURVE');curve.dimensions='2D';curve.fill_mode='BOTH'
 spline=curve.splines.new('POLY');spline.points.add(3)
 for point,xy in zip(spline.points,[(-.024,-.018),(.024,-.018),(.024,-.0125),(-.024,-.0125)]):point.co=(*xy,0,1)
 spline.use_cyclic_u=True;panel=bpy.data.objects.new('Rear caption backdrop',curve);rear.collection.objects.link(panel);panel.parent=rear.camera;panel.location=(0,0,-.021)
 panelmat=bpy.data.materials.new('Caption background emission');panelmat.use_nodes=True;nodes=panelmat.node_tree.nodes;nodes.clear();em=nodes.new('ShaderNodeEmission');em.inputs['Color'].default_value=(.008,.015,.025,1);output=nodes.new('ShaderNodeOutputMaterial');panelmat.node_tree.links.new(em.outputs[0],output.inputs['Surface']);curve.materials.append(panelmat)
 roles=root_helper(ROOT,'reviewed_roles').apply_roles(contract,ROOT.parent/'heatset-use-review','ddc13d6b313d0c8e6d2f64560e984a3d37ae0de8d0774dc70bf93d78fdd67096')
 (OUT/'REVIEWED-ROLES.json').write_text(json.dumps(roles,indent=2)+'\n')
 for name in membership:
  s=bpy.data.scenes[name];s.view_settings.exposure=-1.5;s.frame_start=s.frame_end=1;s['scope']=contract['scope'];s['mesh_qualification_counts']=json.dumps(validation['mesh_closure'])
 bpy.context.window.scene=overview;bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'canonical131-context.blend'))
 (OUT/'BUILD.json').write_text(json.dumps(dict(validation=validation,canonical_rows_sha256=sha(ROOT/'ROWS.json'),blend_sha256=sha(OUT/'canonical131-context.blend'),records=records,scene_membership=membership,canonical_bindings=contract['geometry_bindings'],counts=contract['counts'],manual_unplaced_requirements=contract['manual_unplaced_requirements'],source_pose_warning=contract['source_pose_warning'],scope=contract['scope'],world_pose='identity; source matrices metadata only',import_count=131,linked_scene_objects=True),indent=2)+'\n');print('SOURCE131_BUILD_PASS',flush=True)
if __name__=='__main__':main()
