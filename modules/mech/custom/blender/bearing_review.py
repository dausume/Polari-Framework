"""Static exact-source bearing and solid-envelope inspection. --verify [--render]."""
import sys,json,math
from pathlib import Path
import bpy
from mathutils import Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from build_scenes import setup,material
from display_labels import label
ROOT=Path.home()/'collab';OUT=ROOT/'chassis-20261118/econ-bearing-review';SRC=ROOT/'voron-20261117/cad-extract';ENV=ROOT/'chassis-20261118/flanged-bearing'
X,Y,Z=266.4000537391508,133.0089161549752,264.3624928209237
Q=tuple(Quaternion((1,0,0),math.pi/2))
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def build():
 inputs={};objects=[];manifest=read(ENV/'MANIFEST.json');inputs[str(ENV/'MANIFEST.json')]=sha(ENV/'MANIFEST.json')
 for name,h in manifest['files'].items():p=verified(ENV,name,h);inputs[str(p)]=sha(p)
 for p in [SRC/'OCCURRENCES.json',OUT/'FIELD-REVIEW.json',OUT/'NATIVE-REVIEW.json',ROOT/'chassis-20261118/econ-idler-review/NATIVE-MEASUREMENTS.json']:inputs[str(p)]=sha(p)
 assert read(OUT/'FIELD-REVIEW.json')['passed'] and read(OUT/'NATIVE-REVIEW.json')['passed']
 rows={r['name']:r for r in read(SRC/'OCCURRENCES.json')['occurrences']};basis=read(ENV/'BASIS.json')
 def add(name,path,ref,location,q,mat):
  inputs[str(path)]=sha(path);bpy.ops.import_mesh.stl(filepath=str(path));o=bpy.context.object;o.name=name
  for v in o.data.vertices:v.co*=.001
  o.data.update();o.location=location;o.rotation_mode='QUATERNION';o.rotation_quaternion=q;o.data.materials.append(mat)
  o['representation_ref']=ref;o['unit_conversion_count']=1;o['source_units']='mm';o['presentation_only']=True
  objects.append(dict(name=name,scene=bpy.context.scene.name,path=str(path),sha256=sha(path),ref=ref,origin_m=list(location),quaternion_wxyz=list(q),digest=digest(o)))
 def rings(prefix,loc,q,inner_lift=0):
  for key in ['Part__Feature003','Part__Feature004']:
   r=rows[key];assert r['mesh']['units']=='mm';p=verified(SRC,r['mesh']['path'],r['mesh']['sha256']);pos=list(loc)
   if key.endswith('004'):pos[2]+=inner_lift
   add(prefix+' '+key,p,key,pos,q,steel)
 scene=setup('Bearing comparison',.055,(0,0,.003),(.008,-.07,.048));scene.cycles.samples=16
 steel=material('Source rings silver',(.34,.45,.56),.65,.38);gold=material('Envelope amber cosmetic',(.65,.34,.06),.5,.4)
 rings('assembled',(( -X-17)*.001,Z*.001,-Y*.001),Q)
 rings('exploded',(-X*.001,Z*.001,-Y*.001),Q,.007)
 add('Solid envelope',ENV/'F623-source-dimension-envelope.stl','F623-source-dimension-envelope',(.017,0,0),(1,0,0,0),gold)
 label(scene,'LEFT: exact source rings | CENTER: inner ring lifted 7 mm for inspection only\nRIGHT: solid envelope fills cavities; 314.858 vs source 241.446 mm3; NOT mass equivalent\nSource/envelope flange 11.7 mm; catalog 11.5 mm differs. No balls/seals/contact model.',.055)
 scene=setup('Legacy source bearing poses',.022,(X*.001,(Y+2)*.001,Z*.001),((X+30)*.001,(Y-40)*.001,(Z+30)*.001))
 rings('true source',(0,0,0),(1,0,0,0));label(scene,'Exact source ring meshes at identity world poses\nLegacy A-idler frame; no whole-printer datum assumption',.022)
 for s in [bpy.data.scenes['Bearing comparison'],scene]:s.frame_start=s.frame_end=1
 bpy.context.window.scene=bpy.data.scenes['Bearing comparison'];bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'bearing-inspection.blend'))
 result=dict(inputs=inputs,objects=objects,basis=basis,source_occurrences=[rows[k] for k in ['Part__Feature003','Part__Feature004']],source_mesh_frame='Delivered world meshes; no local meshes supplied. Preserved vertices, rigid comparison rebase only.',comparison_datum=dict(origin_source_world_mm=[X,Y,Z],rotation_wxyz=Q,formula='[x-X, -(z-Z), y-Y] in mm; then separate display X offsets -17/0/+17; center inner ring +7mm Z'),true_source_pose='identity',math_units='cm, mm_per_shape_unit=10; evaluated actual final field_ref',native_units='mm; meshes to Blender metres once',physical_properties=dict(mass=None,density=None,rolling_contact=None,balls=None,seals=None,friction=None,fit=None),blend_sha256=sha(OUT/'bearing-inspection.blend'))
 (OUT/'REPRESENTATIONS.json').write_text(json.dumps(result,indent=2)+'\n');print('BEARING_BUILD_PASS')
