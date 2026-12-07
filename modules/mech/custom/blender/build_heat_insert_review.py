"""Static source insert/context comparison; no process or candidate rebinding."""
import json,sys,math
from pathlib import Path
import bpy
from mathutils import Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from build_scenes import setup,material
from display_labels import label
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-heat-insert-review'

def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])

def main():
 OUT.mkdir(exist_ok=True);inputs={};objects=[]
 def asset(package,name):
  folder=ROOT/package;mp=folder/'MANIFEST.json';inputs[str(mp)]=sha(mp)
  entry=read(mp)['files'][name];digest=entry if isinstance(entry,str) else entry['sha256']
  path=verified(folder,name,digest);inputs[str(path)]=sha(path);return path
 def data(package,name):return read(asset(package,name))
 source=data('heat-insert-source','REPORT.json');comparison=data('heat-insert-source','COMPARISON.json');pockets=data('heat-insert-source','POCKET_ALLOCATION.json')
 assert source['units']=='mm';rows=source['source_occurrences'];assert len(rows)==18
 inserts=[r for r in rows if r['role']=='insert'];assert len(inserts)==8
 assert sorted(a['coaxial_surfaces'][0]['diameter_mm'] for a in pockets['allocations'])==[4.6]*2+[4.7]*6
 for a in pockets['allocations']:
  assert a['insert_source_occurrence_key'] in {r['source_occurrence_key'] for r in inserts}
 for package,names in [('heat-insert-source',['DEFINITIONS.json','SOURCE_TRANSFORMS.json','COUNT_SCOPE.json','Source_drive_inserts_and_hosts.FCStd','pd-2452904-local.step','pd-2452933-local.step','pd-2452904-local.FCStd','pd-2452933-local.FCStd']),('heat-insert',['REPORT.json','M3x5x4-IUT-style-candidate.FCStd','M3x5x4-IUT-style-candidate.step'])]:
  for name in names:asset(package,name)
 def add(package,path,name,mat,ref,location=(0,0,0),rotation=(1,0,0,0),datum='source world mm; placement baked'):
  p=asset(package,path);bpy.ops.import_mesh.stl(filepath=str(p));o=bpy.context.object;o.name=name
  for v in o.data.vertices:v.co*=.001
  o.data.update();o.location=location;o.rotation_mode='QUATERNION';o.rotation_quaternion=rotation;o.data.materials.append(mat)
  o['representation_ref']=ref;o['source_units']='mm';o['unit_conversion_count']=1;o['datum']=datum;o['physical_installation_verified']=False
  objects.append(dict(name=o.name,scene=bpy.context.scene.name,asset=str(p),sha256=sha(p),geometry_digest=digest(o),representation_ref=ref,origin_m=list(location),quaternion_wxyz=list(rotation),datum=datum))
  return o
 scene=setup('Insert comparison',.029,(0,0,-.0018),(.002,-.035,.028));scene.cycles.samples=20
 gold=material('Cosmetic gold only',(.52,.29,.055),.65,.35)
 for pd,x in [(2452904,-.008),(2452933,0)]:
  add('heat-insert-source',f'pd-{pd}-local.stl',f'Source PD{pd}',gold,f'step-pd-{pd}',(x,0,0),tuple(Quaternion((1,0,0),math.pi/2)), 'Source local +Y axis, Y[-3.8,0]mm; display Rx90 maps +Y to +Z, then display X offset')
 add('heat-insert','M3x5x4-IUT-style-candidate.stl','IUT candidate',gold,'IUT-style-M3x5x4-candidate',(.008,0,0),datum='Candidate local +Z axis, Z[-4,0]mm; top datum Z0; display X offset only')
 label(scene,'LEFT / CENTER: source PD2452904 / PD2452933 | 5.56 x 3.8 mm, smooth bore\nRIGHT: IUT candidate | 5 x 4 mm, modeled thread; not source equivalent\nGold is cosmetic. Fit, thermal process and retention UNRESOLVED.',.029)
 for side,selected,target in [('A',rows[:9],(.078,.095,.272)),('B',rows[9:],(-.078,.095,.272))]:
  scene=setup('Source '+side+' pockets',.135,target,(target[0]+(.09 if side=='A' else -.09),target[1]+.13,target[2]-.08));scene.cycles.samples=20;scene.cycles.transparent_max_bounces=32
  ghost=material(side+' translucent host',(.12,.34,.5),0,.65);nt=ghost.node_tree;bs=nt.nodes.get('Principled BSDF');output=nt.nodes.get('Material Output');transparent=nt.nodes.new('ShaderNodeBsdfTransparent');mix=nt.nodes.new('ShaderNodeMixShader');mix.inputs[0].default_value=.18;nt.links.new(transparent.outputs[0],mix.inputs[1]);nt.links.new(bs.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],output.inputs['Surface'])
  for row in selected:
   mesh=row['world_mesh'];assert mesh['units']=='mm' and mesh['placement_baked'] is True
   p=asset('heat-insert-source',mesh['path']);assert sha(p)==mesh['sha256']
   add('heat-insert-source',mesh['path'],side+' '+row['name'],gold if row['role']=='insert' else ghost,row['source_occurrence_key'])
  label(scene,side+' DRIVE | 4 exact source inserts; source poses, translucent printed context\n3 lower pockets D4.7 / 1 upper D4.6 mm; face span is NOT usable depth\nNo thermal deformation, seating, force or retention proof.',.135)
 for scene in [s for s in bpy.data.scenes if s.name in ['Insert comparison','Source A pockets','Source B pockets']]:scene.frame_start=scene.frame_end=1
 bpy.context.window.scene=bpy.data.scenes['Insert comparison'];bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'heat-insert-inspection.blend'))
 report=dict(schema='blender.heat-insert-representations.v1',inputs=inputs,source_occurrences=rows,pocket_allocation=pockets,comparison=comparison,objects=objects,unresolved={'fit':None,'thermal_properties':None,'retention':None,'usable_insertion_depth':None,'seating_process':None},candidate_rebound_to_source=False,source_world_poses='identity; all18 source meshes already placed in mm, converted once to metres',comparison_layout='two source definitions rotated +90deg around X to share candidate Z axis; translations display-only',blend_sha256=sha(OUT/'heat-insert-inspection.blend'))
 (OUT/'REPRESENTATIONS.json').write_text(json.dumps(report,indent=2)+'\n');print('HEAT_INSERT_BUILD_PASS')
if __name__=='__main__':main()