def verify():
 r=read(OUT/'REPRESENTATIONS.json');blend=OUT/'bearing-inspection.blend';assert sha(blend)==r['blend_sha256']
 for p,h in r['inputs'].items():assert sha(Path(p))==h
 bpy.ops.wm.open_mainfile(filepath=str(blend));counts={};max_error=0
 for row in r['objects']:
  o=bpy.data.objects[row['name']];s=bpy.data.scenes[row['scene']];assert o.name in s.objects
  assert o['unit_conversion_count']==1 and o['source_units']=='mm' and o['representation_ref']==row['ref'];assert tuple(o.scale)==(1,1,1)
  assert not o.animation_data and not o.modifiers and not o.parent and not o.constraints and not o.hide_render
  bpy.ops.import_mesh.stl(filepath=row['path']);ref=bpy.context.object
  for v in ref.data.vertices:v.co*=.001
  ref.data.update();assert digest(ref)==digest(o)==row['digest'];bpy.data.objects.remove(ref,do_unlink=True)
  if row['name'].startswith('true source'):origin=(0,0,0);q=(1,0,0,0)
  elif row['name']=='Solid envelope':origin=(.017,0,0);q=(1,0,0,0)
  else:
   xoff=-17 if row['name'].startswith('assembled') else 0
   lift=.007 if row['name']=='exploded Part__Feature004' else 0
   origin=((xoff-X)*.001,Z*.001,-Y*.001+lift);q=Q
  e=max(abs(o.location[i]-origin[i])*1000 for i in range(3));max_error=max(max_error,e);assert e<.0001
  assert max(abs(o.rotation_quaternion[i]-q[i]) for i in range(4))<1e-7
  assert s.frame_start==s.frame_end==1;counts[s.name]=counts.get(s.name,0)+1
 assert counts=={'Bearing comparison':5,'Legacy source bearing poses':2}
 for name,n in counts.items():assert len([o for o in bpy.data.scenes[name].objects if o.type=='MESH'])==n
 (OUT/'REOPEN.json').write_text(json.dumps(dict(passed=True,mesh_reimports=7,counts=counts,max_display_translation_error_mm=max_error,blend_sha256=sha(blend),inventory_sha256=sha(OUT/'REPRESENTATIONS.json'),motion_present=False),indent=2)+'\n');print('BEARING_REOPEN_PASS',flush=True)
 if '--render' in sys.argv:
  s=bpy.data.scenes['Bearing comparison'];bpy.context.window.scene=s;s.render.filepath=str(OUT/'bearing-comparison.png');bpy.ops.render.render(write_still=True)
if __name__=='__main__':
 if '--verify' in sys.argv:verify()
 else:build()
